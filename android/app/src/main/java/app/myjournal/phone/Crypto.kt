package app.myjournal.phone

import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.security.SecureRandom
import java.text.SimpleDateFormat
import java.util.Base64
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.zip.Deflater
import java.util.zip.Inflater
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/** Wrong password (or a file that's been tampered with): AES-GCM wouldn't open it. */
class BadPassword : Exception("wrong password")

object Crypto {
    private val rng = SecureRandom()

    fun random(n: Int) = ByteArray(n).also { rng.nextBytes(it) }

    fun b64(b: ByteArray): String = Base64.getEncoder().encodeToString(b)
    fun unb64(s: String): ByteArray = Base64.getDecoder().decode(s)
    fun hex(b: ByteArray) = b.joinToString("") { "%02x".format(it) }

    fun hmac(key: ByteArray, data: ByteArray): ByteArray =
        Mac.getInstance("HmacSHA256").run { init(SecretKeySpec(key, "HmacSHA256")); doFinal(data) }

    /** AES-256-GCM: the ciphertext with its 16-byte tag on the end. */
    fun seal(key: ByteArray, nonce: ByteArray, plain: ByteArray, aad: ByteArray): ByteArray =
        Cipher.getInstance("AES/GCM/NoPadding").run {
            init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, nonce))
            updateAAD(aad)
            doFinal(plain)
        }

    fun open(key: ByteArray, nonce: ByteArray, sealed: ByteArray, aad: ByteArray): ByteArray =
        try {
            Cipher.getInstance("AES/GCM/NoPadding").run {
                init(Cipher.DECRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, nonce))
                updateAAD(aad)
                doFinal(sealed)
            }
        } catch (e: javax.crypto.AEADBadTagException) {
            throw BadPassword()
        }

    // ---------------------------------------------------------------- scrypt (RFC 7914)
    private fun pbkdf2(pw: ByteArray, salt: ByteArray, len: Int): ByteArray {
        val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(pw, "HmacSHA256")) }
        val out = ByteArray(len)
        var block = 1
        var at = 0
        while (at < len) {
            mac.update(salt)
            mac.update(byteArrayOf((block ushr 24).toByte(), (block ushr 16).toByte(), (block ushr 8).toByte(), block.toByte()))
            val u = mac.doFinal()
            System.arraycopy(u, 0, out, at, minOf(u.size, len - at))
            at += u.size
            block++
        }
        return out
    }

    private fun salsa8(b: IntArray, x: IntArray) {
        System.arraycopy(b, 0, x, 0, 16)
        fun r(a: Int, n: Int) = (a shl n) or (a ushr (32 - n))
        for (i in 0 until 4) {
            x[4] = x[4] xor r(x[0] + x[12], 7); x[8] = x[8] xor r(x[4] + x[0], 9)
            x[12] = x[12] xor r(x[8] + x[4], 13); x[0] = x[0] xor r(x[12] + x[8], 18)
            x[9] = x[9] xor r(x[5] + x[1], 7); x[13] = x[13] xor r(x[9] + x[5], 9)
            x[1] = x[1] xor r(x[13] + x[9], 13); x[5] = x[5] xor r(x[1] + x[13], 18)
            x[14] = x[14] xor r(x[10] + x[6], 7); x[2] = x[2] xor r(x[14] + x[10], 9)
            x[6] = x[6] xor r(x[2] + x[14], 13); x[10] = x[10] xor r(x[6] + x[2], 18)
            x[3] = x[3] xor r(x[15] + x[11], 7); x[7] = x[7] xor r(x[3] + x[15], 9)
            x[11] = x[11] xor r(x[7] + x[3], 13); x[15] = x[15] xor r(x[11] + x[7], 18)
            x[1] = x[1] xor r(x[0] + x[3], 7); x[2] = x[2] xor r(x[1] + x[0], 9)
            x[3] = x[3] xor r(x[2] + x[1], 13); x[0] = x[0] xor r(x[3] + x[2], 18)
            x[6] = x[6] xor r(x[5] + x[4], 7); x[7] = x[7] xor r(x[6] + x[5], 9)
            x[4] = x[4] xor r(x[7] + x[6], 13); x[5] = x[5] xor r(x[4] + x[7], 18)
            x[11] = x[11] xor r(x[10] + x[9], 7); x[8] = x[8] xor r(x[11] + x[10], 9)
            x[9] = x[9] xor r(x[8] + x[11], 13); x[10] = x[10] xor r(x[9] + x[8], 18)
            x[12] = x[12] xor r(x[15] + x[14], 7); x[13] = x[13] xor r(x[12] + x[15], 9)
            x[14] = x[14] xor r(x[13] + x[12], 13); x[15] = x[15] xor r(x[14] + x[13], 18)
        }
        for (i in 0 until 16) b[i] += x[i]
    }

    private fun blockMix(b: IntArray, y: IntArray, r: Int, t: IntArray, x: IntArray) {
        System.arraycopy(b, (2 * r - 1) * 16, t, 0, 16)
        for (i in 0 until 2 * r) {
            for (k in 0 until 16) t[k] = t[k] xor b[i * 16 + k]
            salsa8(t, x)
            System.arraycopy(t, 0, y, (if (i % 2 == 0) i / 2 else r + i / 2) * 16, 16)
        }
    }

    fun scrypt(pw: ByteArray, salt: ByteArray, n: Int, r: Int, p: Int, len: Int): ByteArray {
        require(n > 1 && n and (n - 1) == 0) { "N must be a power of 2" }
        val b = pbkdf2(pw, salt, p * 128 * r)
        val words = 32 * r
        val v = IntArray(words * n)
        var x = IntArray(words)
        var y = IntArray(words)
        val t = IntArray(16)
        val s = IntArray(16)
        for (blk in 0 until p) {
            val off = blk * 128 * r
            for (k in 0 until words) {
                val o = off + k * 4
                x[k] = (b[o].toInt() and 0xff) or ((b[o + 1].toInt() and 0xff) shl 8) or
                        ((b[o + 2].toInt() and 0xff) shl 16) or ((b[o + 3].toInt() and 0xff) shl 24)
            }
            for (i in 0 until n) {
                System.arraycopy(x, 0, v, i * words, words)
                blockMix(x, y, r, t, s)
                val z = x; x = y; y = z
            }
            for (i in 0 until n) {
                val j = x[(2 * r - 1) * 16] and (n - 1)
                for (k in 0 until words) x[k] = x[k] xor v[j * words + k]
                blockMix(x, y, r, t, s)
                val z = x; x = y; y = z
            }
            for (k in 0 until words) {
                val o = off + k * 4
                b[o] = x[k].toByte(); b[o + 1] = (x[k] ushr 8).toByte()
                b[o + 2] = (x[k] ushr 16).toByte(); b[o + 3] = (x[k] ushr 24).toByte()
            }
        }
        return pbkdf2(pw, b, len)
    }

    fun zip(data: ByteArray): ByteArray {
        val d = Deflater(6)
        d.setInput(data); d.finish()
        val out = ByteArrayOutputStream()
        val buf = ByteArray(8192)
        while (!d.finished()) out.write(buf, 0, d.deflate(buf))
        d.end()
        return out.toByteArray()
    }

    fun unzip(data: ByteArray): ByteArray {
        val i = Inflater()
        i.setInput(data)
        val out = ByteArrayOutputStream()
        val buf = ByteArray(8192)
        while (!i.finished()) {
            val n = i.inflate(buf)
            if (n == 0 && (i.needsInput() || i.needsDictionary())) break
            out.write(buf, 0, n)
        }
        i.end()
        return out.toByteArray()
    }

    /** When a login was last changed (UTC, to the second): the same stamps the journal on your PC writes. */
    fun stamp(): String = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US)
        .apply { timeZone = TimeZone.getTimeZone("UTC") }.format(Date())

    fun today(): String = SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date())
}

/** Your logins as the journal seals them: "MYJOURNAL-BACKUP", a label line (JSON: the salt, the nonce...),
 *  then the logins as zlib-packed JSON, under AES-256-GCM with a key made from your journal's password. */
object VaultFile {
    private val MAGIC = "MYJOURNAL-BACKUP\n".toByteArray()

    fun head(raw: ByteArray): JSONObject? {
        if (raw.size < MAGIC.size || !raw.copyOfRange(0, MAGIC.size).contentEquals(MAGIC)) return null
        val end = (MAGIC.size until raw.size).firstOrNull { raw[it] == '\n'.code.toByte() } ?: return null
        return try { JSONObject(String(raw, MAGIC.size, end - MAGIC.size, Charsets.UTF_8)) } catch (e: Exception) { null }
    }

    fun salt(raw: ByteArray): ByteArray = Crypto.unb64(head(raw)!!.getString("salt"))

    /** The key your journal's password makes for this file (a second or so: it's meant to be slow). */
    fun keyFor(raw: ByteArray, password: String): ByteArray {
        val h = head(raw) ?: throw IllegalArgumentException("not a My Journal file")
        return Crypto.scrypt(password.toByteArray(Charsets.UTF_8), Crypto.unb64(h.getString("salt")),
            h.getInt("n"), h.getInt("r"), h.getInt("p"), 32)
    }

    fun open(raw: ByteArray, key: ByteArray): JSONArray {
        val h = head(raw) ?: throw IllegalArgumentException("not a My Journal file")
        val end = (MAGIC.size until raw.size).first { raw[it] == '\n'.code.toByte() } + 1
        val plain = Crypto.open(key, Crypto.unb64(h.getString("nonce")), raw.copyOfRange(end, raw.size),
            raw.copyOfRange(0, end))
        return JSONArray(String(Crypto.unzip(plain), Charsets.UTF_8))
    }

    fun seal(entries: JSONArray, key: ByteArray, salt: ByteArray): ByteArray {
        val nonce = Crypto.random(12)
        val head = JSONObject()
            .put("app", "My Journal")
            .put("made", SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US).format(Date()))
            .put("kdf", "scrypt").put("n", 32768).put("r", 8).put("p", 1)
            .put("cipher", "AES-256-GCM")
            .put("salt", Crypto.b64(salt))
            .put("nonce", Crypto.b64(nonce))
        val top = MAGIC + head.toString().toByteArray(Charsets.UTF_8) + "\n".toByteArray()
        return top + Crypto.seal(key, nonce, Crypto.zip(entries.toString().toByteArray(Charsets.UTF_8)), top)
    }
}

/** Messages between this phone and the journal on your PC, sealed with the secret from the pairing QR code. */
object Link {
    const val PORT = 47390

    private fun key(secret: ByteArray) = Crypto.hmac(secret, "my-journal phone link 1".toByteArray())

    fun seal(secret: ByteArray, phone: String, way: String, obj: JSONObject): JSONObject {
        val nonce = Crypto.random(12)
        val box = Crypto.seal(key(secret), nonce, obj.toString().toByteArray(Charsets.UTF_8), "MJ1|$way|$phone".toByteArray())
        return JSONObject().put("phone", phone).put("nonce", Crypto.b64(nonce)).put("box", Crypto.b64(box))
    }

    fun open(secret: ByteArray, phone: String, way: String, msg: JSONObject): JSONObject {
        val plain = Crypto.open(key(secret), Crypto.unb64(msg.getString("nonce")), Crypto.unb64(msg.getString("box")),
            "MJ1|$way|$phone".toByteArray())
        return JSONObject(String(plain, Charsets.UTF_8))
    }

    /** "MJP1|pc|phone|secret|port|addresses": what the journal's pairing QR code says. */
    data class Pairing(val pc: String, val phone: String, val secret: ByteArray, val port: Int, val hosts: List<String>)

    fun parsePairing(text: String): Pairing? {
        val p = text.trim().split("|")
        if (p.size < 6 || p[0] != "MJP1") return null
        return try {
            Pairing(p[1], p[2], java.util.Base64.getUrlDecoder().decode(p[3]), p[4].toInt(),
                p[5].split(",").filter { it.isNotBlank() })
        } catch (e: Exception) { null }
    }
}

/** Which of a login's fields changed, and when ("stamps"), as the journal notes them: so when your phone and PC
 *  both changed a login before they caught up, each field is kept as it was changed last. */
object Logins {
    val FIELDS = listOf("site", "user", "password", "url", "group", "notes")

    /** Note the fields of e that differ from old (a copy from before), stamped now. Returns whether any did. */
    fun stamp(e: org.json.JSONObject, old: org.json.JSONObject, now: String): Boolean {
        val changed = FIELDS.filter { e.optString(it) != old.optString(it) }
        if (changed.isEmpty()) return false
        val st = e.optJSONObject("stamps") ?: org.json.JSONObject()
        for (f in changed) st.put(f, now)
        e.put("stamps", st).put("edited", now)
        return true
    }
}
