package app.myjournal.phone

import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.PersistableBundle
import android.provider.Settings
import android.text.Editable
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.view.autofill.AutofillManager
import android.widget.LinearLayout
import android.widget.TextView
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import com.google.mlkit.vision.barcode.common.Barcode
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID

class MainActivity : PageActivity() {
    private enum class Screen { WELCOME, WAIT, LOCKED, LIST, LOGIN, THEME, MAKER }

    private var screen = Screen.WELCOME
    private var search = ""
    private val closed = mutableSetOf<String>()          // groups folded away
    private var current: String? = null                    // the login open on its page
    private var statusView: TextView? = null
    private val heard: (Sync.Result) -> Unit = { r -> synced(r) }

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        Sync.listen(heard)
        if (store.paired() != null) Sync.schedule(this)
    }

    override fun onDestroy() {
        Sync.unlisten(heard)
        super.onDestroy()
    }

    override fun onStart() {
        super.onStart()
        Look.init(this)
        if (busy) return                         // back from the app's own fingerprint screen or scanner
        route()
        if (store.paired() != null) Sync.soon(this)
    }

    /** Leaving the app (home, another app, the screen going off, or closing it) locks it. */
    override fun onStop() {
        if (!isChangingConfigurations && !busy) Session.lock()    // (not when it's only turned on its side)
        super.onStop()
    }

    /** Which page to show: what this phone has, and whether it's open. */
    private fun route() {
        when {
            store.paired() == null -> showWelcome()
            store.vault() == null -> showWaiting()
            store.pending() != null -> { screen = Screen.LOCKED; showPassword(null) { route() } }
            !Session.isOpen() -> { screen = Screen.LOCKED; showUnlock { route() } }
            else -> showList()
        }
    }

    override fun back(): Boolean = when (screen) {
        Screen.LOGIN -> { leave { hideKeyboard(); showList() }; true }
        Screen.THEME, Screen.MAKER -> { showList(); true }
        else -> false
    }

    private fun synced(r: Sync.Result) {
        when {
            r == Sync.Result.NEW_PASSWORD && screen != Screen.LOCKED -> route()
            screen == Screen.WAIT -> route()
            screen == Screen.LIST && r == Sync.Result.OK && Session.isOpen() -> showList(keepScroll = true)
            else -> statusView?.text = status()
        }
    }

    // ---------------------------------------------------------------- pairing
    private fun showWelcome(message: String? = null) {
        screen = Screen.WELCOME
        clear()
        heading("My Journal", "your passwords, on your phone")
        add(Look.lines(this, "A copy of the logins in your journal, kept up to date with your PC over your Wi-Fi " +
            "(both ways), to fill in on websites in Firefox, Chrome and other browsers.", Look.BIG, Look.p.ink))
        add(Look.lines(this, "On your PC, open My Journal's Settings, turn to the This Journal page and click " +
            "pair a phone. Then:", Look.BIG, Look.p.ink), skip = 1)
        val err = Look.lines(this, message ?: "", Look.SMALL, Look.p.red)
        add(Look.button(this, "Pair with your PC") { scan(err) }, skip = 1, full = false)
        add(err)
        // (test builds only: a pairing handed over by adb, as if the QR code had been scanned)
        if (applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE != 0) {
            intent.getStringExtra("pair")?.let { Link.parsePairing(it) }?.let { intent.removeExtra("pair"); pair(it, err) }
        }
    }

    override fun onNewIntent(i: Intent) {
        super.onNewIntent(i)
        setIntent(i)
    }

    private fun scan(err: TextView) {
        val opts = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
        busy = true
        GmsBarcodeScanning.getClient(this, opts).startScan()
            .addOnCompleteListener { busy = false }
            .addOnSuccessListener { code ->
                val p = Link.parsePairing(code.rawValue ?: "")
                if (p == null) { err.text = "That isn't My Journal's pairing code." } else pair(p, err)
            }
            .addOnFailureListener { err.text = "The camera couldn't scan it: ${it.message ?: "try again"}." }
    }

    private fun pair(p: Link.Pairing, err: TextView) {
        err.setTextColor(Look.p.pencil); err.text = "Pairing…"
        Thread {
            store.forgetAll(); Session.lock()
            store.pair(p)
            val reply = store.paired()?.let { Sync.ask(this, it, JSONObject().put("op", "hello").put("name", Sync.deviceName(this))) }
            main.post {
                if (reply == null || !reply.optBoolean("ok")) {
                    store.forgetAll()
                    err.setTextColor(Look.p.red)
                    err.text = if (reply == null) "Couldn't reach your PC. Is this phone on the same Wi-Fi? " +
                        "(If Windows asked whether My Journal may use the network, it needs to say Allow.)"
                    else "Your PC said no: pair again from its Settings."
                } else {
                    store.remember(pcName = reply.optString("pc_name").ifBlank { null })
                    Look.init(this); root.invalidate()             // (in your PC's theme)
                    Sync.schedule(this)
                    showWaiting()
                    Sync.soon(this)
                }
            }
        }.start()
    }

    /** Paired, but no logins here yet: the first sync, or why it can't. */
    private fun showWaiting() {
        screen = Screen.WAIT
        clear()
        heading("My Journal", "your passwords, on your phone")
        add(Look.text(this, "Paired with ${pcName()}."))
        statusView = Look.lines(this, status())
        add(statusView!!)
        add(Look.link(this, "try again") { statusView?.text = "Getting your logins from ${pcName()}…"; Sync.soon(this) },
            skip = 1, full = false)
        add(Look.link(this, "pair with a different PC") { store.forgetAll(); showWelcome() }, full = false)
    }

    private fun status(): String {
        val st = store.state()
        if (Sync.running) return "Syncing with ${pcName()}…"
        val pc = pcName()
        val synced = st.optLong("synced")
        val ok = when (st.optString("last")) {
            "", "OK" -> null
            "NOT_FOUND" -> "Can't find $pc on this Wi-Fi: it syncs when you're home with My Journal running."
            "FORGOTTEN" -> "$pc has forgotten this phone: pair it again from its Settings."
            "NO_PASSWORDS" -> "Set up Passwords in the journal on $pc first."
            "OPEN_ON_PC" -> "Open Passwords in the journal on $pc once, then try again."
            "NEW_PASSWORD" -> "Your journal's password changed on $pc."
            else -> "Something went wrong syncing with $pc."
        }
        val last = if (synced > 0) "in step with $pc ${whenText(synced)}" else null
        return listOfNotNull(ok, last).joinToString("\n").ifEmpty { "Getting your logins from $pc…" }
    }

    private fun whenText(ms: Long): String {
        val d = Date(ms)
        val day = SimpleDateFormat("yyyyMMdd", Locale.US)
        val today = day.format(Date())
        val yest = day.format(Date(System.currentTimeMillis() - 86400000L))
        val at = SimpleDateFormat("HH:mm", Locale.getDefault()).format(d)
        return when (day.format(d)) {
            today -> "at $at"
            yest -> "yesterday at $at"
            else -> "on " + SimpleDateFormat("MMMM d", Locale.getDefault()).format(d)
        }
    }

    // ---------------------------------------------------------------- your logins
    private fun find(id: String) = Session.entries.firstOrNull { it.optString("id") == id }

    private fun lockLink(): View {
        val l = Look.link(this, "lock") { Session.lock(); current = null; route() }
        return Look.row(this, Padlock(this, 15f), l, gap = 6).apply { setOnClickListener { l.performClick() } }
    }

    private fun allLogins() = Look.link(this, "‹ all logins", Look.SMALL + 1) { back() }

    /** The list, as on the journal's left-hand page: search, add, then your logins under their groups. */
    private fun showList(keepScroll: Boolean = false) {
        if (!Session.isOpen()) return route()
        Session.touch()
        val y = scroll.scrollY
        screen = Screen.LIST
        current = null
        clear()
        heading("Passwords", "kept under lock and key", lockLink())
        val f = Look.field(this, "search…")
        f.setText(search)
        add(Look.row(this, Glass(this), Look.wide(f), gap = 10))
        add(Look.row(this, Look.link(this, "+ add a login") { showLogin(null) }, View(this).apply { layoutParams = LinearLayout.LayoutParams(0, 1, 1f) },
            Look.link(this, "make a strong password", Look.SMALL + 1) { showMaker() }, gap = 0))
        val listAt = body.childCount
        var listCount = 0
        fun refill() {
            repeat(listCount) { body.removeViewAt(listAt) }
            val rows = listRows()
            rows.forEachIndexed { i, v -> body.addView(v, listAt + i, v.layoutParams as? Sheet.LP ?: Sheet.LP()) }
            listCount = rows.size
        }
        refill()
        f.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) { search = s.toString(); refill() }
        })
        statusView = Look.lines(this, status()).apply {
            setOnClickListener { text = "Syncing with ${pcName()}…"; Sync.soon(this@MainActivity) }
        }
        add(statusView!!, skip = 1)
        val afm = getSystemService(AutofillManager::class.java)
        if (afm != null && afm.isAutofillSupported && !afm.hasEnabledAutofillServices()) {
            add(Look.link(this, "turn on autofill with My Journal", Look.SMALL + 1) {
                startActivity(Intent(Settings.ACTION_REQUEST_SET_AUTOFILL_SERVICE, Uri.parse("package:$packageName")))
            }, full = false)
        } else if (afm != null && afm.hasEnabledAutofillServices()) {
            add(Look.small(this, "fills in your logins on websites in Firefox"))
            add(Look.link(this, "using Chrome or Brave? one switch to turn on there", Look.SMALL + 1) { chromeSteps() }, full = false)
        }
        add(Look.row(this, Look.small(this, "theme"), Look.link(this, Look.p.name, Look.SMALL + 1) { showThemes() }, gap = 10),
            full = false)
        if (keepScroll) scroll.post { scroll.scrollTo(0, y) }
    }

    /** Chrome and Brave fill in with their own autofill until they're told to use the phone's (My Journal). */
    private fun chromeSteps() = Ask.show(this, "Chrome or Brave",
        "They fill in logins themselves until you turn one switch on in each:\n\n" +
        "1.  Open Chrome (or Brave).\n" +
        "2.  Tap the ⋮ menu, then Settings.\n" +
        "3.  Tap Autofill services.\n" +
        "4.  Choose Autofill using another service.\n" +
        "5.  Let it restart.\n\n" +
        "Then tap a sign-in box on a website, and your logins from My Journal come up above the keyboard.",
        "Got it" to {})

    private fun matches(e: JSONObject): Boolean {
        val q = search.trim().lowercase()
        if (q.isEmpty()) return true
        return listOf("site", "user", "url", "group").any { e.optString(it).lowercase().contains(q) }
    }

    private fun groupKey(e: JSONObject) = e.optString("group").trim().lowercase().replace(Regex("\\s+"), " ")

    /** The list's lines, ordered as in the journal: by group (those without one last, under "no group"), then by
     *  title. No headings at all until some login has a group. */
    private fun listRows(): List<View> {
        val out = mutableListOf<View>()
        if (Session.entries.isEmpty()) return listOf(Look.small(this, "nothing saved yet"))
        val shown = Session.entries.filter { matches(it) }
            .sortedWith(compareBy({ groupKey(it).ifEmpty { "\uffff" } }, { it.optString("site").trim().lowercase().ifEmpty { "\uffff" } },
                { it.optString("id") }))
        if (shown.isEmpty()) return listOf(Look.small(this, "no matches"))
        if (Session.entries.none { groupKey(it).isNotEmpty() }) return shown.map { loginRow(it, 0) }
        val names = Session.entries.filter { groupKey(it).isNotEmpty() }.groupBy { groupKey(it) }
            .mapValues { (_, es) -> es.map { it.optString("group").trim() }.groupingBy { it }.eachCount().maxByOrNull { it.value }!!.key }
        val searching = search.isNotBlank()
        for ((key, members) in shown.groupBy { groupKey(it) }) {
            val open = searching || key !in closed
            val name = if (key.isEmpty()) "no group" else names[key] ?: key
            val m = Look.p.modern                          // (Modern: a chevron and SMALL CAPITALS)
            val arrow = Arrow(this, open, if (m) Look.p.faint else if (key.isEmpty()) Look.p.pencil else Look.p.red)
            val label = if (m) Look.head(this, name).apply { maxLines = 1; ellipsize = android.text.TextUtils.TruncateAt.END }
                else Look.one(this, name, Look.BIG, if (key.isEmpty()) Look.p.pencil else Look.p.ink)
            val count = if (m) Look.text(this, members.size.toString(), 12f, Look.p.faint) else Look.small(this, members.size.toString())
            val row = Look.row(this, arrow, label, count, gap = 8)
            out.add(Look.tappable(this, row) {
                if (!searching) { if (key in closed) closed.remove(key) else closed.add(key); showList(keepScroll = true) }
            }.apply { layoutParams = Sheet.LP(indent = Look.dpi(this@MainActivity, -6)) })
            if (open) members.forEach { out.add(loginRow(it, 24)) }
        }
        return out
    }

    /** A login in the list: its title, and its username pencilled at the right. */
    private fun loginRow(e: JSONObject, indent: Int): View {
        val site = e.optString("site").trim()
        val title = Look.wide(Look.one(this, site.ifEmpty { "untitled" }, Look.BIG, if (site.isEmpty()) Look.p.faint else Look.p.ink), 1f)
        val user = Look.one(this, e.optString("user").trim(), Look.SMALL, Look.p.pencil).apply {
            maxWidth = (resources.displayMetrics.widthPixels * .42f).toInt()
        }
        val row = Look.row(this, title, user, gap = 12)
        return Look.tappable(this, row) { showLogin(e.optString("id")) }.apply { layoutParams = Sheet.LP(indent = Look.dpi(this@MainActivity, indent - 6)) }
    }

    // ---------------------------------------------------------------- one login, as on the journal's right-hand page
    private val FIELDS = listOf(Triple("site", "title", "e.g. gmail"), Triple("user", "username", "name or email"),
        Triple("password", "password", ""), Triple("url", "website", "https://…"), Triple("group", "group", "e.g. Work, Shopping"))
    private val KEYS = listOf("site", "user", "password", "url", "group", "notes")
    private var edits = mutableMapOf<String, TextView>()
    private var newLogin: JSONObject? = null                 // "+ add a login": not in the list until it's saved
    private var pwShown = false

    private fun same(k: String, a: String, b: String) = if (k == "password" || k == "notes") a == b else a.trim() == b.trim()
    private fun editing(): JSONObject? = newLogin ?: current?.let { find(it) }
    private fun dirty(): Boolean {
        val e = editing() ?: return false
        if (newLogin != null) return true
        return KEYS.any { k -> edits[k]?.let { !same(k, it.text.toString(), e.optString(k)) } == true }
    }

    /** A login's page: what's in it, ready to change, kept when you **save changes**. [id] null: a new one. */
    private fun showLogin(id: String?) {
        if (!Session.isOpen()) return route()
        val e = if (id == null) JSONObject().put("id", UUID.randomUUID().toString().replace("-", "").substring(0, 10))
            .put("password", Maker.forLogin(this, store)).also { newLogin = it }
        else { newLogin = null; find(id) ?: return showList() }
        Session.touch()
        screen = Screen.LOGIN
        current = e.optString("id")
        pwShown = id == null
        clear()
        val sub = heading(e.optString("site").trim().ifEmpty { "New login" }, "", back = allLogins())!!
        edits = mutableMapOf()
        val labelW = Look.dpi(this, 88)
        fun label(s: String) = Look.small(this, s).apply { width = labelW }
        val undoV = Look.link(this, "undo changes") { showLogin(id) }
        val saveV = Look.button(this, "save changes") { save() }
        lateinit var titleView: TextView
        titleView = (body.getChildAt(0) as LinearLayout).getChildAt(1) as TextView
        fun refresh() {
            val d = dirty()
            sub.text = when {
                newLogin != null -> "a new login, not saved yet"
                d -> "changes not saved yet"
                else -> changedText(e)
            }
            titleView.text = edits["site"]?.text?.toString()?.trim()?.ifEmpty { null } ?: if (newLogin != null) "New login" else "untitled"
            undoV.visibility = if (d && newLogin == null) View.VISIBLE else View.INVISIBLE
            saveV.visibility = if (d) View.VISIBLE else View.INVISIBLE
        }
        val watcher = object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) { refresh() }
        }
        for ((k, lab, hint) in FIELDS) {
            val f = Look.field(this, hint)
            f.setText(e.optString(k))
            edits[k] = f
            val extra: View? = when (k) {
                "user" -> Look.link(this, "copy") { copy(f.text.toString(), false) }
                "url" -> Look.link(this, "open") {
                    val url = f.text.toString().trim()
                    if (url.isNotEmpty()) try {
                        startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(if ("://" in url) url else "https://$url")))
                    } catch (x: Exception) { }
                }
                else -> null
            }
            if (k == "password") {
                f.typeface = android.graphics.Typeface.MONOSPACE         // every character plain: l, 1 and I look different
                f.textSize = 17f
                f.inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
                if (!pwShown) f.transformationMethod = android.text.method.PasswordTransformationMethod.getInstance()
            }
            add(if (extra == null) Look.row(this, label(lab), Look.wide(f), gap = 0) else Look.row(this, label(lab), Look.wide(f), extra, gap = 0))
            if (k == "password") {
                lateinit var show: TextView
                show = Look.link(this, if (pwShown) "hide" else "show") {
                    pwShown = !pwShown
                    f.transformationMethod = if (pwShown) null else android.text.method.PasswordTransformationMethod.getInstance()
                    f.setSelection(f.text.length)
                    show.text = if (pwShown) "hide" else "show"
                }
                add(Look.row(this, show, Look.link(this, "copy") { copy(f.text.toString(), true) },
                    Look.link(this, "make a strong one") { remake(f) { if (!pwShown) show.performClick() } },
                    gap = if (Look.p.modern) 8 else 24), indent = 88)
            }
            f.addTextChangedListener(watcher)
        }
        add(label("notes"))
        val notes = Look.field(this, "notes…", multi = true).apply { minLines = 4 }
        notes.setText(e.optString("notes"))
        notes.addTextChangedListener(watcher)
        edits["notes"] = notes
        add(notes)
        val left = if (newLogin != null) Look.link(this, "don't add it") { newLogin = null; showList() }
            else Look.link(this, "delete this login") { delete(e) }
        add(Look.row(this, left, View(this).apply { layoutParams = LinearLayout.LayoutParams(0, 1, 1f) }, undoV,
            View(this).apply { layoutParams = LinearLayout.LayoutParams(Look.dpi(this@MainActivity, 18), 1) }, saveV, gap = 0), skip = 1)
        refresh()
    }

    private fun changedText(e: JSONObject): String {
        val d = try { SimpleDateFormat("yyyy-MM-dd", Locale.US).parse(e.optString("changed")) } catch (x: Exception) { null }
        return if (d == null) "a new login" else "changed " + SimpleDateFormat("MMMM d, yyyy", Locale.getDefault()).format(d)
    }

    /** Keep what's changed (a new login joins the list). */
    private fun save() {
        val e = editing() ?: return
        if (!dirty()) return
        val old = if (newLogin != null) JSONObject() else JSONObject(e.toString())
        for (k in KEYS) {
            var v = edits[k]?.text?.toString() ?: continue
            if (k == "site" || k == "user" || k == "url" || k == "group") v = v.trim()
            if (k == "group" && v.isEmpty()) e.remove("group") else e.put(k, v)
        }
        Logins.stamp(e, old, Crypto.stamp())
        e.put("changed", Crypto.today()).put("edited", Crypto.stamp())
        if (newLogin != null) { Session.entries.add(e); newLogin = null }
        Session.save(store)
        Sync.soon(this)
        hideKeyboard()
        showLogin(e.optString("id"))
    }

    /** Leaving a login with changes not saved: save them, drop them, or stay (as the journal asks). */
    private fun leave(then: () -> Unit) {
        if (screen != Screen.LOGIN || !dirty()) { then(); return }
        val new = newLogin != null
        val name = edits["site"]?.text?.toString()?.trim().orEmpty()
        Ask.show(this, if (new) "Save this login?" else "Save your changes?",
            if (new) "${name.ifEmpty { "This new login" }} isn't saved yet." else "You've changed ${name.ifEmpty { "this login" }}, and it isn't saved yet.",
            "Save" to { save(); then() }, (if (new) "Don't add it" else "Don't save") to { newLogin = null; then() }, "Cancel" to {})
    }

    private fun hideKeyboard() {
        getSystemService(android.view.inputmethod.InputMethodManager::class.java)?.hideSoftInputFromWindow(root.windowToken, 0)
    }

    /** "make a strong one": a new password in the box, shown; kept only when you save changes. */
    private fun remake(f: TextView, shown: () -> Unit) {
        fun go() { f.text = Maker.forLogin(this, store); shown() }
        if (f.text.isEmpty()) return go()
        Ask.show(this, "Replace this password?",
            "A new, strong password will replace the one saved here. Change it on the website too, or you won't be able to sign in.",
            "Replace" to { go() }, "Cancel" to {})
    }

    private fun copy(text: String, secret: Boolean) {
        if (text.isEmpty()) return
        val cm = getSystemService(ClipboardManager::class.java) ?: return
        val clip = ClipData.newPlainText("My Journal", text)
        if (secret) clip.description.extras = PersistableBundle().apply { putBoolean(ClipDescription.EXTRA_IS_SENSITIVE, true) }
        cm.setPrimaryClip(clip)
        if (secret) main.postDelayed({                    // cleared after 30 seconds, like the journal does
            try { if (cm.primaryClip?.getItemAt(0)?.text?.toString() == text) cm.clearPrimaryClip() } catch (x: Exception) { }
        }, 30000)
    }

    private fun delete(e: JSONObject) {
        val name = e.optString("site").trim().ifEmpty { "This login" }
        Ask.show(this, "Delete this login?", "$name and its password will be removed, here and from your journal on ${pcName()}.",
            "Delete" to {
                Session.entries.remove(e)
                store.setGone(store.gone().put(e.optString("id"), Crypto.stamp()))
                Session.save(store)
                Sync.soon(this)
                showList()
            }, "Keep it" to {})
    }

    // ---------------------------------------------------------------- the password maker
    /** "make a strong password": a password or passphrase to paste anywhere, as the journal's password maker makes
     *  them, with its choices (kept for next time). */
    private fun showMaker() {
        if (!Session.isOpen()) return route()
        Session.touch()
        screen = Screen.MAKER
        clear()
        heading("Make a strong password", "copied ones are cleared after 30 seconds", back = allLogins())
        val o = Maker.opts(store)
        var secret = Maker.make(this, o)
        val tabs = listOf("password", "passphrase").map { k ->
            if (Look.p.modern) chip(this, k.replaceFirstChar { it.uppercase() }, k == o.kind) { o.kind = k; Maker.keep(store, o); showMaker() }
            else if (k == o.kind) Look.text(this, k, Look.BIG, Look.p.ink).apply { paintFlags = paintFlags or android.graphics.Paint.UNDERLINE_TEXT_FLAG }
            else Look.link(this, k) { o.kind = k; Maker.keep(store, o); showMaker() }
        }
        add(Look.row(this, *tabs.toTypedArray(), gap = if (Look.p.modern) 8 else 26))
        val shown = Look.lines(this, secret, 19f, Look.p.ink).apply { typeface = android.graphics.Typeface.MONOSPACE }
        add(shown, skip = 1)
        val info = Look.one(this, "", Look.SMALL, Look.p.pencil)
        fun again() {
            secret = Maker.make(this, o); shown.text = secret
            val bits = Maker.bits(this, o)
            info.text = "${Maker.strength(bits)}: about ${Math.round(bits)} bits"
            Maker.keep(store, o)
        }
        add(Look.row(this, Look.wide(info), Look.link(this, "make another", Look.SMALL + 1) { again() }, gap = 10))
        // how long: its length, or its number of words
        val (lo, hi) = if (o.phrase) Maker.PP_MIN to Maker.PP_MAX else 1 to Maker.PW_MAX
        val count = Look.text(this, (if (o.phrase) o.words else o.length).toString(), Look.BIG, Look.p.ink).apply {
            minWidth = Look.dpi(context, 34); gravity = android.view.Gravity.END
        }
        val bar = android.widget.SeekBar(this).apply {
            max = hi - lo; progress = (if (o.phrase) o.words else o.length) - lo
            progressTintList = android.content.res.ColorStateList.valueOf(Look.p.red)
            thumbTintList = android.content.res.ColorStateList.valueOf(Look.p.red)
            progressBackgroundTintList = android.content.res.ColorStateList.valueOf(Look.p.faint)
            setOnSeekBarChangeListener(object : android.widget.SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(b: android.widget.SeekBar?, v: Int, user: Boolean) {
                    if (o.phrase) o.words = lo + v else o.length = lo + v
                    count.text = (lo + v).toString(); again()
                }
                override fun onStartTrackingTouch(b: android.widget.SeekBar?) {}
                override fun onStopTrackingTouch(b: android.widget.SeekBar?) {}
            })
        }
        val label = Look.small(this, if (o.phrase) "words" else "length").apply { width = Look.dpi(context, 64) }
        add(Look.row(this, label, Look.wide(bar), count, gap = 4), skip = 1)
        val note = Look.small(this, "", Look.p.red)
        if (o.phrase) {
            fun choices(name: String, list: List<Pair<String, String>>, now: String, set: (String) -> Unit) {
                val chips = list.map { (v, l) -> chip(this, l, v == now) { set(v); Maker.keep(store, o); showMaker() } }
                add(Look.row(this, Look.small(this, name).apply { width = Look.dpi(context, 108) }, *chips.toTypedArray(), gap = 6))
            }
            choices("case", Maker.CASES, o.case) { o.case = it }
            choices("between words", Maker.SEPS, o.sep) { o.sep = it }
        } else {
            fun tick(key: String, label: String): View {
                val t = Tick(this, o.on[key] == true)
                return Look.row(this, t, Look.text(this, label, Look.SMALL + 1, Look.p.ink), gap = 8).apply {
                    isClickable = true
                    setOnClickListener {
                        if (o.on[key] == true && o.on.values.count { it } == 1) { note.text = "It needs at least one kind of character."; return@setOnClickListener }
                        note.text = ""
                        o.on[key] = o.on[key] != true; t.on = o.on[key] == true; t.invalidate(); again()
                    }
                }
            }
            val s = Maker.SETS
            add(Look.row(this, Look.wide(tick(s[0].first, s[0].second)), Look.wide(tick(s[1].first, s[1].second)), gap = 8))
            add(Look.row(this, Look.wide(tick(s[2].first, s[2].second)), Look.wide(tick(s[3].first, s[3].second)), gap = 8))
            add(tick(s[4].first, s[4].second), full = false)
        }
        add(note)
        lateinit var copyB: TextView
        copyB = Look.button(this, "Copy") {
            copy(secret, true)
            copyB.text = "Copied"
            main.postDelayed({ copyB.text = "Copy" }, 1500)
        }
        copyB.width = Math.round(maxOf(copyB.paint.measureText("Copy"), copyB.paint.measureText("Copied"))) + copyB.paddingLeft + copyB.paddingRight + Look.dpi(this, 8)
        add(copyB, skip = 1, full = false)
        again()
    }

    // ---------------------------------------------------------------- the theme
    /** Classic, Rustic, Café or Modern, as in the journal's Settings: your PC's until you choose one here. */
    private fun showThemes() {
        screen = Screen.THEME
        clear()
        heading("Theme", "how your pages look", back = allLogins())
        val chosen = store.state().optString("theme")
        val pc = store.paired()?.theme ?: "classic"
        val sel = if (Look.p.modern) Look.p.leatherLight else Look.withAlpha(Look.p.select, 170)
        fun pick(key: String) { store.setState { it.put("theme", key) }; Look.init(this); root.invalidate(); showThemes() }
        fun option(name: String, blurb: String, on: Boolean, key: String) {
            val row = Look.row(this, Look.text(this, name, Look.BIG, Look.p.ink), Look.wide(Look.one(this, blurb, Look.SMALL, Look.p.pencil)), gap = 14)
            add(Look.tappable(this, row) { pick(key) }.apply {
                if (on) background = android.graphics.drawable.GradientDrawable().apply {
                    setColor(sel); cornerRadius = Look.dp(context, if (Look.p.modern) 8f else 4f)
                }
            }, indent = -6)
        }
        option("As on ${pcName()}", Look.theme(pc).name, chosen.isEmpty(), "")
        for (t in Look.THEMES) option(t.name, t.blurb, chosen == t.key, t.key)
        if (Look.p.modern) {                               // (Modern is always dark, with no lines to choose)
            add(Look.small(this, "Modern is always dark, without ruled lines."), skip = 1)
            return
        }
        // dark pages: as your phone is (its dark theme), always, or never
        val dark = store.state().optString("dark")
        add(Look.text(this, "Dark pages"), skip = 1)
        fun darkOption(name: String, blurb: String, value: String) {
            val row = Look.row(this, Look.text(this, name, Look.BIG, Look.p.ink), Look.wide(Look.one(this, blurb, Look.SMALL, Look.p.pencil)), gap = 14)
            add(Look.tappable(this, row) {
                store.setState { it.put("dark", value) }; Look.init(this); root.invalidate(); showThemes()
            }.apply {
                if (dark == value) background = android.graphics.drawable.GradientDrawable().apply {
                    setColor(sel); cornerRadius = Look.dp(context, if (Look.p.modern) 8f else 4f)
                }
            }, indent = -6)
        }
        darkOption("As on your phone", if (Look.isDark(this, "")) "dark now" else "light now", "")
        darkOption("Always", "light writing on dark pages", "on")
        darkOption("Never", "cream pages, always", "off")
        // the page's lines, as in the journal's Settings
        add(Look.text(this, "Lines"), skip = 1)
        fun lineSwitch(name: String, key: String) {
            val on = store.state().optBoolean(key, true)
            val row = Look.row(this, Look.wide(Look.text(this, name, Look.BIG, Look.p.ink)),
                Look.text(this, if (on) "on" else "off", Look.BIG, if (on) Look.p.red else Look.p.pencil), gap = 14)
            add(Look.tappable(this, row) {
                store.setState { it.put(key, !on) }; Look.init(this); showThemes()
            }, indent = -6)
        }
        lineSwitch("Ruled lines", "ruled")
        lineSwitch("Margin line", "margin")
    }
}
