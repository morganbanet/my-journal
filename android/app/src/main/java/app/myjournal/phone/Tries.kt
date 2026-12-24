package app.myjournal.phone

import org.json.JSONObject

/** Wrong passwords or PINs, one after another: after 5, each one more has to be waited for, half a minute at first and up
 *  to a quarter of an hour, as in the journal on your PC. Kept in a file, so opening the app again doesn't get round it. */
object Tries {
    private const val FREE = 5
    private val WAITS = longArrayOf(30, 60, 120, 300, 600, 900)          // seconds

    /** How many seconds there are to wait (0: none). */
    fun left(t: JSONObject?, now: Long): Long {
        val ms = (t?.optLong("until") ?: 0L) - now
        return if (ms <= 0) 0 else minOf((ms + 999) / 1000, WAITS.last())    // (if the clock's been put back: not for ever)
    }

    /** One more's about to be tried. */
    fun another(t: JSONObject?, now: Long): JSONObject {
        val n = (t?.optInt("wrong") ?: 0) + 1
        return JSONObject().put("wrong", n).put("until", if (n >= FREE) now + 1000 * WAITS[minOf(n - FREE, WAITS.size - 1)] else 0L)
    }

    fun says(left: Long) = "Too many wrong ones. Try again in ${left / 60}:${(left % 60).toString().padStart(2, '0')}."
}
