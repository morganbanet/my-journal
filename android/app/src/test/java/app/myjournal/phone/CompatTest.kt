package app.myjournal.phone

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** The phone reads and writes exactly what the journal on your PC does (vectors made by journal.pyw). */
class CompatTest {
    private val v = JSONObject(javaClass.getResource("/vectors.json")!!.readText())

    @Test fun scryptMatchesPython() {
        val s = v.getJSONArray("scrypt")
        for (i in 0 until s.length()) {
            val t = s.getJSONObject(i)
            val out = Crypto.scrypt(t.getString("pw").toByteArray(), t.getString("salt").toByteArray(),
                t.getInt("n"), t.getInt("r"), t.getInt("p"), t.getString("out").length / 2)
            assertEquals(t.getString("out"), Crypto.hex(out))
        }
    }

    @Test fun opensTheJournalsVault() {
        val raw = Crypto.unb64(v.getString("vault"))
        val key = VaultFile.keyFor(raw, v.getString("password"))
        assertEquals(v.getString("key"), Crypto.b64(key))
        val es = VaultFile.open(raw, key)
        assertEquals(v.getJSONArray("entries").getJSONObject(0).getString("password"), es.getJSONObject(0).getString("password"))
        assertEquals("line one\nline two", es.getJSONObject(0).getString("notes"))
    }

    @Test(expected = BadPassword::class) fun wrongPassword() {
        val raw = Crypto.unb64(v.getString("vault"))
        VaultFile.open(raw, VaultFile.keyFor(raw, "nope"))
    }

    @Test fun sealsForTheJournal() {
        val raw = Crypto.unb64(v.getString("vault"))
        val key = Crypto.unb64(v.getString("key"))
        val es = VaultFile.open(raw, key)
        es.getJSONObject(0).put("user", "changed on the phone")
        es.put(JSONObject().put("id", "newone1234").put("site", "Added").put("password", "é/\"\\"))
        val mine = VaultFile.seal(es, key, VaultFile.salt(raw))
        assertEquals(2, VaultFile.open(mine, key).length())
        File("build/phone-sealed.b64").apply { parentFile?.mkdirs() }.writeText(Crypto.b64(mine))
        val msg = Link.seal(Crypto.unb64(v.getString("secret")), "phone123", "ask", JSONObject().put("op", "sync").put("n", "xyz"))
        File("build/phone-msg.json").writeText(msg.toString())
    }

    @Test fun opensTheJournalsMessage() {
        val m = Link.open(Crypto.unb64(v.getString("secret")), "phone123", "answer", v.getJSONObject("msg"))
        assertEquals("abc", m.getString("n"))
        assertTrue(m.getBoolean("ok"))
    }

    @Test fun pairingCode() {
        val p = Link.parsePairing(v.getString("pairing"))!!
        assertEquals("pc0123456789abcd", p.pc)
        assertEquals(47391, p.port)
        assertEquals(listOf("192.168.1.20", "10.0.0.5"), p.hosts)
        assertEquals(v.getString("secret"), Crypto.b64(p.secret))
    }

    @Test fun sitesLikeTheExtension() {
        val b = v.getJSONArray("base")
        for (i in 0 until b.length()) assertEquals(b.getJSONArray(i).getString(1), Sites.base(b.getJSONArray(i).getString(0)))
        val e = JSONObject().put("url", "https://accounts.google.com/signin")
        assertTrue(Sites.fits(e, "mail.google.com"))
        assertTrue(!Sites.fits(e, "google.evil.com"))
    }
}
