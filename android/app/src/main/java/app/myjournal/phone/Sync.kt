package app.myjournal.phone

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import android.os.Build
import android.provider.Settings
import org.json.JSONObject
import java.io.DataInputStream
import java.io.DataOutputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Socket
import java.util.concurrent.Executors

/** Keeping this phone's logins and your journal's in step, over your Wi-Fi.
 *  The phone sends what it has (still sealed with your journal's password) and anything it deleted; the journal
 *  puts the two together, keeps the result, and sends it back for the phone to keep. */
object Sync {
    enum class Result { OK, NOT_FOUND, FORGOTTEN, NO_PASSWORDS, OPEN_ON_PC, NEW_PASSWORD, FAILED }

    private val worker = Executors.newSingleThreadExecutor()
    private val listeners = mutableSetOf<(Result) -> Unit>()
    @Volatile var running = false
        private set

    fun listen(f: (Result) -> Unit) = synchronized(listeners) { listeners.add(f) }
    fun unlisten(f: (Result) -> Unit) = synchronized(listeners) { listeners.remove(f) }

    /** Sync in the background; listeners hear how it went (on the main thread). */
    fun soon(ctx: Context) {
        val app = ctx.applicationContext
        worker.execute {
            val r = now(app)
            val main = android.os.Handler(android.os.Looper.getMainLooper())
            main.post { synchronized(listeners) { listeners.toList() }.forEach { it(r) } }
        }
    }

    fun deviceName(ctx: Context): String =
        Settings.Global.getString(ctx.contentResolver, Settings.Global.DEVICE_NAME)?.takeIf { it.isNotBlank() }
            ?: "${Build.MANUFACTURER} ${Build.MODEL}".trim()

    /** Ask the journal something, wherever it is on the network now. */
    fun ask(ctx: Context, p: Store.Paired, req: JSONObject): JSONObject? {
        val store = Store(ctx)
        val n = Crypto.hex(Crypto.random(12))
        req.put("t", System.currentTimeMillis()).put("n", n)
        val msg = Link.seal(p.secret, p.phone, "ask", req).toString().toByteArray(Charsets.UTF_8)
        fun attempt(host: String, port: Int): JSONObject? = try {
            Socket().use { s ->
                s.connect(InetSocketAddress(host, port), 1500)
                s.soTimeout = 20000
                val out = DataOutputStream(s.getOutputStream())
                out.writeInt(msg.size); out.write(msg); out.flush()
                val inp = DataInputStream(s.getInputStream())
                val len = inp.readInt()
                if (len < 0 || len > 32 * 1024 * 1024) return null
                val buf = ByteArray(len); inp.readFully(buf)
                val reply = JSONObject(String(buf, Charsets.UTF_8))
                if (reply.optBoolean("unknown")) JSONObject().put("unknown", true)
                else Link.open(p.secret, p.phone, "answer", reply).takeIf { it.optString("n") == n }
                    ?.also { store.remember(host = host) }
            }
        } catch (e: Exception) { null }
        for (h in p.hosts) attempt(h, p.port)?.let { return it }
        val found = find(p) ?: return null
        store.remember(host = found.first, port = found.second)
        return attempt(found.first, found.second)
    }

    /** "Where are you?" to everything on the Wi-Fi: the journal answers with its port (its address may have changed). */
    private fun find(p: Store.Paired): Pair<String, Int>? = try {
        DatagramSocket().use { s ->
            s.broadcast = true
            s.soTimeout = 700
            val ask = "MJ? ${p.pc}".toByteArray()
            val buf = ByteArray(256)
            repeat(3) {
                s.send(DatagramPacket(ask, ask.size, InetAddress.getByName("255.255.255.255"), Link.PORT))
                try {
                    while (true) {
                        val pk = DatagramPacket(buf, buf.size)
                        s.receive(pk)
                        val words = String(pk.data, 0, pk.length).split(" ")
                        if (words.size == 3 && words[0] == "MJ!" && words[1] == p.pc)
                            return@use Pair(pk.address.hostAddress!!, words[2].toInt())
                    }
                } catch (e: java.net.SocketTimeoutException) { }
            }
            null
        }
    } catch (e: Exception) { null }

    /** One sync, here and now (not on the main thread). */
    @Synchronized fun now(ctx: Context): Result {
        val store = Store(ctx)
        val p = store.paired() ?: return Result.FAILED
        running = true
        try {
            val editsBefore = store.edits
            val vault = store.vault()
            val req = JSONObject().put("op", "sync").put("name", deviceName(ctx)).put("gone", store.gone())
            if (vault != null) req.put("vault", Crypto.b64(vault))
            val reply = ask(ctx, p, req) ?: return done(store, Result.NOT_FOUND)
            if (reply.optBoolean("unknown")) return done(store, Result.FORGOTTEN)
            store.remember(pcName = reply.optString("pc_name").takeIf { it.isNotBlank() },
                theme = reply.optString("theme").takeIf { it.isNotBlank() })
            if (!reply.optBoolean("ok")) {
                return done(store, when (reply.optString("why")) {
                    "none" -> Result.NO_PASSWORDS
                    "open" -> Result.OPEN_ON_PC
                    "password" -> { store.setPending(Crypto.unb64(reply.getString("vault"))); Result.NEW_PASSWORD }
                    else -> Result.FAILED
                })
            }
            val got = Crypto.unb64(reply.getString("vault"))
            if (VaultFile.head(got) == null) return done(store, Result.FAILED)
            // (a change made here while this sync was under way waits for the next one)
            if (store.edits == editsBefore) {
                store.setVault(got)
                store.setGone(JSONObject())
                store.dirty = false
                store.setPending(null)
                Session.reload(got)
            }
            store.setState { it.put("synced", System.currentTimeMillis()) }
            return done(store, Result.OK)
        } catch (e: Exception) {
            return done(store, Result.FAILED)
        } finally {
            running = false
        }
    }

    private fun done(store: Store, r: Result): Result {
        store.setState { it.put("last", r.name).put("tried", System.currentTimeMillis()) }
        return r
    }

    /** Every few hours on Wi-Fi, even with the app closed (nothing to unlock: it all stays sealed). */
    fun schedule(ctx: Context) {
        val js = ctx.getSystemService(JobScheduler::class.java) ?: return
        if (js.getPendingJob(JOB) != null) return
        js.schedule(JobInfo.Builder(JOB, ComponentName(ctx, SyncJob::class.java))
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_UNMETERED)
            .setPeriodic(3 * 60 * 60 * 1000L, 60 * 60 * 1000L)
            .setPersisted(true)
            .build())
    }

    const val JOB = 47390
}

class SyncJob : JobService() {
    override fun onStartJob(params: JobParameters): Boolean {
        Thread {
            if (Store(this).paired() != null) Sync.now(this)
            jobFinished(params, false)
        }.start()
        return true
    }

    override fun onStopJob(params: JobParameters) = true
}
