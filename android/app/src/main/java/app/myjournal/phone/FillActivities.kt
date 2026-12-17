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
        add(Look.row(this, Glass(this), Look.wide(f), gap = 10))
        val at = body.childCount
        var count = 0
        fun fill(q: String) {
            repeat(count) { body.removeViewAt(at) }
            val qs = q.trim().lowercase()
            val rows = Session.entries.filter { e -> qs.isEmpty() || listOf("site", "user", "url", "group").any { e.optString(it).lowercase().contains(qs) } }
                .sortedBy { it.optString("site").trim().lowercase().ifEmpty { "\uffff" } }
                .map { row(it) }
                .ifEmpty { listOf(Look.small(this, "no matches")) }
            rows.forEachIndexed { i, v -> body.addView(v, at + i, Sheet.LP(indent = if (v is LinearLayout) Look.dpi(this, -6) else 0)) }
            count = rows.size
        }
        f.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) = fill(s.toString())
        })
        fill("")
    }

    /** A login: its title, and its username pencilled at the right, as in the list. */
    private fun row(e: JSONObject): View {
        val site = e.optString("site").trim()
        val title = Look.wide(Look.one(this, site.ifEmpty { Sites.title(e) }, Look.BIG, Look.p.ink))
        val user = Look.one(this, e.optString("user").trim(), Look.SMALL, Look.p.pencil).apply {
            maxWidth = (resources.displayMetrics.widthPixels * .42f).toInt()
        }
        return Look.tappable(this, Look.row(this, title, user, gap = 12)) { pick(e) }
    }

    private fun pick(e: JSONObject) {
        val form = structure?.let { Form.read(it) }
        val ds = form?.let { Fill.dataset(this, it, e) }
        if (ds == null) { setResult(RESULT_CANCELED); finish(); return }
        setResult(RESULT_OK, Intent().putExtra(AutofillManager.EXTRA_AUTHENTICATION_RESULT, ds))
        finish()
    }
}
