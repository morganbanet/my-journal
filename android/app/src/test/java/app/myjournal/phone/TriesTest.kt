package app.myjournal.phone

import org.junit.Assert.assertEquals
import org.junit.Test

/** Wrong passwords or PINs have to be waited for, as in the journal (WrongPins in journal.pyw). */
class TriesTest {
    @Test fun waitsLongerAndLonger() {
        var t: org.json.JSONObject? = null
        var now = 1_000_000L
        assertEquals(0L, Tries.left(t, now))
        repeat(4) { t = Tries.another(t, now) }
        assertEquals(0L, Tries.left(t, now))
        val waits = (1..8).map { t = Tries.another(t, now); Tries.left(t, now).also { now += it * 1000 } }
        assertEquals(listOf(30L, 60L, 120L, 300L, 600L, 900L, 900L, 900L), waits)
        assertEquals(0L, Tries.left(t, now))
    }

    @Test fun neverForEver() = assertEquals(900L, Tries.left(org.json.JSONObject().put("wrong", 9).put("until", 9_000_000_000L), 0L))

    @Test fun says() = assertEquals("Too many wrong ones. Try again in 1:05.", Tries.says(65))
}
