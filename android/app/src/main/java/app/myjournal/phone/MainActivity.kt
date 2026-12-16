package app.myjournal.phone

import android.app.AlertDialog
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
    private enum class Screen { WELCOME, WAIT, LOCKED, LIST, LOGIN, EDIT }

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
        route()
        if (store.paired() != null) Sync.soon(this)
    }

    /** Which page to show: what this phone has, and whether it's open. */
    private fun route() {
        when {
            store.paired() == null -> showWelcome()
            store.vault() == null -> showWaiting()
            store.pending() != null -> { screen = Screen.LOCKED; showPassword(null) { route() } }
            !Session.isOpen() -> { screen = Screen.LOCKED; showUnlock { route() } }
            screen == Screen.LOGIN && current != null -> showLogin(current!!)
            screen == Screen.EDIT -> showList()
            else -> showList()
        }
    }

    override fun back(): Boolean = when (screen) {
        Screen.LOGIN -> { showList(); true }
        Screen.EDIT -> { if (current != null && find(current!!) != null) showLogin(current!!) else showList(); true }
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
        add(Look.text(this, "A copy of the logins in your journal, kept up to date with your PC over your Wi-Fi " +
            "(both ways), to fill in on websites in Firefox, Chrome and other browsers."), 22)
        add(Look.text(this, "On your PC, open My Journal's Settings, turn to the This Journal page and click " +
            "pair a phone. Then:"), 16)
        val err = Look.small(this, message ?: "", Look.p.red)
        addLeft(Look.button(this, "Pair with your PC") { scan(err) }, 22)
        add(err, 10)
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
        GmsBarcodeScanning.getClient(this, opts).startScan()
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
        add(Look.text(this, "Paired with ${pcName()}."), 22)
        statusView = Look.small(this, status())
        add(statusView!!, 8)
        addLeft(Look.link(this, "try again") { statusView?.text = "Getting your logins from ${pcName()}…"; Sync.soon(this) }, 10)
        addLeft(Look.link(this, "pair with a different PC") { store.forgetAll(); showWelcome() }, 4)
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
        val pad = Padlock(this, 15f)
        return Look.row(this, pad, l, gap = 6).apply { setOnClickListener { l.performClick() } }
    }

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
        add(f, 10)
        val list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        addLeft(Look.link(this, "+ add a login") { showEdit(null) }, 4)
        add(list, 6)
        fill(list)
        f.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) { search = s.toString(); fill(list) }
        })
        statusView = Look.small(this, status()).apply {
            setOnClickListener { text = "Syncing with ${pcName()}…"; Sync.soon(this@MainActivity) }
        }
        add(Look.rule(this), 26)
        add(statusView!!, 8)
        val afm = getSystemService(AutofillManager::class.java)
        if (afm != null && afm.isAutofillSupported && !afm.hasEnabledAutofillServices()) {
            add(Look.text(this, "Fill in your logins on websites:", 17f), 14)
            addLeft(Look.link(this, "turn on autofill with My Journal", 17f) {
                startActivity(Intent(Settings.ACTION_REQUEST_SET_AUTOFILL_SERVICE, Uri.parse("package:$packageName")))
            })
        } else if (afm != null && afm.hasEnabledAutofillServices()) {
            add(Look.small(this, "Fills in logins on websites. In Chrome or Brave, also choose Autofill using another " +
                "service in their Settings › Autofill services."), 12)
        }
        if (keepScroll) scroll.post { scroll.scrollTo(0, y) }
    }

    private fun matches(e: JSONObject): Boolean {
        val q = search.trim().lowercase()
        if (q.isEmpty()) return true
        return listOf("site", "user", "url", "group", "notes").any { e.optString(it).lowercase().contains(q) }
    }

    private fun fill(list: LinearLayout) {
        list.removeAllViews()
        val shown = Session.entries.filter { matches(it) }.sortedBy { Sites.title(it).lowercase() }
        if (Session.entries.isEmpty()) {
            list.addView(Look.small(this, "No logins yet. Add one here or in the journal on ${pcName()}."))
            return
        }
        if (shown.isEmpty()) { list.addView(Look.small(this, "Nothing matches “$search”.")); return }
        val groups = shown.groupBy { it.optString("group").trim().lowercase() }
        val names = shown.filter { it.optString("group").isNotBlank() }
            .groupBy { it.optString("group").trim().lowercase() }
            .mapValues { (_, es) -> es.map { it.optString("group").trim() }.groupingBy { it }.eachCount().maxByOrNull { it.value }!!.key }
        groups[""]?.forEach { list.addView(loginRow(it, false)) }
        for (key in names.keys.sortedBy { names[it]!!.lowercase() }) {
            val folded = key in closed && search.isBlank()
            val head = Look.text(this, (if (folded) "▸  " else "▾  ") + names[key], 19f, Look.p.ink).apply {
                typeface = android.graphics.Typeface.create(Look.hand, android.graphics.Typeface.BOLD)
                setPadding(0, Look.dpi(context, 10), 0, Look.dpi(context, 4))
                setOnClickListener { if (key in closed) closed.remove(key) else closed.add(key); fill(list) }
            }
            list.addView(head)
            if (!folded) groups[key]?.forEach { list.addView(loginRow(it, true)) }
        }
    }

    private fun loginRow(e: JSONObject, inGroup: Boolean): View {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(Look.dpi(context, if (inGroup) 22 else 0), Look.dpi(context, 7), 0, Look.dpi(context, 7))
            isClickable = true
            background = android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(Look.withAlpha(Look.p.ink, 30)), null,
                android.graphics.drawable.ColorDrawable(android.graphics.Color.WHITE))
            setOnClickListener { showLogin(e.optString("id")) }
        }
        box.addView(Look.text(this, Sites.title(e), 20f))
        e.optString("user").takeIf { it.isNotBlank() }?.let { box.addView(Look.small(this, it)) }
        return box
    }

    // ---------------------------------------------------------------- one login
    private fun showLogin(id: String) {
        val e = find(id) ?: return showList()
        Session.touch()
        screen = Screen.LOGIN
        current = id
        clear()
        addLeft(Look.link(this, "‹ all logins", 17f) { showList() })
        heading(Sites.title(e))
        e.optString("changed").takeIf { it.isNotBlank() }?.let { c ->
            val d = try { SimpleDateFormat("yyyy-MM-dd", Locale.US).parse(c) } catch (x: Exception) { null }
            if (d != null) add(Look.subtitle(this, "changed " + SimpleDateFormat("MMMM d, yyyy", Locale.getDefault()).format(d))
                .apply { gravity = Gravity.END })
        }
        fun part(label: String, value: View, vararg acts: View) {
            add(Look.small(this, label), 14)
            add(Look.row(this, Look.wide(value), *acts))
        }
        if (e.optString("user").isNotBlank())
            part("username", Look.text(this, e.optString("user"), 20f).apply { setTextIsSelectable(true) },
                Look.link(this, "copy") { copy(e.optString("user"), false) })
        if (e.optString("password").isNotEmpty()) {
            val pw = Look.text(this, "••••••••••", 20f)
            var shown = false
            lateinit var show: TextView
            show = Look.link(this, "show") {
                shown = !shown
                pw.text = if (shown) e.optString("password") else "••••••••••"
                pw.typeface = if (shown) android.graphics.Typeface.MONOSPACE else Look.hand
                pw.setTextIsSelectable(shown)
                show.text = if (shown) "hide" else "show"
            }
            part("password", pw, show, Look.link(this, "copy") { copy(e.optString("password"), true) })
        }
        val url = e.optString("url").trim()
        if (url.isNotBlank())
            part("website", Look.link(this, url, 19f) {
                try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(if ("://" in url) url else "https://$url"))) } catch (x: Exception) { }
            })
        if (e.optString("group").isNotBlank()) part("group", Look.text(this, e.optString("group").trim(), 20f))
        if (e.optString("notes").isNotBlank()) part("notes", Look.text(this, e.optString("notes"), 19f).apply { setTextIsSelectable(true) })
        add(Look.rule(this), 22)
        add(Look.row(this, Look.link(this, "edit") { showEdit(id) }, Look.link(this, "delete this login") { delete(e) }, gap = 34), 6)
    }

    private fun copy(text: String, secret: Boolean) {
        val cm = getSystemService(ClipboardManager::class.java) ?: return
        val clip = ClipData.newPlainText("My Journal", text)
        if (secret) clip.description.extras = PersistableBundle().apply { putBoolean(ClipDescription.EXTRA_IS_SENSITIVE, true) }
        cm.setPrimaryClip(clip)
        if (secret) main.postDelayed({                    // cleared after 30 seconds, like the journal does
            try { if (cm.primaryClip?.getItemAt(0)?.text?.toString() == text) cm.clearPrimaryClip() } catch (x: Exception) { }
        }, 30000)
    }

    private fun delete(e: JSONObject) {
        AlertDialog.Builder(this)
            .setTitle("Delete this login?")
            .setMessage("${Sites.title(e)} and its password will be removed, here and from your journal on ${pcName()}.")
            .setPositiveButton("Delete") { _, _ ->
                Session.entries.remove(e)
                store.setGone(store.gone().put(e.optString("id"), Crypto.stamp()))
                Session.save(store)
                Sync.soon(this)
                showList()
            }
            .setNegativeButton("Keep it", null)
            .show()
    }

    // ---------------------------------------------------------------- adding or changing one
    private fun showEdit(id: String?) {
        val e = id?.let { find(it) }
        Session.touch()
        screen = Screen.EDIT
        current = id
        clear()
        addLeft(Look.link(this, "‹ cancel", 17f) { back() })
        heading(if (e == null) "A new login" else "Change this login")
        val fields = linkedMapOf(
            "site" to Look.field(this, "e.g. gmail"),
            "user" to Look.field(this, "your username or email"),
            "password" to Look.field(this, "its password"),
            "url" to Look.field(this, "e.g. mail.google.com"),
            "group" to Look.field(this, "e.g. work"),
            "notes" to Look.field(this, "anything else", multi = true))
        val labels = mapOf("site" to "title", "user" to "username", "password" to "password", "url" to "website",
            "group" to "group", "notes" to "notes")
        fields["password"]!!.typeface = android.graphics.Typeface.MONOSPACE
        for ((k, f) in fields) {
            f.setText(e?.optString(k) ?: "")
            add(Look.small(this, labels[k]!!), 12)
            add(f)
        }
        val err = Look.small(this, "", Look.p.red)
        add(err, 6)
        add(Look.row(this, Look.button(this, "Save") {
            val v = fields.mapValues { (k, f) -> if (k == "notes" || k == "password") f.text.toString() else f.text.toString().trim() }
            if (v["site"]!!.isEmpty() && v["url"]!!.isEmpty() && v["user"]!!.isEmpty()) {
                err.text = "Give it a title (or a website) first."
                return@button
            }
            val login = e ?: JSONObject().put("id", UUID.randomUUID().toString().replace("-", "").substring(0, 10))
            for ((k, x) in v) if (k == "group" && x.isEmpty()) login.remove("group") else login.put(k, x)
            login.put("changed", Crypto.today()).put("edited", Crypto.stamp())
            if (e == null) Session.entries.add(login)
            Session.save(store)
            Sync.soon(this)
            showLogin(login.optString("id"))
        }, Look.button(this, "Cancel", main = false) { back() }), 14)
    }
}
