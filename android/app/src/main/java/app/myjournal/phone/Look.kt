package app.myjournal.phone

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.text.InputType
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView

/** The journal's colours (the theme chosen on your PC) and its fonts. */
class Palette(val paper: Int, val paperLight: Int, val ink: Int, val pencil: Int, val red: Int, val line: Int,
              val faint: Int, val leather: Int, val leatherDark: Int, val select: Int, val tab: Int)

object Look {
    private fun c(s: String) = Color.parseColor(s)
    private val THEMES = mapOf(
        "classic" to Palette(c("#fbf6e9"), c("#fffcf4"), c("#25306a"), c("#8c8270"), c("#a8323a"), c("#c9bb9a"),
            c("#c4b9a3"), c("#5b2f22"), c("#4a251b"), c("#f6e2a6"), c("#b0736c")),
        "rustic" to Palette(c("#f3e8cb"), c("#f8f0dc"), c("#2e1f12"), c("#85704f"), c("#8c2d1f"), c("#a98a5a"),
            c("#b9a37d"), c("#4a2b1c"), c("#2f1b11"), c("#e6d29a"), c("#5e3f52")),
        "cafe" to Palette(c("#fbf4e6"), c("#fffaf1"), c("#3b2a22"), c("#8d7462"), c("#b4553f"), c("#c9ae8a"),
            c("#c7b29b"), c("#a8794c"), c("#8c6238"), c("#f1dfc4"), c("#ad8fb3")))

    var p: Palette = THEMES.getValue("classic")
        private set
    lateinit var hand: Typeface
    lateinit var script: Typeface
    lateinit var serif: Typeface
    private var ready = false

    fun init(ctx: Context) {
        if (!ready) {
            hand = ctx.resources.getFont(R.font.patrick_hand)
            script = ctx.resources.getFont(R.font.dancing_script)
            serif = ctx.resources.getFont(R.font.gelasio_italic)
            ready = true
        }
        p = THEMES[Store(ctx).paired()?.theme ?: "classic"] ?: THEMES.getValue("classic")
    }

    fun dp(ctx: Context, v: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, ctx.resources.displayMetrics)
    fun dpi(ctx: Context, v: Int) = dp(ctx, v.toFloat()).toInt()

    // ---------------------------------------------------------------- pieces
    fun text(ctx: Context, s: CharSequence, sp: Float = 19f, color: Int = p.ink, font: Typeface = hand) =
        TextView(ctx).apply {
            text = s; textSize = sp; setTextColor(color); typeface = font
            setLineSpacing(0f, 1.08f)
        }

    fun title(ctx: Context, s: String) = text(ctx, s, 38f, p.ink, script).apply { includeFontPadding = true }
    fun subtitle(ctx: Context, s: String) = text(ctx, s, 14f, p.pencil, serif)
    fun small(ctx: Context, s: CharSequence, color: Int = p.pencil) = text(ctx, s, 15.5f, color)

    /** Red ink you can tap, like the journal's links. */
    fun link(ctx: Context, s: String, sp: Float = 19f, onTap: () -> Unit) = text(ctx, s, sp, p.red).apply {
        val pad = dpi(ctx, 6)
        setPadding(0, pad, 0, pad)
        isClickable = true; isFocusable = true
        setOnClickListener { onTap() }
        background = RippleDrawable(ColorStateList.valueOf(withAlpha(p.red, 40)), null, GradientDrawable().apply { setColor(Color.WHITE) })
    }

    fun withAlpha(c: Int, a: Int) = Color.argb(a, Color.red(c), Color.green(c), Color.blue(c))
    fun shade(c: Int, f: Float) = Color.rgb(minOf(255, (Color.red(c) * f).toInt()), minOf(255, (Color.green(c) * f).toInt()),
        minOf(255, (Color.blue(c) * f).toInt()))

    /** A flat button: red for the main thing, outlined ink for the rest (a shade darker while held). */
    fun button(ctx: Context, s: String, main: Boolean = true, onTap: () -> Unit) = TextView(ctx).apply {
        text = s; textSize = 19f; typeface = hand; gravity = Gravity.CENTER
        setTextColor(if (main) p.paperLight else p.ink)
        val r = dp(ctx, 5f)
        val bg = GradientDrawable().apply {
            cornerRadius = r
            if (main) { setColor(p.red); setStroke(dpi(ctx, 1), shade(p.red, .7f)) }
            else { setColor(Color.TRANSPARENT); setStroke(dpi(ctx, 1), withAlpha(p.ink, 110)) }
        }
        background = RippleDrawable(ColorStateList.valueOf(if (main) withAlpha(Color.BLACK, 50) else withAlpha(p.ink, 40)), bg, null)
        val h = dpi(ctx, 10); val w = dpi(ctx, 22)
        setPadding(w, h, w, h)
        minWidth = dpi(ctx, 96)
        isClickable = true; isFocusable = true
        setOnClickListener { onTap() }
    }

    /** A box to type in, written on a ruled line. */
    fun field(ctx: Context, hint: String, secret: Boolean = false, multi: Boolean = false) = EditText(ctx).apply {
        this.hint = hint; textSize = 19f; typeface = hand
        setTextColor(p.ink); setHintTextColor(withAlpha(p.pencil, 150))
        highlightColor = p.select
        backgroundTintList = ColorStateList.valueOf(p.line)
        inputType = when {
            secret -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            multi -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            else -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
        }
        if (multi) { minLines = 2; gravity = Gravity.TOP or Gravity.START } else isSingleLine = true
        // (one line swaps out the dots, so a password is hidden again after it)
        if (secret) transformationMethod = android.text.method.PasswordTransformationMethod.getInstance()
        typeface = hand                                  // (a password's inputType switches it to monospace)
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
    }

    fun gap(ctx: Context, dp: Int) = View(ctx).apply { layoutParams = LinearLayout.LayoutParams(1, dpi(ctx, dp)) }

    fun rule(ctx: Context) = View(ctx).apply {
        setBackgroundColor(withAlpha(p.line, 150))
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, maxOf(1, dpi(ctx, 1) / 2 + 1))
    }

    fun row(ctx: Context, vararg views: View, gap: Int = 14) = LinearLayout(ctx).apply {
        orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
        views.forEachIndexed { i, v ->
            if (i > 0) addView(View(ctx), LinearLayout.LayoutParams(dpi(ctx, gap), 1))
            addView(v)
        }
    }

    fun wide(v: View, weight: Float = 1f) = v.apply {
        layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, weight)
    }
}

/** The page: cream paper on the journal's leather cover. */
class PageBackground(private val ctx: Context) : android.graphics.drawable.Drawable() {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    var top = 0f
    override fun draw(c: Canvas) {
        val p = Look.p
        val b = bounds
        paint.shader = null
        paint.color = p.leather
        c.drawRect(b.left.toFloat(), b.top.toFloat(), b.right.toFloat(), b.bottom.toFloat(), paint)
        val m = Look.dp(ctx, 7f)
        val r = RectF(b.left + m, b.top + top + m, b.right - m, b.bottom - m)
        paint.color = Look.shade(p.leather, .8f)
        c.drawRoundRect(RectF(r.left - 1, r.top - 1, r.right + 1, r.bottom + 2), Look.dp(ctx, 6f), Look.dp(ctx, 6f), paint)
        paint.color = p.paper
        c.drawRoundRect(r, Look.dp(ctx, 5f), Look.dp(ctx, 5f), paint)
        // the stitching round the cover
        paint.color = Look.withAlpha(Look.shade(p.leather, 1.9f), 150)
        paint.strokeWidth = Look.dp(ctx, 1.2f)
        paint.pathEffect = android.graphics.DashPathEffect(floatArrayOf(Look.dp(ctx, 4f), Look.dp(ctx, 3f)), 0f)
        paint.style = Paint.Style.STROKE
        val s = m / 2
        c.drawRoundRect(RectF(b.left + s, b.top + top + s, b.right - s, b.bottom - s), Look.dp(ctx, 7f), Look.dp(ctx, 7f), paint)
        paint.style = Paint.Style.FILL
        paint.pathEffect = null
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
}
