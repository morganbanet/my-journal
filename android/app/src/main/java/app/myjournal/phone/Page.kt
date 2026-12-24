package app.myjournal.phone

import android.app.Activity
import android.app.KeyguardManager
import android.hardware.biometrics.BiometricManager
import android.hardware.biometrics.BiometricPrompt
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.inputmethod.EditorInfo
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray

/** A screen on the journal's paper: everything in this app is one of these. */
abstract class PageActivity : Activity() {
    protected lateinit var root: FrameLayout
    protected lateinit var scroll: ScrollView
    protected lateinit var body: Sheet
    private lateinit var page: PageBackground
    protected val store by lazy { Store(this) }
    /** Something of this app's own is over it for a moment (the fingerprint or PIN screen, the QR scanner):
     *  leaving for that isn't leaving the app. */
    protected var busy = false
    protected val main = Handler(Looper.getMainLooper())

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        Look.init(this)
        window.setDecorFitsSystemWindows(false)
        page = PageBackground(this)
        root = FrameLayout(this)
        root.background = page
        scroll = ScrollView(this).apply { isFillViewport = true; isVerticalScrollBarEnabled = false; defaultFocusHighlightEnabled = false }
        body = Sheet(this)
        scroll.addView(body, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.addView(scroll)
        root.setOnApplyWindowInsetsListener { v, ins ->
            val bars = ins.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
            val ime = ins.getInsets(WindowInsets.Type.ime())
            page.top = bars.top.toFloat()
            val m = Look.dpi(this, 7)
            val pad = Look.dpi(this, 24)
            scroll.setPadding(0, 0, 0, 0)
            (scroll.layoutParams as FrameLayout.LayoutParams).setMargins(bars.left + m, bars.top + m, bars.right + m,
                maxOf(bars.bottom, ime.bottom) + m)
            body.setPadding(pad + Look.dpi(this, 8), Look.dpi(this, 14), pad, Look.dpi(this, 28))
            scroll.requestLayout()
            v.invalidate()
            WindowInsets.CONSUMED
        }
        setContentView(root)
        window.decorView.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS   // (nothing here to fill in)
        window.insetsController?.setSystemBarsAppearance(0,
            WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS)
        onBackInvokedDispatcher.registerOnBackInvokedCallback(0) { if (!back()) finish() }
    }

    /** Back: true if the screen went back somewhere itself. */
    open fun back(): Boolean = false

    protected fun clear(): Sheet {
        currentFocus?.let { getSystemService(android.view.inputmethod.InputMethodManager::class.java)?.hideSoftInputFromWindow(it.windowToken, 0) }
        body.removeAllViews()
        body.head = 0
        scroll.scrollTo(0, 0)
        return body
    }

    /** Onto the page, on the next ruled line ([skip] lines further down): across the page, or just as wide as it is
     *  ([full] false), set in by [indent] dp or at [gravity]. */
    protected fun add(v: View, skip: Int = 0, full: Boolean = true, gravity: Int = Gravity.START, indent: Int = 0, at: Int = -1): View {
        body.addView(v, at, Sheet.LP(skip, gravity, Look.dpi(this, indent), full))
        return v
    }

    /** The page's title, as in the journal: written large, [right] beside it (lock), [sub] pencilled under it at
     *  the right, and [back] (‹ all logins) over it. The page's ruled lines start below. */
    protected fun heading(title: String, sub: String? = null, right: View? = null, back: View? = null): TextView? {
        val h = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        if (back != null) h.addView(back, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        val t = Look.title(this, title)
        h.addView(if (right == null) t else Look.row(this, Look.wide(t), right).apply { gravity = Gravity.CENTER_VERTICAL })
        var subView: TextView? = null
        if (sub != null) {
            subView = Look.subtitle(this, sub).apply { gravity = Gravity.END; setPadding(0, 0, 0, Look.dpi(context, 2)) }
            h.addView(subView)
        }
        body.addView(h, Sheet.LP())
        body.head = body.childCount
        return subView
    }

    // ---------------------------------------------------------------- opening your logins
    fun deviceLock(): Boolean = getSystemService(KeyguardManager::class.java)?.isDeviceSecure == true

    private fun prompt(title: String, sub: String?, ok: () -> Unit, no: (String?) -> Unit) {
        val auth = BiometricManager.Authenticators.BIOMETRIC_STRONG or BiometricManager.Authenticators.DEVICE_CREDENTIAL
        val b = BiometricPrompt.Builder(this).setTitle(title).setAllowedAuthenticators(auth)
        if (sub != null) b.setSubtitle(sub)
        busy = true
        b.build().authenticate(CancellationSignal(), mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult?) { busy = false; ok() }
            override fun onAuthenticationError(code: Int, msg: CharSequence?) { busy = false; no(msg?.toString()) }
        })
    }

    /** With your fingerprint or screen lock (once the journal's password or PIN has been typed here once). */
    protected fun openWithDevice(done: () -> Unit, failed: (String?) -> Unit) {
        prompt("Open your passwords", "My Journal", {
            try {
                Session.open(store.key(), store.vault()!!)
                done()
            } catch (e: Exception) {
                store.dropKey()                      // (the phone's lock was changed: type the password once more)
                failed("Type your journal's password or PIN this time.")
            }
        }, failed)
    }

    /** With your journal's password, or its PIN: slow on purpose, so it's worked out away from the screen. After a few
     *  wrong ones in a row, the next has to be waited for (Tries), so a PIN can't be found by trying them all. */
    protected fun openWithPassword(pw: String, done: () -> Unit, failed: (String) -> Unit) {
        val left = Tries.left(store.tries(), System.currentTimeMillis())
        if (left > 0) return failed(Tries.says(left))
        store.setTries(Tries.another(store.tries(), System.currentTimeMillis()))   // (counted before it's checked)
        Thread {
            val err: String? = try {
                val pending = store.pending()
                if (pending != null) {                     // changed on your PC: its copy, with the new password
                    val key = VaultFile.keyFor(pending, pw)
                    VaultFile.open(pending, key)
                    val old = Session.key()
                    if (store.dirty && old != null) {      // changes made here: sealed again with the new password
                        store.setVault(VaultFile.seal(JSONArray(Session.entries), key, VaultFile.salt(pending)))
                    } else store.setVault(pending)
                    store.setPending(null)
                    Session.open(key, store.vault()!!)
                    store.dropKey()
                } else {
                    val raw = store.vault()!!
                    Session.open(VaultFile.keyFor(raw, pw), raw)
                }
                store.setTries(null)
                null
            } catch (e: BadPassword) {
                val wait = Tries.left(store.tries(), System.currentTimeMillis())
                if (wait > 0) Tries.says(wait) else "That doesn't open your journal."
            }
            catch (e: Exception) { "Couldn't open them: ${e.message ?: "something went wrong"}." }
            main.post {
                if (err != null) failed(err)
                else if (!store.hasKey() && deviceLock()) {
                    val key = Session.key()
                    if (key == null) { done(); return@post }
                    Keys.ensure(Keys.VAULT)
                    prompt("Open them with your fingerprint next time?", "or your screen lock", {
                        try { store.keepKey(key) } catch (e: Exception) { }
                        done()
                    }, { done() })
                } else done()
            }
        }.start()
    }

    /** The "locked" page: your fingerprint or screen lock, or the journal's password or PIN. */
    protected fun showUnlock(message: String? = null, opened: () -> Unit) {
        val b = clear()
        val pending = store.pending() != null
        val useDevice = store.hasKey() && deviceLock() && !pending
        heading("Passwords", "kept under lock and key")
        val lock = Padlock(this, 58f) { Look.p.tabs[3] }
        add(lock, skip = 2, full = false, gravity = Gravity.CENTER_HORIZONTAL)
        add(Look.text(this, "Locked").apply { gravity = Gravity.CENTER }, skip = 1)
        val err = Look.small(this, message ?: "", Look.p.red).apply { gravity = Gravity.CENTER }
        if (useDevice) {
            add(Look.small(this, "they open with your fingerprint or screen lock").apply { gravity = Gravity.CENTER })
            add(err)
            val open = Look.button(this, "Open") { openWithDevice(opened) { err.text = it ?: "" } }
            add(open, full = false, gravity = Gravity.CENTER_HORIZONTAL)
            add(Look.link(this, "use your journal's password or PIN", Look.SMALL + 1) { showPassword(null, opened) }, skip = 1,
                full = false, gravity = Gravity.CENTER_HORIZONTAL)
            if (message == null) open.post { open.performClick() }
        } else {
            b.removeAllViews()
            showPassword(message, opened)
        }
    }

    protected fun showPassword(message: String?, opened: () -> Unit) {
        clear()
        val pending = store.pending() != null
        heading("Open your passwords")
        add(Look.lines(this, if (pending) "Your journal opens with a new password or PIN on ${pcName()}. Type it here."
            else "Type your journal's password or PIN: the one that opens My Journal on ${pcName()}.", Look.BIG, Look.p.ink))
        if (deviceLock() && !store.hasKey())
            add(Look.lines(this, "Just this once: after that, your fingerprint or screen lock opens them."))
        val f = Look.field(this, "password or PIN", secret = true)
        f.typeface = android.graphics.Typeface.MONOSPACE       // (every character plain, as in the journal: l, 1 and I differ)
        f.textSize = 17f
        var shown = false
        lateinit var eye: TextView
        eye = Look.link(this, "show") {
            shown = !shown
            f.transformationMethod = if (shown) null else android.text.method.PasswordTransformationMethod.getInstance()
            f.setSelection(f.text.length)
            eye.text = if (shown) "hide" else "show"
        }
        add(Look.row(this, Look.wide(f), eye), skip = 1)
        val err = Look.small(this, message ?: "", Look.p.red)
        add(err)
        lateinit var go: TextView
        fun submit() {
            if (f.text.isEmpty()) return
            go.isEnabled = false; err.setTextColor(Look.p.pencil); err.text = "Opening…"
            openWithPassword(f.text.toString(), { opened() }) { e ->
                go.isEnabled = true; err.setTextColor(Look.p.red); err.text = e; f.selectAll()
            }
        }
        go = Look.button(this, "Open") { submit() }
        add(go, full = false)
        f.imeOptions = EditorInfo.IME_ACTION_GO
        f.setOnEditorActionListener { _, a, ev ->
            if (a == EditorInfo.IME_ACTION_GO || ev?.keyCode == KeyEvent.KEYCODE_ENTER) { submit(); true } else false
        }
        f.requestFocus()
        window.setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE)
    }

    fun pcName() = store.paired()?.pcName?.takeIf { it.isNotBlank() && it != "your PC" } ?: "your PC"
}
