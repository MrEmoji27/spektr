package dev.spektr

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Typeface
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import android.view.View
import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * One frame of the words, as the engine sent it (spektr_android.Engine.lyric_stage). Immutable: the
 * render thread makes a new one each frame and [LyricStage] reads whichever is newest.
 */
class StageSheet(
    val kind: String,
    val id: String,
    val message: String,
    val track: String,
    val index: Int,
    val progress: Float,
    val synced: Boolean,
    val exact: Boolean,
    val playing: Int,
    val position: Float,
    val duration: Float,
    val lead: Float,
    val align: Char,
    val gain: Float,
    val levels: IntArray,
    val lines: List<String>,
    /** A kick's light, 0..1, easing off: the words nod to it. */
    val kick: Float = 0f,
    /** Per line, how many times the same words were sung before (0 the first time). */
    val repeats: IntArray = IntArray(0),
    /** Per line, its reading in Latin letters for the second line ("" none); empty when off. */
    val roman: List<String> = emptyList(),
    /** TTY: the words' band between the terminal's prompt and its foot, top and bottom as shares
     *  of the height; null for the other kinds. */
    val band: FloatArray? = null,
) {
    /** The same sheet with another line as the one being sung, untimed: the paused screensaver. */
    fun showing(i: Int): StageSheet = StageSheet(kind, id, message, track, i, 0f, false, exact, playing,
        position, duration, lead, align, gain, levels, lines, 0f, repeats, roman, band)

    companion object {
        private const val FIELD = '\u001f'
        private const val RECORD = '\u001e'

        /** The sheet in [text]; its lines from [prev] when the engine sent "=" (same id). */
        fun parse(text: String, prev: StageSheet?): StageSheet? {
            // s1: no kick, repeats or readings; s2 adds them; s3 adds the band before the lines.
            val v3 = text.startsWith("s3")
            val v2 = v3 || text.startsWith("s2")
            val n = if (v3) 21 else if (v2) 20 else 17
            val f = text.split(FIELD, limit = n)
            if (f.size < n || (f[0] != "s1" && f[0] != "s2" && f[0] != "s3")) return null
            val id = f[2]
            val same = prev != null && prev.id == id
            val lines = when {
                f[n - 1] != "=" -> if (f[n - 1].isEmpty()) emptyList() else f[n - 1].split(RECORD)
                same -> prev!!.lines
                else -> emptyList()
            }
            val repeats = when {
                !v2 -> IntArray(0)
                f[17] != "=" -> f[17].split(',').mapNotNull { it.toIntOrNull() }.toIntArray()
                same -> prev!!.repeats
                else -> IntArray(0)
            }
            val roman = when {
                !v2 -> emptyList()
                f[18] != "=" -> if (f[18].isEmpty()) emptyList() else f[18].split(RECORD)
                same -> prev!!.roman
                else -> emptyList()
            }
            return StageSheet(
                kind = f[1], id = id, message = f[3], track = f[4],
                index = f[5].toIntOrNull() ?: -1,
                progress = f[6].toFloatOrNull() ?: 0f,
                synced = f[7] == "1", exact = f[8] == "1",
                playing = f[9].toIntOrNull() ?: -1,
                position = f[10].toFloatOrNull() ?: 0f,
                duration = f[11].toFloatOrNull() ?: 0f,
                lead = f[12].toFloatOrNull() ?: 0f,
                align = f[13].firstOrNull() ?: 'l',
                gain = f[14].toFloatOrNull() ?: 1f,
                levels = f[15].split(',').mapNotNull { it.toIntOrNull() }.toIntArray(),
                lines = lines,
                kick = if (v2) f[16].toFloatOrNull() ?: 0f else 0f,
                repeats = repeats,
                roman = roman,
                band = if (v3) f[19].split(',').mapNotNull { it.toFloatOrNull() }
                    .takeIf { it.size == 2 }?.toFloatArray() else null,
            )
        }
    }
}

/** One line of [l] drawn alone, none of its neighbours' marks: the visible text as one run, in
 *  the layout's paint. Used to put a line's unsung letters back after a lit pass reached into it. */
internal fun drawLineAlone(canvas: Canvas, l: StaticLayout, line: Int) {
    val s = l.getLineStart(line)
    val e = l.getLineVisibleEnd(line)
    if (e <= s) return
    val rtl = l.getParagraphDirection(line) == Layout.DIR_RIGHT_TO_LEFT
    // The first letter's edge: its left in a left-to-right line, its right in a right-to-left one.
    val edge = l.getPrimaryHorizontal(s)
    val x = if (rtl) edge - l.paint.getRunAdvance(l.text, s, e, s, e, true, e) else edge
    canvas.drawTextRun(l.text, s, e, s, e, x, l.getLineBaseline(line).toFloat(), rtl, l.paint)
}

/**
 * Lyrics and Lyric Line drawn as real text, not grid cells.
 *
 * The grid draws a line as one code point a cell, in one size, and moves a whole row at a time.
 * Here the platform's text stack does it: every script shaped by the system's Noto fonts, right to
 * left where the script is, sizes free, and the list glides up at the display's own rate between
 * the engine's frames. The engine still decides what is shown (which line, how far it is sung, the
 * brightness from the beat); this view only lays it out and moves it.
 *
 * - "list" (Lyrics): the lines in a column, the one being sung at 40% down the screen, bright and
 *   swept; the rest dimmer with distance. A new line glides the column up (the desktop's 0.16 s ease).
 * - "line" (Lyric Line): only the line being sung, as big as fits in up to three rows; the old line
 *   rises out and fades while the new one rises in.
 *
 * The sweep is a clip, as in [LyricOverlay]: the line in the low colour, again in the high colour
 * clipped at the end of the last sung cluster, so a conjunct is never cut in two.
 */
class LyricStage(context: Context) : View(context) {
    /** The theme's ramp, which the engine's colour indices point into. */
    var ramp: IntArray = IntArray(0)

    private val listPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.create(Typeface.DEFAULT, 500, false)
    }
    private val bigPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.create(Typeface.DEFAULT, 800, false)
    }
    private val smallPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.create(Typeface.DEFAULT, 400, false)
    }
    private val barPaint = Paint()
    // TTY: a terminal's letters, monospace, the line being typed heavier than the lines above it.
    private val ttyBig = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD) }
    private val ttySmall = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Typeface.MONOSPACE }
    private val cursorPaint = Paint()

    // The faces in use, rebuilt when the picked font changes (EngineManager.stageFonts).
    private var faceKey = "\u0000"

    private fun useFaces(kind: String) {
        val family = EngineManager.stageFonts[EngineManager.mode].orEmpty()
        if (family == faceKey) return
        faceKey = family
        if (family.isEmpty()) {
            listPaint.typeface = Typeface.create(Typeface.DEFAULT, 500, false)
            bigPaint.typeface = Typeface.create(Typeface.DEFAULT, 800, false)
            ttyBig.typeface = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD)
            ttySmall.typeface = Typeface.MONOSPACE
        } else {
            listPaint.typeface = EngineManager.typefaceFor(context, family, Typeface.NORMAL)
            bigPaint.typeface = EngineManager.typefaceFor(context, family, Typeface.BOLD)
            ttyBig.typeface = bigPaint.typeface
            ttySmall.typeface = listPaint.typeface
        }
        ttyKey = ""
        cacheKey = ""                  // lay the lines out again in the new face
        leaving = null
    }

    private val redraw: () -> Unit = { postInvalidateOnAnimation() }

    // The list's scroll, eased here at the display rate (the engine's index jumps a whole line).
    private var disp = Float.NaN
    private var lastNs = 0L

    // The big line: which one, since when, and the one it replaced (rising out).
    private var lineIndex = Int.MIN_VALUE
    private var lineId = ""
    private var lineBornNs = 0L
    private var leaving: StaticLayout? = null
    private var leavingTop = 0f

    // Laid-out lines, kept while the words, width, size and alignment hold.
    private var cacheKey = ""
    private var layouts: List<StaticLayout> = emptyList()
    private var readings: List<StaticLayout?> = emptyList()
    private val readPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.create(Typeface.DEFAULT, 400, false)
    }

    // The word that pops as the sweep reaches it: which, and since when.
    private var popKey = ""
    private var popNs = 0L

    // TTY: the typed line's layout and what it was laid out for, and when the line last changed.
    private var ttyKey = ""
    private var ttyLayout: StaticLayout? = null
    private var ttyIndex = Int.MIN_VALUE
    private var ttyId = ""
    private var ttyChangedNs = 0L

    // The paused screensaver: since when the player is paused, and the drift through the song.
    private var pausedNs = 0L
    private var drift = 0f

    init {
        setWillNotDraw(false)
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        EngineManager.stageInvalidate = redraw
    }

    override fun onWindowVisibilityChanged(visibility: Int) {
        super.onWindowVisibilityChanged(visibility)
        if (visibility == VISIBLE) {
            EngineManager.stageInvalidate = redraw      // the one on screen is the one the engine nudges
            invalidate()
        }
    }

    override fun onDetachedFromWindow() {
        if (EngineManager.stageInvalidate === redraw) EngineManager.stageInvalidate = null
        super.onDetachedFromWindow()
    }

    private fun colour(sheet: StageSheet, level: Float): Int {
        if (ramp.isEmpty()) return 0xFFFFFFFF.toInt()
        val lv = sheet.levels
        if (lv.isEmpty()) return ramp[(level.coerceIn(0f, 1f) * (ramp.size - 1)).roundToInt()]
        val i = (level.coerceIn(0f, 1f) * (lv.size - 1)).roundToInt()
        return ramp.getOrElse(lv[i]) { ramp.last() }
    }

    private fun alignment(a: Char): Layout.Alignment = when (a) {
        'c' -> Layout.Alignment.ALIGN_CENTER
        'r' -> Layout.Alignment.ALIGN_OPPOSITE
        else -> Layout.Alignment.ALIGN_NORMAL
    }

    private fun layout(text: String, paint: TextPaint, width: Int, align: Layout.Alignment): StaticLayout =
        StaticLayout.Builder.obtain(text, 0, text.length, paint, max(1, width))
            .setAlignment(align)
            .setIncludePad(false)
            .setBreakStrategy(Layout.BREAK_STRATEGY_BALANCED)
            .build()

    override fun onDraw(canvas: Canvas) {
        val sheet = EngineManager.stage ?: return
        if (ramp.isEmpty() || width <= 0 || height <= 0) return
        val now = System.nanoTime()
        val dt = if (lastNs == 0L) 0f else ((now - lastNs) / 1e9f).coerceIn(0f, 0.1f)
        lastNs = now
        // The grid's own brightness: 0.35 at home, rising on start, dimming on stop. Without it the
        // words sat at full light under the home controls.
        val bright = CaptureController.brightness(now)
        if (alpha != bright) alpha = bright
        val fading = bright != CaptureController.brightness(now + 16_000_000L)
        // Sized by the screen, never by the grid's rows: one "row" here is the auto row for this
        // screen and orientation (EngineManager.autoRowsFor), whatever detail the grid is set to.
        val cellH = height / EngineManager.autoRows.coerceAtLeast(1).toFloat()
        val cellW = cellH / 2f
        var moving = false
        useFaces(sheet.kind)
        // Paused a while: the words drift through the song on their own, a screensaver.
        if (sheet.playing == 0) { if (pausedNs == 0L) pausedNs = now } else { pausedNs = 0L; drift = 0f }
        val resting = pausedNs != 0L && (now - pausedNs) / 1e9f >= SAVER_AFTER_S && sheet.lines.isNotEmpty()
        if (sheet.kind == "tty") {
            // The grid draws the terminal round the words (title, prompt, notes, foot): only the
            // words here, and nothing while the terminal has a note up instead.
            if (sheet.message.isEmpty()) drawTty(canvas, sheet, cellH, now)
            postInvalidateOnAnimation()
            return
        }
        if (sheet.message.isNotEmpty()) {
            drawMessage(canvas, sheet, cellH)
        } else if (sheet.kind == "line") {
            val shown = if (resting) sheet.showing(saverLine(sheet, now)) else sheet
            moving = drawLine(canvas, shown, cellH, now)
        } else {
            if (resting) drift += dt * SAVER_LINES_PER_S
            moving = drawList(canvas, sheet, cellH, cellW, dt, if (resting) drift else -1f)
        }
        drawHead(canvas, sheet, cellH)
        // Draw again at the next screen refresh while there are words, whatever the engine says:
        // a missed engine nudge (a second activity copy, a return from the background) used to
        // leave the last picture standing, words frozen on an old song.
        postInvalidateOnAnimation()
    }

    /**
     * TTY's words in the band between the prompt and the foot: the line being sung typed out big in
     * monospace, letter by letter as it is sung, a block cursor after the last letter; the three lines
     * sung before it above, one row each, each older one dimmer. A line done moves up whole and the
     * ones above step down a rank (modes/tty.py _history, _RANKS, _SHIFT_S).
     */
    private fun drawTty(canvas: Canvas, sheet: StageSheet, cellH: Float, now: Long) {
        val lines = sheet.lines
        val i = sheet.index
        if (i < 0 || i >= lines.size) return
        if (i != ttyIndex || sheet.id != ttyId) {
            ttyChangedNs = if (ttyIndex == Int.MIN_VALUE || sheet.id != ttyId) 0L else now
            ttyIndex = i
            ttyId = sheet.id
        }
        val band = sheet.band
        val y0 = (band?.getOrNull(0) ?: 0.1f) * height
        val y1 = (band?.getOrNull(1) ?: 0.95f) * height
        val bandH = (y1 - y0).coerceAtLeast(cellH * 4)
        val colW = (width * 0.92f).toInt()
        val left = (width - colW) / 2f
        val text = lines[i]

        // The typed line: as big as fits in three rows and half the band, never bigger than 3.2 rows.
        val key = "$text|$colW|${bandH.toInt()}|${cellH.toInt()}|${ttyBig.typeface?.hashCode()}"
        if (key != ttyKey) {
            ttyKey = key
            var size = cellH * 3.2f
            var l: StaticLayout
            while (true) {
                ttyBig.textSize = size
                l = layout(text.ifBlank { " " }, ttyBig, colW, Layout.Alignment.ALIGN_CENTER)
                if ((l.lineCount <= 3 && l.height <= bandH * 0.5f) || size <= cellH * 0.9f) break
                size *= 0.9f
            }
            ttyLayout = l
        }
        val l = ttyLayout ?: return
        val top = y0 + (bandH - l.height) / 2f
        val hot = min(1f, 0.95f * sheet.gain)
        val hi = colour(sheet, hot)
        if (text.isNotBlank()) {
            if (sheet.synced) drawSwept(canvas, l, text, left, top, android.graphics.Color.TRANSPARENT, hi, sheet.progress)
            else drawSwept(canvas, l, text, left, top, hi, hi, 0f)
        }

        // The cursor: after the last letter typed, solid while typing, blinking when the line is out.
        val clusters = LyricOverlay.clusterCount(text)
        val n = if (!sheet.synced || text.isBlank()) clusters
            else LyricOverlay.litClusters(text, sheet.progress)
        val end = LyricOverlay.clusterEnd(text, n).coerceIn(0, text.length)
        val typing = sheet.synced && sheet.progress > 0f && sheet.progress < 1f
        val blink = ((now / 1_000_000_000.0) * 2.2).toInt() % 2 == 0
        if (sheet.playing != 0 && (typing || blink)) {
            val line = if (end == 0) 0 else l.getLineForOffset(end - 1)
            val x = when {
                // Nothing typed yet: where the line's first letter will be (it is centred).
                end == 0 -> if (text.isBlank()) width / 2f - left else l.getLineLeft(0)
                // At a wrapped line's end the offset reads as the next line's start: use this line's right.
                l.getLineForOffset(end) != line -> l.getLineRight(line)
                else -> l.getPrimaryHorizontal(end)
            }
            val lt = l.getLineTop(line).toFloat()
            val lb = l.getLineBottom(line).toFloat()
            val cw = ttyBig.measureText("M") * 0.62f
            cursorPaint.color = hi
            canvas.drawRect(left + x + cw * 0.25f, top + lt + (lb - lt) * 0.12f,
                left + x + cw * 1.25f, top + lb - (lb - lt) * 0.08f, cursorPaint)
        }

        // The lines already sung, newest at the bottom, just above the typed line.
        val moved = if (ttyChangedNs == 0L) 1f else ((now - ttyChangedNs) / 1e9f / TTY_SHIFT_S).coerceIn(0f, 1f)
        val ease = 1f - (1f - moved) * (1f - moved)
        ttySmall.textSize = cellH * 0.95f
        val row = cellH * 1.25f
        val fm = ttySmall.fontMetrics
        var k = 0
        var j = i - 1
        while (j >= 0 && k < TTY_RANKS.size) {
            val t = lines[j]
            j--
            if (t.isBlank()) continue
            val level = if (k == 0) TTY_RANKS[0] + (hot - TTY_RANKS[0]) * (1f - moved)
                else TTY_RANKS[k - 1] + (TTY_RANKS[k] - TTY_RANKS[k - 1]) * moved
            // Slides up one row as the new line comes in.
            val base = top - row * (k + 0.6f) + row * (1f - ease) - fm.descent
            if (base + fm.ascent < y0) break
            val shown = android.text.TextUtils.ellipsize(t, ttySmall, colW.toFloat(),
                android.text.TextUtils.TruncateAt.END).toString()
            ttySmall.color = colour(sheet, min(1f, level))
            canvas.drawText(shown, (width - ttySmall.measureText(shown)) / 2f, base, ttySmall)
            k++
        }
    }

    /** The screensaver's big line: the next line with words every SAVER_LINE_S seconds, round the song. */
    private fun saverLine(sheet: StageSheet, now: Long): Int {
        val words = sheet.lines.indices.filter { sheet.lines[it].isNotBlank() }
        if (words.isEmpty()) return sheet.index
        val step = ((now - pausedNs) / 1e9f / SAVER_LINE_S).toInt()
        val from = words.indexOfFirst { it >= max(0, sheet.index) }.coerceAtLeast(0)
        return words[(from + step) % words.size]
    }

    private fun drawMessage(canvas: Canvas, sheet: StageSheet, cellH: Float) {
        smallPaint.textSize = cellH * 1.1f
        smallPaint.color = colour(sheet, min(1f, 0.8f * sheet.gain))
        val l = layout(sheet.message, smallPaint, (width * 0.8f).toInt(), Layout.Alignment.ALIGN_CENTER)
        canvas.save()
        canvas.translate(width * 0.1f, (height - l.height) / 2f)
        l.draw(canvas)
        canvas.restore()
    }

    /** The song's name at the top, dim, and "II paused" on the far side when the player is paused. */
    private fun drawHead(canvas: Canvas, sheet: StageSheet, cellH: Float) {
        if (height < cellH * 8) return
        smallPaint.textSize = cellH * 0.8f
        val fm = smallPaint.fontMetrics
        val base = cellH * 0.5f - (fm.ascent + fm.descent) / 2f + cellH * 0.3f
        if (sheet.track.isNotEmpty()) {
            smallPaint.color = colour(sheet, 0.36f)
            val w = smallPaint.measureText(sheet.track)
            val x = when (sheet.align) {
                'c' -> (width - w) / 2f
                'r' -> width * 0.92f - w
                else -> width * 0.08f
            }
            canvas.drawText(sheet.track, x, base, smallPaint)
        }
        if (sheet.playing == 0) {
            val tag = "II paused"
            smallPaint.color = colour(sheet, 0.55f)
            val w = smallPaint.measureText(tag)
            val x = if (sheet.align == 'r') width * 0.08f else width * 0.92f - w
            canvas.drawText(tag, x, base, smallPaint)
        }
        if (sheet.kind == "list" && sheet.exact && sheet.duration > 0f) {
            val left = width * 0.08f
            val right = width * 0.92f
            val y = height - cellH * 1.2f
            val done = left + (right - left) * (sheet.position / sheet.duration).coerceIn(0f, 1f)
            barPaint.strokeWidth = max(2f, cellH * 0.12f)
            barPaint.color = colour(sheet, 0.18f)
            canvas.drawLine(left, y, right, y, barPaint)
            barPaint.color = colour(sheet, 0.55f)
            canvas.drawLine(left, y, done, y, barPaint)
        }
    }

    /** Three dots that fill in as the wait for the next line runs out. */
    private fun drawDots(canvas: Canvas, sheet: StageSheet, cx: Float, cy: Float, size: Float, fill: Float) {
        val r = size * 0.18f
        for (j in 0 until 3) {
            val lit = 0.30f + 0.70f * (if (fill * 3f > j + 0.5f) 1f else 0f)
            barPaint.color = colour(sheet, min(1f, lit * sheet.gain))
            canvas.drawCircle(cx + (j - 1) * size * 0.7f, cy, r, barPaint)
        }
    }

    /**
     * The layout with the paint stroked slightly bigger at low alpha: the chorus glow without a
     * shadow mask. ``setShadowLayer`` caches a mask per glyph, size and radius (a distinct
     * radius every frame the word pop is easing), tens of megabytes on the tablet; stroked
     * there is nothing cached, the letters just draw a second time underneath, wider and
     * fainter. Style, stroke and alpha go back as they were. Clipping and colour are the
     * caller's.
     */
    private fun drawHalo(canvas: Canvas, l: StaticLayout, hi: Int, glow: Float) {
        val paint = l.paint
        val style = paint.style
        val stroke = paint.strokeWidth
        val alpha = paint.alpha
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = paint.textSize * 0.12f * glow
        paint.color = hi
        paint.alpha = (100f * glow).toInt().coerceIn(0, 255)
        l.draw(canvas)
        paint.style = style
        paint.strokeWidth = stroke
        paint.alpha = alpha
    }

    /** Draw [l] at (x, y): low colour, then high colour clipped to the first [sung] clusters. */
    private fun drawSwept(canvas: Canvas, l: StaticLayout, text: String, x: Float, y: Float,
                          lo: Int, hi: Int, sungFrac: Float, glow: Float = 0f) {
        val paint = l.paint            // the layout keeps its own paint; colour it there
        canvas.save()
        canvas.translate(x, y)
        paint.color = lo
        l.draw(canvas)
        if (sungFrac > 0f && lo != hi) {
            val n = LyricOverlay.litClusters(text, sungFrac)
            val end = LyricOverlay.clusterEnd(text, n)
            paint.color = hi
            // What each lit pass covered: its left, right and bottom edge, per line.
            val reach = FloatArray(l.lineCount * 3)
            var lastLit = -1
            for (line in 0 until l.lineCount) {
                val start = l.getLineStart(line)
                val stop = l.getLineEnd(line)
                if (end <= start) break
                // Indian scripts draw marks above and below the line box (matras, bindu, the ु hook):
                // clipped to the box they stayed in the low colour however far the sweep got. The clip
                // reaches into the gap above (up to the line before, already lit, or the top) and half
                // a line below, where the next line's own marks rarely reach.
                val h = (l.getLineBottom(line) - l.getLineTop(line)).toFloat()
                val top = if (line == 0) -h else l.getLineTop(line).toFloat() - h * 0.25f
                val below = if (end >= stop && line < l.lineCount - 1 && end > l.getLineStart(line + 1)) 0.15f else 0.5f
                val bottom = l.getLineBottom(line).toFloat() + h * below
                var cl = 0f
                var cr = l.width.toFloat()
                if (end < stop) {
                    val at = l.getPrimaryHorizontal(end)
                    if (l.getParagraphDirection(line) == Layout.DIR_RIGHT_TO_LEFT) cl = at else cr = at
                }
                canvas.save()
                canvas.clipRect(cl, top, cr, bottom)
                // A chorus come back: the lit part glows, brighter each time (the sheet's
                // repeats), stroked underneath as [drawHalo].
                if (glow > 0f) drawHalo(canvas, l, hi, glow)
                l.draw(canvas)
                canvas.restore()
                reach[line * 3] = cl; reach[line * 3 + 1] = cr; reach[line * 3 + 2] = bottom
                lastLit = line
            }
            // A lit pass reaches into the next line's box (for marks below) and lit the top of that
            // line's own letters too: put its unsung letters back in the low colour, drawn alone so
            // the lit line's marks stay lit.
            paint.color = lo
            for (line in 0..lastLit) {
                val next = line + 1
                if (next >= l.lineCount || end >= l.getLineEnd(next)) continue
                val nTop = l.getLineTop(next).toFloat()
                val bottom = reach[line * 3 + 2]
                if (bottom <= nTop) continue
                var cl = reach[line * 3]
                var cr = reach[line * 3 + 1]
                if (end > l.getLineStart(next)) {
                    val at = l.getPrimaryHorizontal(end)
                    if (l.getParagraphDirection(next) == Layout.DIR_RIGHT_TO_LEFT) cr = min(cr, at) else cl = max(cl, at)
                }
                if (cr <= cl) continue
                canvas.save()
                canvas.clipRect(cl, nTop, cr, bottom)
                drawLineAlone(canvas, l, next)
                canvas.restore()
            }
        } else if (glow > 0f && lo == hi) {
            drawHalo(canvas, l, hi, glow)
            l.draw(canvas)
        }
        canvas.restore()
    }

    /** How much a line glows for coming back: none the first time, more each time, capped. */
    private fun chorus(sheet: StageSheet, i: Int): Float =
        (sheet.repeats.getOrElse(i) { 0 } * 0.45f).coerceAtMost(1f)

    /**
     * The word the sweep has just reached hops up a little and burns brighter, then settles: drawn
     * again over the swept line, clipped to that word. Lines without spaces (Japanese, Chinese) pop
     * a character at a time.
     */
    private fun drawPop(canvas: Canvas, l: StaticLayout, text: String, x: Float, y: Float, hi: Int,
                        sungFrac: Float, key: String, now: Long) {
        if (sungFrac <= 0f || sungFrac >= 1f || text.isEmpty()) return
        val n = LyricOverlay.litClusters(text, sungFrac)
        val end = LyricOverlay.clusterEnd(text, n).coerceIn(0, text.length)
        val at = (end - 1).coerceAtLeast(0)
        val start: Int
        val stop: Int
        if (text.contains(' ')) {
            start = text.lastIndexOf(' ', at).let { if (it < 0) 0 else it + 1 }
            stop = text.indexOf(' ', at).let { if (it < 0) text.length else it }
        } else {
            start = LyricOverlay.clusterEnd(text, max(0, n - 1))
            stop = end
        }
        if (stop <= start) return
        val k = "$key|$start"
        if (k != popKey) { popKey = k; popNs = now }
        val t = ((now - popNs) / 1e9f / POP_S).coerceIn(0f, 1f)
        if (t >= 1f) return
        val pop = (1f - t) * (1f - t)
        val line = l.getLineForOffset(start)
        val ls = l.getLineStart(line)
        val le = l.getLineEnd(line)
        val end2 = min(stop, le)
        if (end2 <= start) return
        val h = (l.getLineBottom(line) - l.getLineTop(line)).toFloat()
        val a = l.getPrimaryHorizontal(start)
        val b = if (l.getLineForOffset(stop) == line) l.getPrimaryHorizontal(stop) else l.getLineRight(line)
        val left = min(a, b)
        val right = max(a, b)
        val rtl = l.getParagraphDirection(line) == Layout.DIR_RIGHT_TO_LEFT
        val jump = if (EngineManager.wordPop == "jump") pop * h * 0.12f else 0f
        val paint = l.paint
        // The word alone, as one run shaped in its line: no neighbour is drawn again. Its glow stops
        // halfway into the spaces either side and at the line's own box, so no other letter lights.
        val pad = if (text.contains(' ')) paint.measureText(" ") * 0.5f else 2f
        val top = l.getLineTop(line) - (if (line == 0) h * 0.3f else h * 0.1f) - jump
        val bottom = l.getLineBottom(line) + (if (line == l.lineCount - 1) h * 0.3f else h * 0.05f)
        canvas.save()
        canvas.translate(x, y)
        canvas.clipRect(left - pad, top, right + pad, bottom)
        canvas.translate(0f, -jump)
        paint.color = hi
        // The word's glow without a shadow mask (cached per radius, and the pop eases through
        // twenty): the word again, slightly larger and faint, then the word itself. One short
        // run, so scaling about its middle is safe.
        val cx = (left + right) / 2f
        val baseline = l.getLineBaseline(line).toFloat()
        canvas.save()
        canvas.scale(1.06f, 1.06f, cx, baseline)
        paint.alpha = (140f * pop).toInt().coerceIn(0, 255)
        canvas.drawTextRun(l.text, start, end2, ls, le, left, baseline, rtl, paint)
        canvas.restore()
        paint.alpha = 255
        canvas.drawTextRun(l.text, start, end2, ls, le, left, baseline, rtl, paint)
        canvas.restore()
    }

    /** The reading under a native line, in small dim type, as wide as the line's column. */
    private fun readingLayout(text: String, width: Int, size: Float, align: Layout.Alignment): StaticLayout? {
        if (text.isBlank()) return null
        val own = TextPaint(readPaint).apply { textSize = size }
        return layout(text, own, width, align)
    }

    private fun drawList(canvas: Canvas, sheet: StageSheet, gridH: Float, cellW: Float, dt: Float,
                         saver: Float = -1f): Boolean {
        val lines = sheet.lines
        if (lines.isEmpty()) return false
        // The "lyric size" setting scales the words, their readings and the room between lines;
        // the margins top and bottom stay the grid's.
        val cellH = gridH * EngineManager.lyricScale
        val colW = min(width - 6f * cellW, 72f * cellW).coerceAtLeast(width * 0.5f)
        val left = (width - colW) / 2f
        listPaint.textSize = cellH * 0.95f
        val key = "S|${sheet.id}|${colW.toInt()}|${listPaint.textSize}|${sheet.align}|${sheet.roman.size}"
        if (key != cacheKey) {
            cacheKey = key
            val a = alignment(sheet.align)
            layouts = lines.map { layout(it, listPaint, colW.toInt(), a) }
            readings = lines.indices.map { readingLayout(sheet.roman.getOrElse(it) { "" }, colW.toInt(), cellH * 0.55f, a) }
            disp = Float.NaN
        }
        val gap = cellH
        val off = FloatArray(layouts.size + 1)
        for (i in layouts.indices) {
            val under = readings.getOrNull(i)?.height?.toFloat() ?: 0f
            off[i + 1] = off[i] + max(cellH, layouts[i].height.toFloat()) + under + gap
        }

        // Paused a while: the list drifts down the song on its own and wraps round (saver >= 0).
        val target = when {
            saver >= 0f -> (sheet.index.coerceAtLeast(0) + saver) % layouts.size
            sheet.index < 0 -> -0.5f
            else -> min(sheet.index, layouts.size - 1).toFloat()
        }
        if (disp.isNaN() || abs(disp - target) > 6f) disp = target
        else disp += (target - disp) * (1f - exp(-dt / SCROLL_TAU_S))
        val moving = abs(target - disp) > 0.002f
        if (!moving) disp = target

        val k = floor(max(disp, 0f)).toInt().coerceAtMost(layouts.size - 1)
        val span = off[k + 1] - off[k]
        val at = if (disp >= 0f) off[k] + (disp - k) * span else disp * span
        val anchor = height * ANCHOR
        val first = gridH * 1.6f
        val last = height - gridH * 2.2f
        val hi = colour(sheet, min(1f, sheet.gain))
        val lo = colour(sheet, min(1f, 0.40f * sheet.gain))
        for (i in layouts.indices) {
            val l = layouts[i]
            val y = anchor + off[i] - at
            val h = max(cellH, l.height.toFloat())
            if (y + h < first || y > last) continue
            val current = i == sheet.index
            if (lines[i].isBlank()) {
                if (current) drawDots(canvas, sheet, left + dotX(sheet.align, colW, cellH), y + cellH / 2f, cellH, sheet.progress)
                continue
            }
            val d = abs(i - disp)
            val edge = 1f - 0.35f * max(0f, max((first + 2 * cellH - y) / cellH, (y + h - (last - 2 * cellH)) / cellH))
            val base = max(0.20f, 1f - 0.6f * d) * (if (i < disp) 0.85f else 1f) * max(0.2f, edge)
            val live = current && saver < 0f
            if (live) {
                // The kick: the line being sung swells a touch about its middle, and settles.
                canvas.save()
                val s = 1f + KICK_SWELL * sheet.kick
                canvas.scale(s, s, left + colW / 2f, y + l.height / 2f)
            }
            when {
                live && sheet.synced -> {
                    drawSwept(canvas, l, lines[i], left, y, lo, hi, sheet.progress, chorus(sheet, i))
                    if (EngineManager.wordPop != "off") drawPop(canvas, l, lines[i], left, y, hi, sheet.progress, "${sheet.id}|$i", System.nanoTime())
                }
                live -> drawSwept(canvas, l, lines[i], left, y, hi, hi, 0f, chorus(sheet, i))
                else -> {
                    val c = colour(sheet, min(1f, base * (if (saver >= 0f) 0.75f else 0.55f)))
                    drawSwept(canvas, l, lines[i], left, y, c, c, 0f)
                }
            }
            if (live) canvas.restore()
            readings.getOrNull(i)?.let { r ->
                val rp = r.paint
                rp.color = colour(sheet, min(1f, (if (live) 0.55f else base * 0.35f) * sheet.gain))
                canvas.save()
                canvas.translate(left, y + l.height.toFloat())
                r.draw(canvas)
                canvas.restore()
            }
        }
        if (sheet.index < 0 && sheet.lead > 0f) {
            drawDots(canvas, sheet, left + dotX(sheet.align, colW, cellH), anchor - 2 * cellH, cellH,
                (sheet.position / sheet.lead).coerceIn(0f, 1f))
        }
        return moving
    }

    private fun dotX(align: Char, colW: Float, cellH: Float): Float = when (align) {
        'c' -> colW / 2f
        'r' -> colW - cellH * 1.4f
        else -> cellH * 1.4f
    }

    /** The big line: as large as fits in up to three rows and 70% of the height. */
    private fun bigLayout(text: String, align: Char): StaticLayout {
        val w = (width * 0.92f).toInt()
        var lo = 8f
        var hiSize = height * 0.32f
        repeat(10) {
            val mid = (lo + hiSize) / 2f
            bigPaint.textSize = mid
            val l = layout(text, bigPaint, w, alignment(align))
            val fits = l.lineCount <= 3 && l.height <= height * 0.7f && widest(l) <= w
            if (fits) lo = mid else hiSize = mid
        }
        // Its own paint: a layout reads its paint at every draw, and the next line resizes bigPaint
        // while this one may still be rising out.
        val own = TextPaint(bigPaint).apply { textSize = lo }
        return layout(text, own, w, alignment(align))
    }

    private fun widest(l: StaticLayout): Float {
        var m = 0f
        for (i in 0 until l.lineCount) m = max(m, l.getLineWidth(i))
        return m
    }

    private fun drawLine(canvas: Canvas, sheet: StageSheet, cellH: Float, now: Long): Boolean {
        val lines = sheet.lines
        val text = lines.getOrNull(sheet.index) ?: ""
        val key = "L|${sheet.id}|${sheet.index}|$width|$height|${sheet.align}"
        val fresh = sheet.index != lineIndex || sheet.id != lineId
        if (key != cacheKey) {
            if (fresh && cacheKey.startsWith("L|") && layouts.isNotEmpty() && lineIndex != Int.MIN_VALUE) {
                leaving = layouts[0]
                leavingTop = (height - layouts[0].height) / 2f
            }
            cacheKey = key
            layouts = if (text.isBlank()) emptyList() else listOf(bigLayout(text, sheet.align))
            if (fresh) {
                lineBornNs = if (lineIndex == Int.MIN_VALUE) now - (RISE_S * 1e9).toLong() else now
                lineIndex = sheet.index
                lineId = sheet.id
            }
        }
        val age = (now - lineBornNs) / 1e9f
        val e = easeOut((age / RISE_S).coerceIn(0f, 1f))
        val rise = height * 0.06f
        val gain = sheet.gain * (if (sheet.playing == 0) 0.55f else 1f)
        // The old line rises out and fades.
        leaving?.let { old ->
            if (e >= 1f) leaving = null else {
                val c = colour(sheet, min(1f, 0.40f * gain * (1f - e)))
                drawSwept(canvas, old, "", (width - old.width) / 2f, leavingTop - rise * e, c, c, 0f)
            }
        }
        val l = layouts.firstOrNull()
        if (l == null) {
            val fill = if (sheet.index < 0) (if (sheet.lead > 0f) sheet.position / sheet.lead else 1f) else sheet.progress
            drawDots(canvas, sheet, width / 2f, height / 2f, cellH * 1.4f, fill.coerceIn(0f, 1f))
            return e < 1f
        }
        val seen = 0.25f + 0.75f * e
        val hi = colour(sheet, min(1f, gain * seen))
        val lo = colour(sheet, min(1f, 0.40f * gain * seen))
        val reading = sheet.roman.getOrElse(sheet.index) { "" }
        val under = if (reading.isBlank()) null
            else readingLayout(reading, (width * 0.92f).toInt(), max(cellH * 0.7f, l.paint.textSize * 0.26f), alignment(sheet.align))
        val block = l.height + (under?.height ?: 0)
        val top = (height - block) / 2f + rise * (1f - e)
        val x = (width - l.width) / 2f
        canvas.save()
        val s = 1f + KICK_SWELL * 0.7f * sheet.kick
        canvas.scale(s, s, width / 2f, top + l.height / 2f)
        if (sheet.synced) {
            drawSwept(canvas, l, text, x, top, lo, hi, sheet.progress, chorus(sheet, sheet.index))
            if (EngineManager.wordPop != "off") drawPop(canvas, l, text, x, top, hi, sheet.progress, "${sheet.id}|${sheet.index}", now)
        } else {
            drawSwept(canvas, l, text, x, top, hi, hi, 0f, chorus(sheet, sheet.index))
        }
        canvas.restore()
        under?.let { r ->
            r.paint.color = colour(sheet, min(1f, 0.5f * gain * seen))
            canvas.save()
            canvas.translate((width - r.width) / 2f, top + l.height + l.paint.textSize * 0.1f)
            r.draw(canvas)
            canvas.restore()
        }
        return e < 1f
    }

    private fun easeOut(t: Float): Float = 1f - (1f - t) * (1f - t) * (1f - t)

    companion object {
        /** The desktop Lyrics mode's scroll ease (modes/lyrics.py _SCROLL_TAU). */
        private const val SCROLL_TAU_S = 0.16f
        /** Where the line being sung sits, down the screen (modes/lyrics.py _ANCHOR). */
        private const val ANCHOR = 0.40f
        /** How long a new big line takes to rise in, and the old one to rise out. */
        private const val RISE_S = 0.28f
        /** How long a word's pop takes to settle once the sweep reaches it. */
        private const val POP_S = 0.32f
        /** How far a kick swells the line being sung (a share of its size). */
        private const val KICK_SWELL = 0.035f
        /** Paused this long, the words start drifting on their own (the screensaver). */
        private const val SAVER_AFTER_S = 4f
        /** The drifting list's pace, in lines a second, and the big line's turn. */
        private const val SAVER_LINES_PER_S = 0.22f
        private const val SAVER_LINE_S = 4f
        /** TTY: the lines sung before, newest first, each a step dimmer (modes/tty.py _RANKS). */
        private val TTY_RANKS = floatArrayOf(0.34f, 0.25f, 0.17f)
        /** TTY: how long the lines above take to step down when a line ends (modes/tty.py _SHIFT_S). */
        private const val TTY_SHIFT_S = 0.4f
    }
}
