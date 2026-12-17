package app.myjournal.phone

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The phone notes which fields of a login it changed, as the journal does, so they merge field by field. */
class LoginsTest {
    @Test fun stampsOnlyChangedFields() {
        val e = JSONObject("""{"id":"a","site":"shop","user":"sam","password":"old","notes":"","stamps":{"site":"2026-01-01T00:00:00Z"}}""")
        val old = JSONObject(e.toString())
        e.put("password", "new")
        assertTrue(Logins.stamp(e, old, "2026-12-17T10:00:00Z"))
        val st = e.getJSONObject("stamps")
        assertEquals("2026-12-17T10:00:00Z", st.getString("password"))
        assertEquals("2026-01-01T00:00:00Z", st.getString("site"))
        assertFalse(st.has("user")); assertFalse(st.has("notes"))
        assertEquals("2026-12-17T10:00:00Z", e.getString("edited"))
    }

    @Test fun removedGroupCounts() {
        val e = JSONObject("""{"id":"a","site":"shop","group":"Work"}""")
        val old = JSONObject(e.toString())
        e.remove("group")
        assertTrue(Logins.stamp(e, old, "2026-12-17T10:00:00Z"))
        assertEquals("2026-12-17T10:00:00Z", e.getJSONObject("stamps").getString("group"))
    }

    @Test fun nothingChangedNothingStamped() {
        val e = JSONObject("""{"id":"a","site":"shop","edited":"2026-01-01T00:00:00Z"}""")
        assertFalse(Logins.stamp(e, JSONObject(e.toString()), "2026-12-17T10:00:00Z"))
        assertFalse(e.has("stamps")); assertEquals("2026-01-01T00:00:00Z", e.getString("edited"))
    }

    @Test fun stampLooksLikeTheJournals() {
        assertTrue(Crypto.stamp().matches(Regex("""\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ""")))
    }
}
