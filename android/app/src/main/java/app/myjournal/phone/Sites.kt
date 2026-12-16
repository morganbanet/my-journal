package app.myjournal.phone

import org.json.JSONObject
import java.net.URI

/** Which logins are for which website: the same rules the journal's browser extension uses. */
object Sites {
    private val SHARED = listOf("github.io", "gitlab.io", "blogspot.com", "herokuapp.com", "netlify.app", "vercel.app",
        "pages.dev", "web.app", "firebaseapp.com", "appspot.com", "azurewebsites.net", "cloudfront.net", "onrender.com",
        "glitch.me", "neocities.org", "wordpress.com", "tumblr.com", "substack.com", "myshopify.com",
        "s3.amazonaws.com", "workers.dev", "fly.dev", "repl.co", "ngrok.io", "ngrok-free.app")
    private val TWO_PART = setOf("co", "com", "net", "org", "gov", "ac", "edu", "ltd", "plc", "me", "nhs", "sch", "nic")
    private val THREE_PART = listOf("service.gov.uk", "campaign.gov.uk", "blogspot.co.uk")

    fun hostOf(url: String?): String {
        var u = (url ?: "").trim()
        if (u.isEmpty()) return ""
        if (!u.contains("://")) u = "https://$u"
        val h = try { URI(u).host ?: "" } catch (e: Exception) { "" }
        val l = h.lowercase().trimEnd('.')
        return if (l.startsWith("www.")) l.substring(4) else l
    }

    fun loginHosts(e: JSONObject): Set<String> {
        val out = mutableSetOf<String>()
        val h = hostOf(e.optString("url"))
        if (h.isNotEmpty()) out.add(h)
        val site = e.optString("site").trim()
        if (h.isEmpty() && site.contains(".") && !site.contains(" ")) {
            val s = hostOf(site)
            if (s.contains(".")) out.add(s)
        }
        return out
    }

    fun base(host: String): String {
        val parts = host.split(".")
        if (parts.size < 2 || host.replace(".", "").all { it.isDigit() } || host.contains(":") || host.contains("[")) return host
        for (s in SHARED) if (host == s || host.endsWith(".$s")) return host
        for (e in THREE_PART) if (host.endsWith(".$e")) return parts.takeLast(4).joinToString(".")
        val n = if (parts.size >= 3 && parts.last().length == 2 && parts[parts.size - 2] in TWO_PART) 3 else 2
        return parts.takeLast(n).joinToString(".")
    }

    fun fits(e: JSONObject, pageHost: String): Boolean {
        if (pageHost.isEmpty()) return false
        val b = base(pageHost.lowercase().removePrefix("www."))
        return loginHosts(e).any { base(it) == b }
    }

    fun title(e: JSONObject) = e.optString("site").trim().ifEmpty { hostOf(e.optString("url")).ifEmpty { "(no title)" } }
}
