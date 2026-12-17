package app.myjournal.phone

import android.content.Context
import org.json.JSONObject
import java.security.SecureRandom
import kotlin.math.ln

/** The password maker, as in the journal: a password (1 to 128 characters, of the kinds you choose) or a passphrase
 *  (1 to 40 words from the EFF's long list, in a case, with something between them). Its choices are kept here. */
object Maker {
    val SETS = listOf(
        Triple("upper", "A–Z", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
        Triple("lower", "a–z", "abcdefghijklmnopqrstuvwxyz"),
        Triple("digits", "0–9", "0123456789"),
        Triple("symbols", "symbols  # % & ?", "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"),
        Triple("extended", "extended ASCII  é ß ¿", (161..255).filter { it != 173 }.map { it.toChar() }.joinToString("")))
    val SEPS = listOf("-" to "-", " " to "space", "." to ".", "_" to "_", "" to "none")
    val CASES = listOf("lower" to "lower", "title" to "Title", "upper" to "UPPER", "mixed" to "mIxEd")
    const val PW_MAX = 128
    const val PP_MIN = 1
    const val PP_MAX = 40

    private val rnd = SecureRandom()
    private var words: List<String> = emptyList()

    fun words(ctx: Context): List<String> {
        if (words.isEmpty()) words = ctx.assets.open("words/eff_large_wordlist.txt").bufferedReader().readLines()
            .map { it.trim() }.filter { it.isNotEmpty() }
        return words
    }

    /** The choices, made safe (as the journal does): a length of 1 to 128, and at least one kind of character. */
    class Opts(var kind: String = "password", var length: Int = 20, val on: MutableMap<String, Boolean> =
        mutableMapOf("upper" to true, "lower" to true, "digits" to true, "symbols" to true, "extended" to false),
               var words: Int = 2, var sep: String = " ", var case: String = "title") {
        val phrase get() = kind == "passphrase"
        fun json() = JSONObject().put("kind", kind).put("length", length).put("words", words).put("sep", sep).put("case", case)
            .also { j -> on.forEach { (k, v) -> j.put(k, v) } }
    }

    fun opts(store: Store): Opts {
        val o = Opts()
        val j = store.state().optJSONObject("maker") ?: return o
        if (j.optString("kind") in listOf("password", "passphrase")) o.kind = j.optString("kind")
        o.length = j.optInt("length", o.length).coerceIn(1, PW_MAX)
        o.words = j.optInt("words", o.words).coerceIn(PP_MIN, PP_MAX)
        for ((k, _, _) in SETS) if (j.has(k)) o.on[k] = j.optBoolean(k)
        if (j.has("sep") && SEPS.any { it.first == j.optString("sep") }) o.sep = j.optString("sep")
        if (CASES.any { it.first == j.optString("case") }) o.case = j.optString("case")
        if (o.on.values.none { it }) o.on["lower"] = true
        return o
    }

    fun keep(store: Store, o: Opts) = store.setState { it.put("maker", o.json()) }

    fun make(ctx: Context, o: Opts): String {
        if (o.phrase) {
            val list = words(ctx)
            val pick = List(o.words.coerceIn(PP_MIN, PP_MAX)) { list[rnd.nextInt(list.size)] }.map { w ->
                when (o.case) {
                    "title" -> w.replaceFirstChar { it.uppercase() }
                    "upper" -> w.uppercase()
                    "mixed" -> w.map { if (rnd.nextBoolean()) it.uppercaseChar() else it }.joinToString("")
                    else -> w
                }
            }
            return pick.joinToString(o.sep)
        }
        val sets = SETS.filter { o.on[it.first] == true }.map { it.third }.ifEmpty { listOf(SETS[1].third) }
        val n = o.length.coerceIn(1, PW_MAX)
        val pw = if (n >= sets.size) sets.map { it[rnd.nextInt(it.length)] }.toMutableList() else mutableListOf()
        val pool = sets.joinToString("")
        while (pw.size < n) pw.add(pool[rnd.nextInt(pool.length)])
        pw.shuffle(rnd)
        return pw.joinToString("")
    }

    /** About how strong one made with these choices is, in bits. */
    fun bits(ctx: Context, o: Opts): Double {
        if (o.phrase) {
            val list = words(ctx)
            var b = o.words * ln(list.size.toDouble()) / ln(2.0)
            if (o.case == "mixed") b += o.words * list.sumOf { w -> w.count { it != '-' } }.toDouble() / list.size
            return b
        }
        val pool = SETS.filter { o.on[it.first] == true }.sumOf { it.third.length }
        return o.length * ln(pool.toDouble()) / ln(2.0)
    }

    fun strength(bits: Double) = if (bits < 50) "weak" else if (bits < 70) "fair" else if (bits < 100) "strong" else "very strong"

    /** A login's password ("+ add a login", "make a strong one"): always a password, not a passphrase, with the
     *  maker's kinds of character, and never shorter than 12 (20 if the maker's set shorter). */
    fun forLogin(ctx: Context, store: Store): String {
        val o = opts(store)
        o.kind = "password"
        if (o.length < 12) o.length = 20
        return make(ctx, o)
    }
}
