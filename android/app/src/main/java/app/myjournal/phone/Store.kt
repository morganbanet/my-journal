package app.myjournal.phone

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** What this phone keeps, in the app's own private folder:
 *  link.json   the pairing with your PC (its secret wrapped by a key in Android's keystore)
 *  vault.bin   your logins, sealed with your journal's password exactly as the journal seals them
 *  gone.json   logins deleted here, not yet heard of by your PC
 *  key.bin     the key your journal's password makes, wrapped by a keystore key that needs your
 *              fingerprint or screen lock (so the phone opens them without the password each time)
 *  state.json  when it last synced, and what's waiting
 *  tries.json  wrong passwords or PINs in a row, and when the next can be tried */
class Store(private val ctx: Context) {
    private val dir: File get() = ctx.filesDir

    private fun read(name: String): ByteArray? = File(dir, name).takeIf { it.exists() }?.readBytes()
    private fun write(name: String, data: ByteArray) {
        val tmp = File(dir, "$name.tmp")
        tmp.writeBytes(data)
        if (!tmp.renameTo(File(dir, name))) { File(dir, name).delete(); tmp.renameTo(File(dir, name)) }
    }
    private fun json(name: String) = read(name)?.let { try { JSONObject(String(it)) } catch (e: Exception) { null } }

    // ---------------------------------------------------------------- the pairing
    class Paired(val pc: String, val phone: String, val secret: ByteArray, val port: Int, val hosts: List<String>,
                 val pcName: String, val theme: String)

    @Synchronized fun paired(): Paired? {
        val j = json("link.json") ?: return null
        return try {
            Paired(j.getString("pc"), j.getString("phone"), Keys.unwrap(Keys.LINK, Crypto.unb64(j.getString("secret"))),
                j.getInt("port"), (0 until j.getJSONArray("hosts").length()).map { j.getJSONArray("hosts").getString(it) },
                j.optString("pc_name", "your PC"), j.optString("theme", "classic"))
        } catch (e: Exception) { null }
    }

    @Synchronized fun pair(p: Link.Pairing) {
        val j = JSONObject().put("pc", p.pc).put("phone", p.phone)
            .put("secret", Crypto.b64(Keys.wrap(Keys.LINK, p.secret, auth = false)))
            .put("port", p.port).put("hosts", JSONArray(p.hosts)).put("pc_name", "your PC")
        write("link.json", j.toString().toByteArray())
    }

    @Synchronized fun remember(host: String? = null, port: Int? = null, pcName: String? = null, theme: String? = null) {
        val j = json("link.json") ?: return
        if (host != null) {
            val hosts = mutableListOf(host)
            val old = j.getJSONArray("hosts")
            for (i in 0 until old.length()) if (old.getString(i) != host && hosts.size < 4) hosts.add(old.getString(i))
            j.put("hosts", JSONArray(hosts))
        }
        if (port != null) j.put("port", port)
        if (pcName != null) j.put("pc_name", pcName)
        if (theme != null) j.put("theme", theme)
        write("link.json", j.toString().toByteArray())
    }

    /** Unpaired: forget the PC, the logins and their key (this phone keeps nothing). */
    @Synchronized fun forgetAll() {
        for (n in listOf("link.json", "vault.bin", "gone.json", "key.bin", "state.json", "pending.bin", "tries.json")) File(dir, n).delete()
        Keys.drop(Keys.LINK); Keys.drop(Keys.VAULT)
    }

    // ---------------------------------------------------------------- the logins (sealed)
    @Synchronized fun vault(): ByteArray? = read("vault.bin")
    @Synchronized fun setVault(raw: ByteArray) = write("vault.bin", raw)

    @Synchronized fun gone(): JSONObject = json("gone.json") ?: JSONObject()
    @Synchronized fun setGone(g: JSONObject) = write("gone.json", g.toString().toByteArray())

    /** Your PC's logins, sealed with a password this phone doesn't know yet (it was changed there). */
    @Synchronized fun pending(): ByteArray? = read("pending.bin")
    @Synchronized fun setPending(raw: ByteArray?) {
        if (raw == null) File(dir, "pending.bin").delete() else write("pending.bin", raw)
    }

    // ---------------------------------------------------------------- state
    @Synchronized fun state(): JSONObject = json("state.json") ?: JSONObject()
    @Synchronized fun setState(change: (JSONObject) -> Unit) {
        val s = state(); change(s); write("state.json", s.toString().toByteArray())
    }

    /** Wrong passwords or PINs typed here, one after another (see Tries). */
    @Synchronized fun tries(): JSONObject? = json("tries.json")
    @Synchronized fun setTries(t: JSONObject?) { if (t == null) File(dir, "tries.json").delete() else write("tries.json", t.toString().toByteArray()) }

    /** Changes made here since your PC last heard from this phone. */
    var dirty: Boolean
        get() = state().optBoolean("dirty")
        set(v) = setState { it.put("dirty", v) }

    /** How many changes have been made here, ever: a sync only takes your PC's copy if none came in meanwhile. */
    val edits: Long get() = state().optLong("edits")
    fun edited() = setState { it.put("dirty", true).put("edits", it.optLong("edits") + 1) }

    // ---------------------------------------------------------------- the key, behind your fingerprint
    fun hasKey() = File(dir, "key.bin").exists()
    fun keepKey(key: ByteArray) = write("key.bin", Keys.wrap(Keys.VAULT, key, auth = true))
    /** Only within a few seconds of your fingerprint or screen lock: else it throws. */
    fun key(): ByteArray = Keys.unwrap(Keys.VAULT, read("key.bin")!!)
    fun dropKey() { File(dir, "key.bin").delete(); Keys.drop(Keys.VAULT) }
}

/** Keys in Android's keystore, which never leave it. */
object Keys {
    const val LINK = "my-journal-link"
    const val VAULT = "my-journal-vault"
    private val ks: KeyStore get() = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    private fun key(alias: String, auth: Boolean): SecretKey {
        (ks.getKey(alias, null) as? SecretKey)?.let { return it }
        val spec = KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
        if (auth) {
            spec.setUserAuthenticationRequired(true)
                .setUserAuthenticationParameters(30, KeyProperties.AUTH_BIOMETRIC_STRONG or KeyProperties.AUTH_DEVICE_CREDENTIAL)
                .setInvalidatedByBiometricEnrollment(false)
        }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").run {
            init(spec.build()); generateKey()
        }
    }

    /** Made ahead (the one behind your fingerprint is used within seconds of it). */
    fun ensure(alias: String) { key(alias, auth = alias == VAULT) }

    fun wrap(alias: String, data: ByteArray, auth: Boolean): ByteArray {
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.ENCRYPT_MODE, key(alias, auth))
        return c.iv + c.doFinal(data)
    }

    fun unwrap(alias: String, data: ByteArray): ByteArray {
        val k = ks.getKey(alias, null) as? SecretKey ?: throw IllegalStateException("no key")
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.DECRYPT_MODE, k, GCMParameterSpec(128, data, 0, 12))
        return c.doFinal(data, 12, data.size - 12)
    }

    fun drop(alias: String) { try { ks.deleteEntry(alias) } catch (e: Exception) { } }
}

/** Your logins while they're open: in memory only, and only for a few minutes after you last used them. */
object Session {
    const val OPEN_MS = 5 * 60 * 1000L
    private var key: ByteArray? = null
    private var until = 0L
    var entries: MutableList<JSONObject> = mutableListOf()
        private set

    @Synchronized fun isOpen() = key != null && System.currentTimeMillis() < until
    @Synchronized fun touch() { if (key != null) until = System.currentTimeMillis() + OPEN_MS }
    @Synchronized fun key(): ByteArray? = if (isOpen()) key else null

    @Synchronized fun open(key: ByteArray, raw: ByteArray) {
        val arr = VaultFile.open(raw, key)
        this.key = key
        entries = (0 until arr.length()).map { arr.getJSONObject(it) }.toMutableList()
        touch()
    }

    /** After a sync: the logins as they are now (still open with the same key, if it still fits). */
    @Synchronized fun reload(raw: ByteArray) {
        val k = key ?: return
        try { open(k, raw) } catch (e: Exception) { lock() }
    }

    @Synchronized fun lock() {
        key?.fill(0); key = null; until = 0; entries = mutableListOf()
    }

    /** Save a change made here: seal the logins again (same password, same salt) and mark them for your PC. */
    @Synchronized fun save(store: Store) {
        val k = key ?: return
        val raw = store.vault() ?: return
        store.setVault(VaultFile.seal(JSONArray(entries), k, VaultFile.salt(raw)))
        store.edited()
        touch()
    }
}
