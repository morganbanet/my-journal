package app.myjournal.phone

import android.app.PendingIntent
import android.app.assist.AssistStructure
import android.content.Context
import android.content.Intent
import android.os.CancellationSignal
import android.service.autofill.AutofillService
import android.service.autofill.Dataset
import android.service.autofill.FillCallback
import android.service.autofill.FillRequest
import android.service.autofill.FillResponse
import android.service.autofill.SaveCallback
import android.service.autofill.SaveRequest
import android.text.InputType
import android.view.View
import android.view.autofill.AutofillId
import android.view.autofill.AutofillValue
import android.widget.RemoteViews
import org.json.JSONObject

/** The sign-in boxes on a page (or in an app), and which website it is. */
class Form(val user: AutofillId?, val pass: AutofillId?, val domain: String, val pkg: String) {
    val ids: Array<AutofillId> get() = listOfNotNull(user, pass).toTypedArray()

    companion object {
        fun read(st: AssistStructure): Form? {
            var domain = ""
            val texts = mutableListOf<AssistStructure.ViewNode>()
            var user: AutofillId? = null
            var pass: AutofillId? = null
            fun lower(s: CharSequence?) = s?.toString()?.lowercase() ?: ""
            fun walk(n: AssistStructure.ViewNode) {
                if (domain.isEmpty() && !n.webDomain.isNullOrBlank())
                    domain = n.webDomain!!.lowercase().removePrefix("www.").substringBefore(":")   // (no port)
                val id = n.autofillId
                if (id != null && n.autofillType == View.AUTOFILL_TYPE_TEXT && n.visibility == View.VISIBLE) {
                    val hints = n.autofillHints?.map { it.lowercase() } ?: emptyList()
                    val html = n.htmlInfo
                    val attrs = html?.attributes?.associate { (it.first ?: "").lowercase() to lower(it.second) } ?: emptyMap()
                    val type = attrs["type"] ?: ""
                    val words = listOf(lower(n.idEntry), lower(n.hint), attrs["name"] ?: "", attrs["id"] ?: "",
                        attrs["autocomplete"] ?: "").joinToString(" ")
                    val variation = n.inputType and InputType.TYPE_MASK_VARIATION
                    val isPass = hints.any { "password" in it } || type == "password" ||
                        (n.inputType and InputType.TYPE_MASK_CLASS == InputType.TYPE_CLASS_TEXT &&
                            variation in listOf(InputType.TYPE_TEXT_VARIATION_PASSWORD,
                                InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD, InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD)) ||
                        (n.inputType and InputType.TYPE_MASK_CLASS == InputType.TYPE_CLASS_NUMBER &&
                            variation == InputType.TYPE_NUMBER_VARIATION_PASSWORD)
                    val skip = type in listOf("hidden", "submit", "button", "checkbox", "radio", "search") ||
                        Regex("search|captcha|otp|one-time|code").containsMatchIn(words)
                    if (isPass) { if (pass == null) pass = id }
                    else if (!skip) {
                        val isUser = hints.any { it in listOf("username", "emailaddress", "email", "phone") } ||
                            type == "email" || Regex("user|email|e-mail|login|account|identifier").containsMatchIn(words)
                        if (isUser && user == null && pass == null) user = id
                        if (pass == null) texts.add(n)
                    }
                }
                for (i in 0 until n.childCount) walk(n.getChildAt(i))
            }
            for (i in 0 until st.windowNodeCount) walk(st.getWindowNodeAt(i).rootViewNode)
            if (user == null && pass != null) user = texts.lastOrNull()?.autofillId      // the box just before it
            if (user == null && pass == null) return null
            return Form(user, pass, domain, st.activityComponent?.packageName ?: "")
        }
    }
}

object Fill {
    private var rc = 1
    fun requestCode() = synchronized(this) { rc++ }

    fun row(ctx: Context, title: String, sub: String?): RemoteViews =
        RemoteViews(ctx.packageName, R.layout.autofill_item).apply {
            setTextViewText(R.id.title, title)
            if (sub.isNullOrEmpty()) setViewVisibility(R.id.sub, View.GONE) else setTextViewText(R.id.sub, sub)
        }

    fun matches(form: Form): List<JSONObject> =
        if (form.domain.isEmpty()) emptyList()
        else Session.entries.filter { Sites.fits(it, form.domain) && (it.optString("password").isNotEmpty() || it.optString("user").isNotEmpty()) }
            .sortedBy { Sites.title(it).lowercase() }

    @Suppress("DEPRECATION")
    fun dataset(ctx: Context, form: Form, e: JSONObject): Dataset? {
        val b = Dataset.Builder(row(ctx, Sites.title(e), e.optString("user").ifEmpty { null }))
        var any = false
        if (form.user != null && e.optString("user").isNotEmpty()) { b.setValue(form.user, AutofillValue.forText(e.optString("user"))); any = true }
        if (form.pass != null && e.optString("password").isNotEmpty()) { b.setValue(form.pass, AutofillValue.forText(e.optString("password"))); any = true }
        return if (any) b.build() else null
    }

    /** The logins for this page, and "Pick a login…" for any other. */
    @Suppress("DEPRECATION")
    fun response(ctx: Context, form: Form): FillResponse {
        val r = FillResponse.Builder()
        for (e in matches(form).take(6)) dataset(ctx, form, e)?.let { r.addDataset(it) }
        val pick = Intent(ctx, PickActivity::class.java).putExtra(PickActivity.DOMAIN, form.domain)
        val pi = PendingIntent.getActivity(ctx, requestCode(), pick, PendingIntent.FLAG_MUTABLE or PendingIntent.FLAG_CANCEL_CURRENT)
        val d = Dataset.Builder(row(ctx, "Pick a login…", "from My Journal"))
        for (id in form.ids) d.setValue(id, null)
        d.setAuthentication(pi.intentSender)
        r.addDataset(d.build())
        return r.build()
    }
}

class JournalAutofillService : AutofillService() {
    @Suppress("DEPRECATION")
    override fun onFillRequest(request: FillRequest, cancel: CancellationSignal, callback: FillCallback) {
        val st = request.fillContexts.lastOrNull()?.structure ?: return callback.onSuccess(null)
        if (st.activityComponent?.packageName == packageName) return callback.onSuccess(null)
        val form = Form.read(st)
        android.util.Log.d("MyJournalFill", "fill request: site=${form?.domain} user=${form?.user != null} " +
            "password=${form?.pass != null} open=${Session.isOpen()}")
        if (form == null) return callback.onSuccess(null)
        val store = Store(this)
        if (store.paired() == null || store.vault() == null) return callback.onSuccess(null)
        if (Session.isOpen()) {
            Session.touch()
            return callback.onSuccess(Fill.response(this, form))
        }
        // locked: one row that unlocks with your fingerprint, then shows the logins for this site
        val unlock = Intent(this, UnlockActivity::class.java).putExtra(UnlockActivity.FOR_FILL, true)
        val pi = PendingIntent.getActivity(this, Fill.requestCode(), unlock,
            PendingIntent.FLAG_MUTABLE or PendingIntent.FLAG_CANCEL_CURRENT)
        callback.onSuccess(FillResponse.Builder()
            .setAuthentication(form.ids, pi.intentSender, Fill.row(this, "My Journal", "Tap to open your logins"))
            .build())
    }

    override fun onSaveRequest(request: SaveRequest, callback: SaveCallback) = callback.onSuccess()
}
