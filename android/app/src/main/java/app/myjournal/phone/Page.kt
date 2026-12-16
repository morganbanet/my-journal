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
    protected lateinit var body: LinearLayout
    private lateinit var page: PageBackground
    protected val store by lazy { Store(this) }
    protected val main = Handler(Looper.getMainLooper())

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        Look.init(this)
        window.setDecorFitsSystemWindows(false)
        page = PageBackground(this)
        root = FrameLayout(this)
        root.background = page
        scroll = ScrollView(this).apply { isFillViewport = true; isVerticalScrollBarEnabled = false }
        body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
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
            body.setPadding(pad, Look.dpi(this, 18), pad, Look.dpi(this, 28))
            scroll.requestLayout()
            v.invalidate()
            WindowInsets.CONSUMED
        }
        setContentView(root)
        window.insetsController?.setSystemBarsAppearance(0,
            WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS)
        onBackInvokedDispatcher.registerOnBackInvokedCallback(0) { if (!back()) finish() }
    }

    /** Back: true if the screen went back somewhere itself. */
    open fun back(): Boolean = false

    protected fun clear(): LinearLayout {
        body.removeAllViews()
        scroll.scrollTo(0, 0)
        return body
    }

    protected fun add(v: View, top: Int = 0): View {
        val h = (v.layoutParams as? ViewGroup.LayoutParams)?.height ?: ViewGroup.LayoutParams.WRAP_CONTENT   // (a rule's own height)
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, h)
        lp.topMargin = Look.dpi(this, top)
        body.addView(v, lp)
        return v
    }

    protected fun addLeft(v: View, top: Int = 0): View {
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lp.topMargin = Look.dpi(this, top)
        body.addView(v, lp)
        return v
    }

    protected fun heading(title: String, sub: String? = null, right: View? = null) {
        val t = Look.title(this, title)
        add(if (right == null) t else Look.row(this, Look.wide(t), right))
        if (sub != null) add(Look.subtitle(this, sub).apply { gravity = Gravity.END })
    }

    // ---------------------------------------------------------------- opening your logins
    fun deviceLock(): Boolean = getSystemService(KeyguardManager::class.java)?.isDeviceSecure == true

    private fun prompt(title: String, sub: String?, ok: () -> Unit, no: (String?) -> Unit) {
        val auth = BiometricManager.Authenticators.BIOMETRIC_STRONG or BiometricManager.Authenticators.DEVICE_CREDENTIAL
        val b = BiometricPrompt.Builder(this).setTitle(title).setAllowedAuthenticators(auth)
        if (sub != null) b.setSubtitle(sub)
        b.build().authenticate(CancellationSignal(), mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult?) = ok()
            override fun onAuthenticationError(code: Int, msg: CharSequence?) = no(msg?.toString())
        })
    }

    /** With your fingerprint or screen lock (once the journal's password has been typed here once). */
    protected fun openWithDevice(done: () -> Unit, failed: (String?) -> Unit) {
        prompt("Open your passwords", "My Journal", {
            try {
                Session.open(store.key(), store.vault()!!)
                done()
            } catch (e: Exception) {
                store.dropKey()                      // (the phone's lock was changed: type the password once more)
                failed("Type your journal's password this time.")
            }
        }, failed)
    }

    /** With your journal's password: slow on purpose, so it's worked out away from the screen. */
    protected fun openWithPassword(pw: String, done: () -> Unit, failed: (String) -> Unit) {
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
                null
            } catch (e: BadPassword) { "That's not your journal's password." }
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

    /** The "locked" page: your fingerprint or screen lock, or the journal's password. */
    protected fun showUnlock(message: String? = null, opened: () -> Unit) {
        val b = clear()
        val pending = store.pending() != null
        val useDevice = store.hasKey() && deviceLock() && !pending
        heading("Passwords", "kept under lock and key")
        add(Look.gap(this, 30))
        val lock = Padlock(this, 54f) { Look.p.tab }
        addLeft(lock).apply { (layoutParams as LinearLayout.LayoutParams).gravity = Gravity.CENTER_HORIZONTAL }
        add(Look.text(this, "Locked", 22f).apply { gravity = Gravity.CENTER }, 12)
        val err = Look.small(this, message ?: "", Look.p.red).apply { gravity = Gravity.CENTER }
        if (useDevice) {
            add(Look.small(this, "they open with your fingerprint or screen lock").apply { gravity = Gravity.CENTER })
            add(err, 6)
            val open = Look.button(this, "Open") { openWithDevice(opened) { err.text = it ?: "" } }
            addLeft(open, 22).apply { (layoutParams as LinearLayout.LayoutParams).gravity = Gravity.CENTER_HORIZONTAL }
            addLeft(Look.link(this, "use your journal's password instead", 17f) { showPassword(null, opened) }, 18)
                .apply { (layoutParams as LinearLayout.LayoutParams).gravity = Gravity.CENTER_HORIZONTAL }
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
        add(Look.text(this, if (pending) "Your journal's password was changed on ${pcName()}. Type the new one."
            else "Type your journal's password: the one that opens My Journal on ${pcName()}."), 16)
        if (deviceLock() && !store.hasKey())
            add(Look.small(this, "Just this once: after that, your fingerprint or screen lock opens them."), 6)
        val f = Look.field(this, "your journal's password", secret = true)
        var shown = false
        lateinit var eye: TextView
        eye = Look.link(this, "show", 17f) {
            shown = !shown
            f.transformationMethod = if (shown) null else android.text.method.PasswordTransformationMethod.getInstance()
            f.setSelection(f.text.length)
            eye.text = if (shown) "hide" else "show"
        }
        add(Look.row(this, Look.wide(f), eye), 18)
        val err = Look.small(this, message ?: "", Look.p.red)
        add(err, 4)
        lateinit var go: TextView
        fun submit() {
            if (f.text.isEmpty()) return
            go.isEnabled = false; err.setTextColor(Look.p.pencil); err.text = "Opening…"
            openWithPassword(f.text.toString(), { opened() }) { e ->
                go.isEnabled = true; err.setTextColor(Look.p.red); err.text = e; f.selectAll()
            }
        }
        go = Look.button(this, "Open") { submit() }
        addLeft(go, 16)
        f.imeOptions = EditorInfo.IME_ACTION_GO
        f.setOnEditorActionListener { _, a, ev ->
            if (a == EditorInfo.IME_ACTION_GO || ev?.keyCode == KeyEvent.KEYCODE_ENTER) { submit(); true } else false
        }
        f.requestFocus()
        window.setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE)
    }

    fun pcName() = store.paired()?.pcName?.takeIf { it.isNotBlank() && it != "your PC" } ?: "your PC"
}
