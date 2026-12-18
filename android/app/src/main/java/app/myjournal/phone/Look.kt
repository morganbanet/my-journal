package app.myjournal.phone

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.text.InputType
import android.text.TextUtils
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import kotlin.math.ceil
import kotlin.math.max
import kotlin.random.Random

/** One of the journal's themes: its colours, as on your PC (or its dark pages). */
data class Palette(val key: String, val name: String, val blurb: String,
              val leather: Int, val leatherDark: Int, val leatherLight: Int, val stitch: Int,
              val paper: Int, val paperLight: Int, val paperShade: Int, val aged: Int,
              val rule: Int, val margin: Int, val ink: Int, val pencil: Int, val faint: Int, val red: Int,
              val select: Int, val tabs: List<Int>, val torn: Boolean = false, val cafe: Boolean = false,
              val dark: Boolean = false, val modern: Boolean = false, val line: Int = 0, val onAccent: Int = 0,
              val danger: Int = 0)

object Look {
    private fun c(s: String) = Color.parseColor(s)
    val THEMES = listOf(
        Palette("classic", "Classic", "chestnut leather, crisp cream pages",
            c("#5b2f22"), c("#4a251b"), c("#6e3b2b"), c("#c79a63"),
            c("#fbf6e9"), c("#fffcf4"), c("#d6c9ad"), c("#d2c4a5"),
            c("#cbd8e6"), c("#eab0ab"), c("#25306a"), c("#8c8270"), c("#c4b9a3"), c("#a8323a"), c("#f6e2a6"),
            listOf(c("#6f8fb0"), c("#7d9f72"), c("#d3a03f"), c("#b0736c"), c("#9a7f9e"))),
        Palette("rustic", "Rustic", "worn leather, torn parchment",
            c("#4a2b1c"), c("#2f1b11"), c("#6b4431"), c("#b8935f"),
            c("#f3e8cb"), c("#f8f0dc"), c("#c9b287"), c("#b08a50"),
            c("#d5c19a"), c("#c98f7a"), c("#2e1f12"), c("#85704f"), c("#b9a37d"), c("#8c2d1f"), c("#e6d29a"),
            listOf(c("#7a3426"), c("#56603a"), c("#9c6f2a"), c("#5e3f52"), c("#4a5a5e")), torn = true),
        Palette("cafe", "Café", "kraft cover, washi tape, tea-tag bookmark",
            c("#a8794c"), c("#8c6238"), c("#c49a69"), c("#ead6b4"),
            c("#fbf4e6"), c("#fffaf1"), c("#dcc7a8"), c("#cdb08a"),
            c("#e0cdb2"), c("#cf8f78"), c("#3b2a22"), c("#8d7462"), c("#c7b29b"), c("#b4553f"), c("#f1dfc4"),
            listOf(c("#d08c6e"), c("#8ea77f"), c("#dcab55"), c("#ad8fb3"), c("#8fa3bf")), cafe = true),
        // A desktop app's look: warm dark greys (window, panels, raised, lines), one amber accent
        Palette("modern", "Modern", "warm dark panels, an amber accent",
            c("#121110"), c("#121110"), c("#24221f"), c("#2f2c28"),
            c("#1a1917"), c("#24221f"), c("#161513"), c("#000000"),
            c("#2f2c28"), c("#00000000"), c("#ece7dd"), c("#9a948a"), c("#6c675f"), c("#f0b95c"), c("#3d3526"),
            List(5) { c("#f0b95c") }, dark = true, modern = true, line = c("#2f2c28"), onAccent = c("#1b1408"),
            danger = c("#ff7a6b")))

    fun theme(key: String?) = THEMES.firstOrNull { it.key == key } ?: THEMES[0]

    /** Each theme's dark pages: matte black, cover and paper, written on in soft white; the theme keeps its own
     *  touches (Rustic's torn edges, the Café's tape, and each one's coloured ink and stitching). */
    fun dark(t: Palette): Palette {
        if (t.modern) return t                            // (Modern is dark already)
        val red = when (t.key) { "rustic" -> c("#d07a5e"); "cafe" -> c("#dc8b70"); else -> c("#e0707a") }
        return t.copy(leather = c("#121212"), leatherDark = c("#080808"), leatherLight = c("#1b1b1b"),
            stitch = shade(t.stitch, .7f),
            paper = c("#181818"), paperLight = c("#202020"), paperShade = c("#0b0b0b"), aged = c("#000000"),
            rule = c("#2b2b2b"), margin = withAlpha(red, 90), ink = c("#e8e6e3"), pencil = c("#8e8b87"), faint = c("#55524f"),
            red = red, select = c("#34312c"), tabs = t.tabs.map { shade(it, .75f) }, dark = true)
    }

    /** Whether the pages are dark: "on", "off", or (unset) as your phone is. */
    fun isDark(ctx: Context, choice: String) = when (choice) {
        "on" -> true
        "off" -> false
        else -> (ctx.resources.configuration.uiMode and android.content.res.Configuration.UI_MODE_NIGHT_MASK) ==
            android.content.res.Configuration.UI_MODE_NIGHT_YES
    }

    var p: Palette = THEMES[0]
        private set
    var ruled = true              // the page's ruled lines
    var marginLine = true         // ...and the red line down its margin
    lateinit var hand: Typeface
    lateinit var script: Typeface
    lateinit var serif: Typeface
    lateinit var semi: Typeface                   // (Modern's headings and buttons)
    private lateinit var book: Triple<Typeface, Typeface, Typeface>
    private var ready = false

    /** The theme: the one chosen on this phone, or else your PC's. */
    fun init(ctx: Context) {
        if (!ready) {
            book = Triple(ctx.resources.getFont(R.font.patrick_hand), ctx.resources.getFont(R.font.dancing_script),
                ctx.resources.getFont(R.font.gelasio_italic))
            ready = true
        }
        val s = Store(ctx)
        val st = s.state()
        val t = theme(st.optString("theme").ifEmpty { null } ?: s.paired()?.theme)
        p = if (isDark(ctx, st.optString("dark"))) dark(t) else t
        if (p.modern) {                               // a clean app font, not handwriting
            hand = Typeface.create("sans-serif", Typeface.NORMAL)
            semi = Typeface.create(Typeface.create("sans-serif", Typeface.NORMAL), 600, false)
            script = semi; serif = hand
        } else {
            hand = book.first; script = book.second; serif = book.third; semi = hand
        }
        ruled = st.optBoolean("ruled", true) && !p.modern
        marginLine = st.optBoolean("margin", true) && !p.modern
    }

    fun dp(ctx: Context, v: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, ctx.resources.displayMetrics)
    fun dpi(ctx: Context, v: Int) = dp(ctx, v.toFloat()).toInt()

    /** The distance between the page's ruled lines, and how far above its line the writing sits. */
    fun line(ctx: Context) = dpi(ctx, 38)
    fun lift(ctx: Context) = dpi(ctx, 9)

    val BIG get() = if (p.modern) 16f else 20f           // the journal's hand (Modern: body text)
    val SMALL get() = if (p.modern) 14f else 15.5f       // ...and its smaller hand, for labels and pencilled notes

    // ---------------------------------------------------------------- pieces
    fun text(ctx: Context, s: CharSequence, sp: Float = BIG, color: Int = p.ink, font: Typeface = hand) =
        TextView(ctx).apply {
            text = s; textSize = sp; setTextColor(color); typeface = font
            includeFontPadding = false
        }

    /** Writing that runs over several ruled lines, each line on a rule. */
    fun lines(ctx: Context, s: CharSequence, sp: Float = SMALL, color: Int = p.pencil) = text(ctx, s, sp, color).apply {
        lineHeight = if (p.modern) dpi(ctx, (sp * 1.5f).toInt()) else line(ctx)     // (Modern: no lines to sit on)
    }

    /** One line of writing, cut short with … if it's too long. */
    fun one(ctx: Context, s: CharSequence, sp: Float = BIG, color: Int = p.ink) = text(ctx, s, sp, color).apply {
        maxLines = 1; ellipsize = TextUtils.TruncateAt.END
    }

    fun title(ctx: Context, s: String) = text(ctx, s, if (p.modern) 22f else 40f, p.ink, script).apply {
        maxLines = 1; ellipsize = TextUtils.TruncateAt.END; includeFontPadding = true
    }
    fun subtitle(ctx: Context, s: String) = text(ctx, s, if (p.modern) 13.5f else 14.5f, p.pencil, serif)

    /** A group's name: written, or in Modern, small capitals. */
    fun head(ctx: Context, s: String) = if (!p.modern) text(ctx, s) else
        text(ctx, s.uppercase(), 12f, p.faint, semi).apply { letterSpacing = .08f }
    fun small(ctx: Context, s: CharSequence, color: Int = p.pencil) = text(ctx, s, SMALL, color)

    private fun ripple(color: Int) =
        RippleDrawable(ColorStateList.valueOf(color), null, GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = 8f })

    /** Red ink you can tap, like the journal's links (in Modern, an outlined button, as on your PC). */
    fun link(ctx: Context, s: String, sp: Float = BIG, onTap: () -> Unit) = if (p.modern) ghost(ctx, s, onTap)
    else text(ctx, s, sp, p.red).apply {
        isClickable = true; isFocusable = true
        setOnClickListener { onTap() }
        background = ripple(withAlpha(p.red, 40))
    }

    /** Words as a button says them in Modern: a capital at the start ("Make a strong one"), even when they change. */
    private object Sentence : android.text.method.TransformationMethod {
        override fun getTransformation(source: CharSequence?, view: View?): CharSequence =
            if (source.isNullOrEmpty()) source ?: "" else source[0].uppercase() + source.subSequence(1, source.length)
        override fun onFocusChanged(view: View?, sourceText: CharSequence?, focused: Boolean, direction: Int,
                                    previouslyFocusedRect: android.graphics.Rect?) {}
    }

    /** Modern: an outlined button (Copy, Delete this login…), lit a little while held. */
    fun ghost(ctx: Context, s: String, onTap: () -> Unit) = TextView(ctx).apply {
        text = s; textSize = 14f; typeface = hand; includeFontPadding = false; gravity = Gravity.CENTER
        transformationMethod = Sentence
        setTextColor(p.ink)
        val bg = GradientDrawable().apply { cornerRadius = dp(ctx, 6f); setColor(Color.TRANSPARENT); setStroke(dpi(ctx, 1), p.line) }
        background = RippleDrawable(ColorStateList.valueOf(p.leatherLight), bg, null)
        val h = dpi(ctx, 8); val w = dpi(ctx, 13)
        setPadding(w, h, w, h)
        isClickable = true; isFocusable = true
        setOnClickListener { onTap() }
    }

    fun withAlpha(c: Int, a: Int) = Color.argb(a, Color.red(c), Color.green(c), Color.blue(c))
    fun shade(c: Int, f: Float) = Color.rgb(minOf(255, (Color.red(c) * f).toInt()), minOf(255, (Color.green(c) * f).toInt()),
        minOf(255, (Color.blue(c) * f).toInt()))

    /** A flat button: red for the main thing, outlined ink for the rest (a shade darker while held). */
    fun button(ctx: Context, s: String, main: Boolean = true, onTap: () -> Unit) = if (p.modern) modernButton(ctx, s, main, onTap)
    else TextView(ctx).apply {
        text = s; textSize = 19f; typeface = hand; gravity = Gravity.CENTER; includeFontPadding = false
        setTextColor(if (main) (if (p.dark) c("#fff6ea") else p.paperLight) else p.ink)
        val r = dp(ctx, if (p.cafe) 9f else 5f)
        val bg = GradientDrawable().apply {
            cornerRadius = r
            if (main) { setColor(p.red); setStroke(dpi(ctx, 1), shade(p.red, .7f)) }
            else { setColor(Color.TRANSPARENT); setStroke(dpi(ctx, 1), withAlpha(p.ink, 110)) }
        }
        background = RippleDrawable(ColorStateList.valueOf(if (main) withAlpha(Color.BLACK, 50) else withAlpha(p.ink, 40)), bg, null)
        val h = dpi(ctx, 7); val w = dpi(ctx, 20)
        setPadding(w, h, w, h)
        minWidth = dpi(ctx, 92)
        isClickable = true; isFocusable = true
        setOnClickListener { onTap() }
    }

    /** buttons: the main one filled with the accent (red when it deletes or removes something),
     *  the rest outlined. */
    private val DANGER = setOf("delete", "remove", "clear", "forget", "replace", "unpair")
    private fun modernButton(ctx: Context, s: String, main: Boolean, onTap: () -> Unit) = TextView(ctx).apply {
        text = s; textSize = 15f; gravity = Gravity.CENTER; includeFontPadding = false
        transformationMethod = Sentence
        val danger = main && s.substringBefore(' ').lowercase() in DANGER
        typeface = if (main) semi else hand
        setTextColor(if (!main) p.ink else if (danger) c("#2b0c07") else p.onAccent)
        val bg = GradientDrawable().apply {
            cornerRadius = dp(ctx, 6f)
            if (main) setColor(if (danger) p.danger else p.red)
            else { setColor(Color.TRANSPARENT); setStroke(dpi(ctx, 1), p.line) }
        }
        background = RippleDrawable(ColorStateList.valueOf(if (main) withAlpha(Color.BLACK, 50) else p.leatherLight), bg, null)
        val h = dpi(ctx, 9); val w = dpi(ctx, 18)
        setPadding(w, h, w, h)
        minWidth = dpi(ctx, 88)
        isClickable = true; isFocusable = true
        setOnClickListener { onTap() }
    }

    /** A box to type in: just writing on the page's ruled line, as in the journal. */
    fun field(ctx: Context, hint: String, secret: Boolean = false, multi: Boolean = false, sp: Float = BIG) = EditText(ctx).apply {
        this.hint = hint; textSize = sp; typeface = hand; includeFontPadding = false
        setTextColor(p.ink); setHintTextColor(withAlpha(p.pencil, 140))
        highlightColor = p.select
        background = null
        setPadding(0, 0, 0, 0)
        inputType = when {
            secret -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            multi -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            else -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
        }
        if (multi) { gravity = Gravity.TOP or Gravity.START; lineHeight = line(ctx) } else isSingleLine = true
        // (one line swaps out the dots, so a password is hidden again after it)
        if (secret) transformationMethod = android.text.method.PasswordTransformationMethod.getInstance()
        typeface = hand                                  // (a password's inputType switches it to monospace)
        if (p.modern) {                                  // Modern: a box with a fine line round it (no ruled line to write on)
            background = GradientDrawable().apply { cornerRadius = dp(ctx, 6f); setColor(p.paper); setStroke(dpi(ctx, 1), p.line) }
            val h = dpi(ctx, 9); val w = dpi(ctx, 11)
            setPadding(w, h, w, h)
            textSize = 15f
        }
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
    }

    /** Side by side on one ruled line, their writing all on it. */
    fun row(ctx: Context, vararg views: View, gap: Int = 16): LinearLayout = Row(ctx).apply {
        orientation = LinearLayout.HORIZONTAL
        isBaselineAligned = true
        views.forEachIndexed { i, v ->
            if (i > 0) addView(View(ctx), LinearLayout.LayoutParams(dpi(ctx, gap), 1))
            addView(v)
        }
    }

    /** A row's writing line: where its children's writing lines up (Android's own leaves out its padding). */
    private class Row(ctx: Context) : LinearLayout(ctx) {
        override fun getBaseline(): Int {
            var b = -1
            for (i in 0 until childCount) { val c = getChildAt(i); if (c.visibility != GONE) b = max(b, c.baseline) }
            return if (b < 0) -1 else paddingTop + b
        }
    }

    fun wide(v: View, weight: Float = 1f) = v.apply {
        layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, weight)
    }

    /** A whole ruled line you can tap (a login in the list), lit up while it's held. */
    fun tappable(ctx: Context, v: LinearLayout, onTap: () -> Unit) = v.apply {
        val pt = Paint().apply { typeface = hand; textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, BIG, ctx.resources.displayMetrics) }
        val asc = -pt.fontMetrics.ascent
        setPadding(dpi(ctx, 6), max(0, (line(ctx) - lift(ctx) - asc).toInt() - dpi(ctx, 3)), dpi(ctx, 6), lift(ctx) - dpi(ctx, 2))
        isClickable = true; isFocusable = true
        setOnClickListener { onTap() }
        background = RippleDrawable(ColorStateList.valueOf(if (p.modern) p.leatherLight else p.select), null,
            GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = dp(ctx, if (p.modern) 6f else 4f) })
    }
}

/** The page's writing, on ruled lines like the journal's: each thing put on it starts on a line, its writing on the
 *  rule, and the lines (and the margin) run on to the foot of the page. The first [head] things (the title) sit
 *  above the lines. */
class Sheet(ctx: Context) : ViewGroup(ctx) {
    class LP(val skip: Int = 0, val gravity: Int = Gravity.START, val indent: Int = 0, val full: Boolean = true) :
        ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)

    var head = 0
    private val L = Look.line(ctx)
    private val lift = Look.lift(ctx)
    private var rulesTop = 0
    private val tops = mutableListOf<Int>()
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

    init { setWillNotDraw(false); defaultFocusHighlightEnabled = false }

    override fun onMeasure(ws: Int, hs: Int) {
        val w = MeasureSpec.getSize(ws)
        val inner = w - paddingLeft - paddingRight
        var y = paddingTop
        rulesTop = paddingTop
        tops.clear()
        for (i in 0 until childCount) {
            val c = getChildAt(i)
            val lp = c.layoutParams as? LP ?: LP()
            val cw = inner - lp.indent
            c.measure(MeasureSpec.makeMeasureSpec(cw, if (lp.full) MeasureSpec.EXACTLY else MeasureSpec.AT_MOST),
                MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED))
            if (c.visibility == GONE) { tops.add(y); continue }
            if (i < head) {
                tops.add(y); y += c.measuredHeight
                rulesTop = y
                continue
            }
            y += lp.skip * L
            val b = c.baseline
            var top = if (b >= 0) y + L - lift - b else y + (L - c.measuredHeight) / 2
            while (top < y) top += L                        // (taller than a line: down to the next rule)
            tops.add(top)
            y += max(1, ceil((top - y + c.measuredHeight - lift - Look.dp(context, 3f)) / L).toInt()) * L   // (it may reach a little under its line)
        }
        val h = y + paddingBottom
        setMeasuredDimension(w, if (MeasureSpec.getMode(hs) == MeasureSpec.EXACTLY) max(h, MeasureSpec.getSize(hs)) else h)
    }

    override fun onLayout(changed: Boolean, l: Int, t: Int, r: Int, b: Int) {
        val inner = width - paddingLeft - paddingRight
        for (i in 0 until childCount) {
            val c = getChildAt(i)
            if (c.visibility == GONE) continue
            val lp = c.layoutParams as? LP ?: LP()
            val x = when (lp.gravity and Gravity.HORIZONTAL_GRAVITY_MASK) {
                Gravity.CENTER_HORIZONTAL -> paddingLeft + (inner - c.measuredWidth) / 2
                Gravity.END, Gravity.RIGHT -> paddingLeft + inner - c.measuredWidth
                else -> paddingLeft + lp.indent
            }
            val top = tops.getOrElse(i) { 0 }
            c.layout(x, top, x + c.measuredWidth, top + c.measuredHeight)
        }
    }

    override fun onDraw(c: Canvas) {
        val p = Look.p
        paint.strokeWidth = Look.dp(context, 1f)
        paint.color = p.rule
        var y = rulesTop + L
        if (Look.ruled) while (y < height - L / 3) { c.drawLine(0f, y.toFloat(), width.toFloat(), y.toFloat(), paint); y += L }
        if (Look.marginLine) {
            paint.color = Look.withAlpha(p.margin, 210)
            val mx = paddingLeft - Look.dp(context, 12f)
            c.drawLine(mx, 0f, mx, height.toFloat(), paint)
        }
    }

    override fun generateDefaultLayoutParams() = LP()
    override fun checkLayoutParams(p: ViewGroup.LayoutParams?) = p is LP
    override fun generateLayoutParams(p: ViewGroup.LayoutParams?) = LP()
}

/** The book behind the page: the theme's cover (leather, or the Café's kraft board) and its paper. */
class PageBackground(private val ctx: Context) : android.graphics.drawable.Drawable() {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    var top = 0f
    private fun d(v: Float) = Look.dp(ctx, v)

    override fun draw(c: Canvas) {
        val p = Look.p
        val b = bounds
        val w = b.width().toFloat(); val h = b.height().toFloat()
        if (p.modern) {                                    // Modern: one flat window, as on your PC
            c.drawColor(p.leather)
            return
        }
        // the cover
        paint.color = Color.BLACK                          // (opaque: a shader is drawn at the paint's own alpha)
        paint.shader = LinearGradient(0f, 0f, w, h, p.leatherLight, p.leatherDark, Shader.TileMode.CLAMP)
        c.drawRect(0f, 0f, w, h, paint)
        paint.shader = null
        // the stitching round it
        val m = d(8f)
        paint.style = Paint.Style.STROKE
        paint.color = Look.withAlpha(p.stitch, 170)
        paint.strokeWidth = d(1.3f)
        paint.pathEffect = android.graphics.DashPathEffect(floatArrayOf(d(5f), d(3.5f)), 0f)
        c.drawRoundRect(RectF(m / 2, top + m / 2, w - m / 2, h - m / 2), d(8f), d(8f), paint)
        paint.pathEffect = null
        paint.style = Paint.Style.FILL
        // the page, with the edges of the pages under it
        val r = RectF(m + d(2f), top + m + d(2f), w - m - d(2f), h - m - d(4f))
        val round = d(if (p.cafe) 7f else 4f)
        paint.color = Look.withAlpha(Color.BLACK, 60)
        c.drawRoundRect(RectF(r.left, r.top + d(2f), r.right + d(1f), r.bottom + d(4f)), round, round, paint)
        paint.color = p.paperShade
        c.drawRoundRect(RectF(r.left + d(2f), r.top + d(2f), r.right + d(1f), r.bottom + d(3f)), round, round, paint)
        paint.color = p.paper
        if (p.torn) c.drawPath(tornPath(r), paint) else c.drawRoundRect(r, round, round, paint)
        // a little age at the page's edges
        paint.color = Color.BLACK
        paint.shader = RadialGradient(r.centerX(), r.centerY(), max(r.width(), r.height()) * .72f,
            intArrayOf(Color.TRANSPARENT, Color.TRANSPARENT, Look.withAlpha(p.aged, if (p.dark) 90 else if (p.torn) 120 else 50)),
            floatArrayOf(0f, .6f, 1f), Shader.TileMode.CLAMP)
        if (p.torn) c.drawPath(tornPath(r), paint) else c.drawRoundRect(r, round, round, paint)
        paint.shader = null
        if (p.cafe) { tape(c, r.left + d(20f), r.top + d(6f), -34f, p.tabs[0]); tape(c, r.right - d(20f), r.top + d(6f), 34f, p.tabs[3]) }
    }

    private var tornFor: RectF? = null
    private var torn: Path? = null
    /** Parchment torn by hand: its edges wander in and out (the same way every time). */
    private fun tornPath(r: RectF): Path {
        torn?.let { if (tornFor == r) return it }
        val rnd = Random(7)
        val path = Path()
        val step = d(6f); val j = d(2.8f)
        var x = r.left; path.moveTo(r.left + rnd.nextFloat() * j, r.top + rnd.nextFloat() * j)
        while (x < r.right) { x = minOf(r.right, x + step); path.lineTo(x, r.top + rnd.nextFloat() * j) }
        var y = r.top
        while (y < r.bottom) { y = minOf(r.bottom, y + step); path.lineTo(r.right - rnd.nextFloat() * j, y) }
        x = r.right
        while (x > r.left) { x = maxOf(r.left, x - step); path.lineTo(x, r.bottom - rnd.nextFloat() * j) }
        y = r.bottom
        while (y > r.top) { y = maxOf(r.top, y - step); path.lineTo(r.left + rnd.nextFloat() * j, y) }
        path.close()
        torn = path; tornFor = RectF(r)
        return path
    }

    /** A strip of washi tape holding the page down, at a slant, with torn ends. */
    private fun tape(c: Canvas, cx: Float, cy: Float, angle: Float, color: Int) {
        c.save()
        c.rotate(angle, cx, cy)
        val w = d(66f); val h = d(20f)
        val path = Path()
        path.moveTo(cx - w / 2, cy - h / 2)
        path.lineTo(cx + w / 2, cy - h / 2)
        for (k in 1..6) path.lineTo(cx + w / 2 - (if (k % 2 == 1) d(3f) else 0f), cy - h / 2 + h * k / 6)
        path.lineTo(cx - w / 2, cy + h / 2)
        for (k in 1..6) path.lineTo(cx - w / 2 + (if (k % 2 == 1) d(3f) else 0f), cy + h / 2 - h * k / 6)
        path.close()
        paint.color = Look.withAlpha(color, 190)
        c.drawPath(path, paint)
        c.clipPath(path)
        paint.color = Look.withAlpha(Color.WHITE, 50)                 // its little pattern of stripes
        paint.strokeWidth = d(2.2f)
        var x = cx - w / 2
        while (x < cx + w / 2 + d(6f)) { c.drawLine(x, cy - h / 2, x - d(6f), cy + h / 2, paint); x += d(8f) }
        c.restore()
    }

    override fun setAlpha(alpha: Int) {}
    override fun setColorFilter(cf: android.graphics.ColorFilter?) {}
    @Deprecated("Deprecated in Java")
    override fun getOpacity() = android.graphics.PixelFormat.OPAQUE
}

/** The journal's little padlock, in red ink, before "lock". */
class Padlock(ctx: Context, private val sizeDp: Float = 13f, private val color: () -> Int = { Look.p.red }) : View(ctx) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val d = Look.dp(ctx, sizeDp)
    override fun onMeasure(w: Int, h: Int) = setMeasuredDimension((d * .9f).toInt(), d.toInt())
    override fun onDraw(c: Canvas) {
        val w = width.toFloat(); val h = height.toFloat()
        paint.color = color()
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = w * .14f
        val sh = Path()
        sh.moveTo(w * .25f, h * .5f); sh.lineTo(w * .25f, h * .32f)
        sh.arcTo(RectF(w * .25f, h * .06f, w * .75f, h * .58f), 180f, 180f)
        sh.lineTo(w * .75f, h * .5f)
        c.drawPath(sh, paint)
        paint.style = Paint.Style.FILL
        c.drawRoundRect(RectF(w * .06f, h * .44f, w * .94f, h * .98f), w * .14f, w * .14f, paint)
    }
    /** (its foot sits on the writing's line, beside "lock") */
    override fun getBaseline() = d.toInt()
}

/** The magnifying glass before "search…", pencilled. */
class Glass(ctx: Context) : View(ctx) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val d = Look.dp(ctx, 16f)
    override fun onMeasure(w: Int, h: Int) = setMeasuredDimension(d.toInt(), d.toInt())
    override fun onDraw(c: Canvas) {
        paint.color = Look.p.pencil; paint.strokeWidth = d * .1f
        c.drawCircle(d * .42f, d * .42f, d * .32f, paint)
        c.drawLine(d * .66f, d * .66f, d * .95f, d * .95f, paint)
    }
    override fun getBaseline() = (d * .95f).toInt()
}

/** A group's little arrow: pointing down while it's open, right while it's folded away. */
class Arrow(ctx: Context, private val open: Boolean, private val color: Int) : View(ctx) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val d = Look.dp(ctx, 11f)
    override fun onMeasure(w: Int, h: Int) = setMeasuredDimension(d.toInt(), d.toInt())
    override fun onDraw(c: Canvas) {
        paint.color = color
        if (Look.p.modern) {                               // Modern: a chevron, a modern app's
            paint.style = Paint.Style.STROKE; paint.strokeWidth = d * .15f
            paint.strokeCap = Paint.Cap.ROUND; paint.strokeJoin = Paint.Join.ROUND
            val ch = Path()
            if (open) { ch.moveTo(d * .15f, d * .35f); ch.lineTo(d / 2, d * .7f); ch.lineTo(d * .85f, d * .35f) }
            else { ch.moveTo(d * .35f, d * .15f); ch.lineTo(d * .7f, d / 2); ch.lineTo(d * .35f, d * .85f) }
            c.drawPath(ch, paint)
            return
        }
        paint.style = Paint.Style.FILL
        val path = Path()
        if (open) { path.moveTo(0f, d * .2f); path.lineTo(d, d * .2f); path.lineTo(d / 2, d * .85f) }
        else { path.moveTo(d * .2f, 0f); path.lineTo(d * .85f, d / 2); path.lineTo(d * .2f, d) }
        path.close()
        c.drawPath(path, paint)
    }
    override fun getBaseline() = (d * .92f).toInt()
}

/** A question, on a card of the journal's note paper (like the boxes on your PC): its title, a few words, and a
 *  button for each answer, the first in red. Tapping outside it, or Back, is the last answer (Cancel). */
object Ask {
    fun show(act: android.app.Activity, title: String, words: String, vararg answers: Pair<String, () -> Unit>) {
        val p = Look.p
        val d = android.app.Dialog(act)
        val pad = Look.dpi(act, 22)
        val box = LinearLayout(act).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, Look.dpi(act, 18), pad, Look.dpi(act, 16))
            background = GradientDrawable().apply {
                if (p.modern) { setColor(p.paper); cornerRadius = Look.dp(act, 8f); setStroke(Look.dpi(act, 1), p.line) }
                else {
                    setColor(p.paperLight); cornerRadius = Look.dp(act, if (p.cafe) 10f else 4f)
                    setStroke(Look.dpi(act, 1), Look.withAlpha(p.paperShade, 255))
                }
            }
            elevation = Look.dp(act, 10f)
        }
        box.addView(Look.text(act, title, if (p.modern) 18f else 30f, p.ink, Look.script))
        box.addView(Look.text(act, words, if (p.modern) 15f else 18f, if (p.modern) p.pencil else p.ink).apply {
            setLineSpacing(0f, if (p.modern) 1.3f else 1.1f); setPadding(0, Look.dpi(act, 8), 0, Look.dpi(act, 18)) })
        val row = LinearLayout(act).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.END }
        answers.forEachIndexed { i, (label, act2) ->
            val b = Look.button(act, label, main = i == 0) { d.dismiss(); act2() }.apply { minWidth = 0 }
            val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            if (i > 0) lp.marginStart = Look.dpi(act, 10)
            row.addView(b, lp)
        }
        box.addView(row)
        d.setContentView(box)
        d.window?.setBackgroundDrawable(android.graphics.drawable.ColorDrawable(Color.TRANSPARENT))
        d.window?.setLayout((act.resources.displayMetrics.widthPixels * .88f).toInt(), ViewGroup.LayoutParams.WRAP_CONTENT)
        d.setOnCancelListener { answers.lastOrNull()?.second?.invoke() }
        d.show()
    }
}

/** A little box to tick, pencilled, with a red tick in it when it's on (the password maker's choices). */
class Tick(ctx: Context, var on: Boolean) : View(ctx) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val d = Look.dp(ctx, 17f)
    override fun onMeasure(w: Int, h: Int) = setMeasuredDimension(d.toInt(), d.toInt())
    override fun onDraw(c: Canvas) {
        val p = Look.p
        if (p.modern) {                                    // rounded; filled with the accent, a dark tick, when on
            val r = RectF(1f, 1f, d - 1, d - 1)
            paint.strokeCap = Paint.Cap.ROUND; paint.strokeJoin = Paint.Join.ROUND
            if (on) { paint.style = Paint.Style.FILL; paint.color = p.red; c.drawRoundRect(r, d * .28f, d * .28f, paint) }
            else { paint.style = Paint.Style.STROKE; paint.strokeWidth = d * .08f; paint.color = p.pencil; c.drawRoundRect(r, d * .28f, d * .28f, paint) }
            if (on) {
                paint.style = Paint.Style.STROKE; paint.color = p.onAccent; paint.strokeWidth = d * .12f
                val path = Path(); path.moveTo(d * .26f, d * .52f); path.lineTo(d * .44f, d * .7f); path.lineTo(d * .76f, d * .32f)
                c.drawPath(path, paint)
            }
            return
        }
        paint.style = Paint.Style.FILL; paint.color = p.paperLight
        c.drawRoundRect(RectF(1f, 1f, d - 1, d - 1), d * .15f, d * .15f, paint)
        paint.style = Paint.Style.STROKE; paint.strokeWidth = d * .08f; paint.color = p.pencil
        c.drawRoundRect(RectF(1f, 1f, d - 1, d - 1), d * .15f, d * .15f, paint)
        if (on) {
            paint.color = p.red; paint.strokeWidth = d * .14f; paint.strokeCap = Paint.Cap.ROUND
            val path = Path(); path.moveTo(d * .22f, d * .52f); path.lineTo(d * .43f, d * .74f); path.lineTo(d * .8f, d * .26f)
            c.drawPath(path, paint)
        }
    }
    override fun getBaseline() = (d * .9f).toInt()
}

/** A small choice among a few (lower, Title, UPPER…): lit up when it's the one chosen. */
fun chip(ctx: Context, label: String, chosen: Boolean, onTap: () -> Unit) = Look.text(ctx, label, Look.SMALL + .5f,
    if (chosen) Look.p.ink else Look.p.pencil).apply {
    val h = Look.dpi(ctx, 3); val w = Look.dpi(ctx, 9)
    setPadding(w, h, w, h)
    background = GradientDrawable().apply {
        cornerRadius = Look.dp(ctx, if (Look.p.modern) 6f else 5f)
        if (Look.p.modern) { setColor(if (chosen) Look.p.leatherLight else Color.TRANSPARENT); setStroke(Look.dpi(ctx, 1), Look.p.line) }
        else if (chosen) { setColor(Look.p.select); setStroke(Look.dpi(ctx, 1), Look.withAlpha(Look.p.ink, 90)) }
        else setStroke(Look.dpi(ctx, 1), Look.withAlpha(Look.p.pencil, 90))
    }
    isClickable = true; isFocusable = true
    setOnClickListener { onTap() }
}
