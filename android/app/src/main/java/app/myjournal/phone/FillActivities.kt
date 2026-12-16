package app.myjournal.phone

import android.app.assist.AssistStructure
import android.content.Intent
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.View
import android.view.autofill.AutofillManager
import android.widget.LinearLayout
import org.json.JSONObject

/** Opened from a sign-in page while your logins are locked: open them, then offer this site's. */
class UnlockActivity : PageActivity() {
    companion object { const val FOR_FILL = "for_fill" }

    private val structure: AssistStructure?
        @Suppress("DEPRECATION") get() = intent.getParcelableExtra(AutofillManager.EXTRA_ASSIST_STRUCTURE)

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        if (Session.isOpen()) return answer()
        if (store.pending() != null) showPassword(null) { answer() } else showUnlock { answer() }
    }

    private fun answer() {
        val form = structure?.let { Form.read(it) }
        if (form == null) { setResult(RESULT_CANCELED); finish(); return }
        setResult(RESULT_OK, Intent().putExtra(AutofillManager.EXTRA_AUTHENTICATION_RESULT, Fill.response(this, form)))
        finish()
    }
}

/** "Pick a login…": any of your logins, for a page whose site they don't name. */
class PickActivity : PageActivity() {
    companion object { const val DOMAIN = "domain" }

    private val structure: AssistStructure?
        @Suppress("DEPRECATION") get() = intent.getParcelableExtra(AutofillManager.EXTRA_ASSIST_STRUCTURE)

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        if (Session.isOpen()) showPick() else if (store.pending() != null) showPassword(null) { showPick() } else showUnlock { showPick() }
    }

    private fun showPick() {
        Session.touch()
        clear()
        val domain = intent.getStringExtra(DOMAIN).orEmpty()
        heading("Pick a login", if (domain.isNotEmpty()) "for $domain" else null)
        val f = Look.field(this, "search…")
        add(f, 10)
        val list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        add(list, 6)
        fun fill(q: String) {
            list.removeAllViews()
            val qs = q.trim().lowercase()
            Session.entries.filter { e -> qs.isEmpty() || listOf("site", "user", "url", "group").any { e.optString(it).lowercase().contains(qs) } }
                .sortedBy { Sites.title(it).lowercase() }
                .forEach { e -> list.addView(row(e)) }
            if (list.childCount == 0) list.addView(Look.small(this, "Nothing matches."))
        }
        f.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) = fill(s.toString())
        })
        fill("")
    }

    private fun row(e: JSONObject): View = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(0, Look.dpi(context, 8), 0, Look.dpi(context, 8))
        addView(Look.text(context, Sites.title(e), 20f))
        e.optString("user").takeIf { it.isNotBlank() }?.let { addView(Look.small(context, it)) }
        isClickable = true
        setOnClickListener { pick(e) }
    }

    private fun pick(e: JSONObject) {
        val form = structure?.let { Form.read(it) }
        val ds = form?.let { Fill.dataset(this, it, e) }
        if (ds == null) { setResult(RESULT_CANCELED); finish(); return }
        setResult(RESULT_OK, Intent().putExtra(AutofillManager.EXTRA_AUTHENTICATION_RESULT, ds))
        finish()
    }
}
