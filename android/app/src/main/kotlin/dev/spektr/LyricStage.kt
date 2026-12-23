package dev.spektr

import android.graphics.text.LineBreaker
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

/** One frame of the words, as the engine sent it (spektr_android.Engine.lyric_stage). */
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
    /** TTY: the words' band between the terminal's prompt and its foot, top and bottom as shares of the height; null for the other kinds. */
    val band: FloatArray? = null,
    /** The line the list moves to: the next one a moment before it is sung, else [index]. */
    val scroll: Int = index,
) {
    /** The same sheet with another line as the one being sung, untimed: the paused screensaver. */
    fun showing(i: Int): StageSheet = StageSheet(kind, id, message, track, i, 0f, false, exact, playing,
        position, duration, lead, align, gain, levels, lines, 0f, repeats, roman, band)

    companion object {
        private const val FIELD = '\u001f'
        private const val RECORD = '\u001e'

        /** The sheet in [text]; its lines from [prev] when the engine sent "=" (same id). */
        fun parse(text: String, prev: StageSheet?): StageSheet? {
            val v4 = text.startsWith("s4")
            val v3 = v4 || text.startsWith("s3")
            val v2 = v3 || text.startsWith("s2")
            val n = if (v4) 22 else if (v3) 21 else if (v2) 20 else 17
            val f = text.split(FIELD, limit = n)
            if (f.size < n || f[0] !in setOf("s1", "s2", "s3", "s4")) return null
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
                scroll = (if (v4) f[20].toIntOrNull() else null) ?: f[5].toIntOrNull() ?: -1,
            )
        }
    }
}

/** One line of [l] drawn alone, none of its neighbours' marks: the visible text as one run, in the layout's paint. */
internal fun drawLineAlone(canvas: Canvas, l: StaticLayout, line: Int) {
    val s = l.getLineStart(line)
    val e = l.getLineVisibleEnd(line)
    if (e <= s) return
    val rtl = l.getParagraphDirection(line) == Layout.DIR_RIGHT_TO_LEFT
    val edge = l.getPrimaryHorizontal(s)
    val x = if (rtl) edge - l.paint.getRunAdvance(l.text, s, e, s, e, true, e) else edge
    canvas.drawTextRun(l.text, s, e, s, e, x, l.getLineBaseline(line).toFloat(), rtl, l.paint)
}

/** Lyrics and Lyric Line drawn as real text, not grid cells. */
class LyricStage(context: Context) : View(context) {
    /** The theme's ramp, which the engine's colour indices point into. */
    var ramp: IntArray = IntArray(0)

    /** The colour of a message (no song, no lyrics, capture off): the theme's accent, bright enough to read. */
    var quiet: Int = 0xFFFFFFFF.toInt()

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
    private val ttyBig = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD) }
    private val ttySmall = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Typeface.MONOSPACE }
    private val cursorPaint = Paint()

    private var faceKey = "\u0000"

    private fun useFaces(kind: String) {
        val family = EngineManager.stageFaceKey(EngineManager.mode)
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
        cacheKey = ""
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
            EngineManager.stageInvalidate = redraw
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
            .setBreakStrategy(LineBreaker.BREAK_STRATEGY_BALANCED)
            .build()

    override fun onDraw(canvas: Canvas) {
        val sheet = EngineManager.stage ?: return
        if (ramp.isEmpty() || width <= 0 || height <= 0) return
        val now = System.nanoTime()
        val dt = if (lastNs == 0L) 0f else ((now - lastNs) / 1e9f).coerceIn(0f, 0.1f)
        lastNs = now
        val bright = CaptureController.brightness(now)
        // A message is there to be read: the home screen dims the picture, not the words that say what to do.
        val shown = if (sheet.message.isNotEmpty() && sheet.kind != "tty") CaptureController.messageBrightness(now) else bright
        if (alpha != shown) alpha = shown
        val fading = bright != CaptureController.brightness(now + 16_000_000L)
        val cellH = height / EngineManager.autoRows.coerceAtLeast(1).toFloat()
        val cellW = cellH / 2f
        var moving = false
        useFaces(sheet.kind)
        if (sheet.playing == 0) { if (pausedNs == 0L) pausedNs = now } else { pausedNs = 0L; drift = 0f }
        val resting = pausedNs != 0L && (now - pausedNs) / 1e9f >= SAVER_AFTER_S && sheet.lines.isNotEmpty()
        if (sheet.kind == "tty") {
            if (sheet.message.isEmpty()) drawTty(canvas, sheet, cellH, now)
            postInvalidateOnAnimation()
            return
        }
        if (sheet.message.isNotEmpty()) {
            drawMessage(canvas, sheet, cellH)
        } else if (sheet.kind == "line") {
            val shown = if (resting) sheet.showing(saverLine(sheet, now)) else sheet
            moving = drawLine(canvas, shown, cellH * EngineManager.lyricScale, now)
        } else {
            if (resting) drift += dt * SAVER_LINES_PER_S
            moving = drawList(canvas, sheet, cellH, cellW, dt, if (resting) drift else -1f)
        }
        drawHead(canvas, sheet, cellH)
        postInvalidateOnAnimation()
    }

    /** TTY's words in the band between the prompt and the foot: the line being sung typed out big in monospace, letter by letter as it is sung, a block cursor after the last letter; the three lines sung before it above, one row each, each older one dimmer. */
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

        val clusters = LyricOverlay.clusterCount(text)
        val n = if (!sheet.synced || text.isBlank()) clusters
            else LyricOverlay.litClusters(text, sheet.progress)
        val end = LyricOverlay.clusterEnd(text, n).coerceIn(0, text.length)
        val typing = sheet.synced && sheet.progress > 0f && sheet.progress < 1f
        val blink = ((now / 1_000_000_000.0) * 2.2).toInt() % 2 == 0
        if (sheet.playing != 0 && (typing || blink)) {
            val line = if (end == 0) 0 else l.getLineForOffset(end - 1)
            val x = when {
                end == 0 -> if (text.isBlank()) width / 2f - left else l.getLineLeft(0)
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
        smallPaint.color = quiet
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
            // Not with the beat: a swell on a dot this small and dim is a blink.
            barPaint.color = colour(sheet, if (fill * 3f > j + 0.5f) 1f else DOT_WAIT)
            canvas.drawCircle(cx + (j - 1) * size * 0.7f, cy, r, barPaint)
        }
    }

    /** The layout with the paint stroked slightly bigger at low alpha: the chorus glow without a
     *  shadow mask. Each line's glow stays inside that line's own box, so it never reaches the
     *  words above or below (2026-12-09: it leaked into the lines under it). The stroke was
     *  12 % of the letter size; 6 % now. */
    private fun drawHalo(canvas: Canvas, l: StaticLayout, hi: Int, glow: Float) {
        val paint = l.paint
        val style = paint.style
        val stroke = paint.strokeWidth
        val alpha = paint.alpha
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = paint.textSize * 0.06f * glow
        paint.color = hi
        paint.alpha = (90f * glow).toInt().coerceIn(0, 255)
        for (line in 0 until l.lineCount) {
            canvas.save()
            canvas.clipRect(0f, l.getLineTop(line).toFloat(), l.width.toFloat(), l.getLineBottom(line).toFloat())
            drawLineAlone(canvas, l, line)
            canvas.restore()
        }
        paint.style = style
        paint.strokeWidth = stroke
        paint.alpha = alpha
    }

    /** Draw [l] at (x, y): low colour, then high colour clipped to the first [sung] clusters. */
    private fun drawSwept(canvas: Canvas, l: StaticLayout, text: String, x: Float, y: Float,
                          lo: Int, hi: Int, sungFrac: Float, glow: Float = 0f,
                          holes: List<android.graphics.RectF>? = null) {
        val paint = l.paint
        canvas.save()
        canvas.translate(x, y)
        holes?.forEach { canvas.clipOutRect(it) }
        paint.color = lo
        l.draw(canvas)
        if (sungFrac > 0f && lo != hi) {
            val n = LyricOverlay.litClusters(text, sungFrac)
            val end = LyricOverlay.clusterEnd(text, n)
            paint.color = hi
            val reach = FloatArray(l.lineCount * 3)
            var lastLit = -1
            for (line in 0 until l.lineCount) {
                val start = l.getLineStart(line)
                val stop = l.getLineEnd(line)
                if (end <= start) break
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
                if (glow > 0f) drawHalo(canvas, l, hi, glow)
                l.draw(canvas)
                canvas.restore()
                reach[line * 3] = cl; reach[line * 3 + 1] = cr; reach[line * 3 + 2] = bottom
                lastLit = line
            }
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

    /** How far a kick swells the line being sung: only under word pop "jump"; "glow" and "off" keep the words still. */
    private fun kickSwell(): Float = if (EngineManager.wordPop == "jump") KICK_SWELL else 0f

    /** One layout line's share of a popping span: its line, its chars, its left and right edges. */
    private class PopPiece(val line: Int, val start: Int, val stop: Int, val left: Float, val right: Float)

    /** What pops now: the pieces of the word the sweep has reached (the whole line under the "line" sweep) and how far the pop has run, 0 to 1; null when nothing pops. */
    private fun popNow(l: StaticLayout, text: String, sungFrac: Float, key: String, now: Long): Pair<List<PopPiece>, Float>? {
        if (EngineManager.wordPop == "off" || sungFrac <= 0f || text.isEmpty()) return null
        val start: Int
        val stop: Int
        if (EngineManager.lyricSweep == "line") {
            start = 0
            stop = text.length
        } else {
            val n = LyricOverlay.litClusters(text, sungFrac)
            val end = LyricOverlay.clusterEnd(text, n).coerceIn(0, text.length)
            val at = (end - 1).coerceAtLeast(0)
            if (text.contains(' ')) {
                start = text.lastIndexOf(' ', at).let { if (it < 0) 0 else it + 1 }
                stop = text.indexOf(' ', at).let { if (it < 0) text.length else it }
            } else {
                start = LyricOverlay.clusterEnd(text, max(0, n - 1))
                stop = end
            }
        }
        if (stop <= start) return null
        val k = "$key|$start"
        if (k != popKey) { popKey = k; popNs = now }
        val t = ((now - popNs) / 1e9f / POP_S).coerceIn(0f, 1f)
        if (t >= 1f) return null
        val pieces = ArrayList<PopPiece>()
        for (line in l.getLineForOffset(start)..l.getLineForOffset(max(start, stop - 1))) {
            val s = max(start, l.getLineStart(line))
            val e = min(stop, l.getLineEnd(line))
            if (e <= s) continue
            val rtl = l.getParagraphDirection(line) == Layout.DIR_RIGHT_TO_LEFT
            val a = l.getPrimaryHorizontal(s)
            val b = if (e < l.getLineEnd(line) || line == l.lineCount - 1) l.getPrimaryHorizontal(e)
                else if (rtl) l.getLineLeft(line) else l.getLineRight(line)
            pieces.add(PopPiece(line, s, e, min(a, b), max(a, b)))
        }
        return if (pieces.isEmpty()) null else pieces to t
    }

    /** Where the popping word sits on the swept line, padded: drawSwept leaves these holes so the word is drawn once, by drawSweptPop, not twice. */
    private fun popHoles(l: StaticLayout, text: String, pieces: List<PopPiece>): List<android.graphics.RectF> {
        val pad = if (text.contains(' ')) l.paint.measureText(" ") * 0.5f else 2f
        return pieces.map { p ->
            val h = (l.getLineBottom(p.line) - l.getLineTop(p.line)).toFloat()
            android.graphics.RectF(p.left - pad, l.getLineTop(p.line) - (if (p.line == 0) h * 0.5f else h * 0.1f),
                p.right + pad, l.getLineBottom(p.line) + (if (p.line == l.lineCount - 1) h * 0.5f else h * 0.05f))
        }
    }

    /** The swept line with its word pop: the word the sweep has just reached hops up a little ("jump") and burns brighter, then settles. It is cut out of the line and drawn on its own, sung part lit and the rest dim, so it never shows twice. */
    private fun drawSweptPop(canvas: Canvas, l: StaticLayout, text: String, x: Float, y: Float, lo: Int, hi: Int,
                             sungFrac: Float, glow: Float, key: String, now: Long) {
        val pop = popNow(l, text, sungFrac, key, now)
        if (pop == null) {
            drawSwept(canvas, l, text, x, y, lo, hi, sungFrac, glow)
            return
        }
        val (pieces, t) = pop
        val holes = popHoles(l, text, pieces)
        drawSwept(canvas, l, text, x, y, lo, hi, sungFrac, glow, holes)
        val ease = (1f - t) * (1f - t)
        val end = if (sungFrac >= 1f) text.length
            else LyricOverlay.clusterEnd(text, LyricOverlay.litClusters(text, sungFrac)).coerceIn(0, text.length)
        val paint = l.paint
        canvas.save()
        canvas.translate(x, y)
        for ((i, p) in pieces.withIndex()) {
            val hole = holes[i]
            val h = (l.getLineBottom(p.line) - l.getLineTop(p.line)).toFloat()
            val jump = if (EngineManager.wordPop == "jump") ease * h * 0.12f else 0f
            val ls = l.getLineStart(p.line)
            val le = l.getLineEnd(p.line)
            val rtl = l.getParagraphDirection(p.line) == Layout.DIR_RIGHT_TO_LEFT
            val baseline = l.getLineBaseline(p.line).toFloat() - jump
            val top = hole.top - jump
            fun clipSung() {
                if (end >= p.stop) return
                val at = l.getPrimaryHorizontal(end)
                if (rtl) canvas.clipRect(at, top, hole.right, hole.bottom) else canvas.clipRect(hole.left, top, at, hole.bottom)
            }
            canvas.save()
            canvas.clipRect(hole.left, top, hole.right, hole.bottom)
            if (end > p.start) {
                // The glow: the sung part again, a little bigger and see-through, fading as the pop settles.
                canvas.save()
                clipSung()
                canvas.scale(1.03f, 1.03f, (p.left + p.right) / 2f, baseline)   // 1.06 spilled (2026-12-09)
                paint.color = hi
                paint.alpha = (140f * ease).toInt().coerceIn(0, 255)
                canvas.drawTextRun(l.text, p.start, p.stop, ls, le, p.left, baseline, rtl, paint)
                canvas.restore()
            }
            paint.color = lo
            canvas.drawTextRun(l.text, p.start, p.stop, ls, le, p.left, baseline, rtl, paint)
            if (end > p.start) {
                canvas.save()
                clipSung()
                paint.color = hi
                canvas.drawTextRun(l.text, p.start, p.stop, ls, le, p.left, baseline, rtl, paint)
                canvas.restore()
            }
            canvas.restore()
        }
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

        val target = when {
            saver >= 0f -> (sheet.index.coerceAtLeast(0) + saver) % layouts.size
            sheet.scroll < 0 -> -0.5f
            else -> min(sheet.scroll, layouts.size - 1).toFloat()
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
            var base = max(0.20f, 1f - 0.6f * d) * (if (i < disp) 0.85f else 1f) * max(0.2f, edge)
            // Never brighter waiting than when its turn starts: it dimmed as its first word lit.
            if (sheet.synced && saver < 0f && i > sheet.index) base = min(base, 0.40f * sheet.gain / 0.55f)
            val live = current && saver < 0f
            if (live) {
                canvas.save()
                val s = 1f + kickSwell() * sheet.kick
                canvas.scale(s, s, left + colW / 2f, y + l.height / 2f)
            }
            when {
                live && sheet.synced -> {
                    drawSweptPop(canvas, l, lines[i], left, y, lo, hi, sheet.progress, chorus(sheet, i), "${sheet.id}|$i", System.nanoTime())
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

    /** The big line: as large as fits in up to three rows and 70% of the height. Lyric size
     *  (1x-2x) raises that ceiling: a cap of 0.32 to 0.64 of the height, one more row and up to
     *  92% of the height at 2x, so short lines and long lines both grow. Normal is unchanged. */
    private fun bigLayout(text: String, align: Char, scale: Float): StaticLayout {
        val w = (width * 0.92f).toInt()
        val rows = 3 + Math.round(scale - 1f)
        val room = height * min(0.92f, 0.7f + 0.22f * (scale - 1f))
        var lo = 8f
        var hiSize = height * 0.32f * scale
        repeat(10) {
            val mid = (lo + hiSize) / 2f
            bigPaint.textSize = mid
            val l = layout(text, bigPaint, w, alignment(align))
            val fits = l.lineCount <= rows && l.height <= room && widest(l) <= w
            if (fits) lo = mid else hiSize = mid
        }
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
        val scale = EngineManager.lyricScale
        val key = "L|${sheet.id}|${sheet.index}|$width|$height|${sheet.align}|$scale"
        val fresh = sheet.index != lineIndex || sheet.id != lineId
        if (key != cacheKey) {
            if (fresh && cacheKey.startsWith("L|") && layouts.isNotEmpty() && lineIndex != Int.MIN_VALUE) {
                leaving = layouts[0]
                leavingTop = (height - layouts[0].height) / 2f
            }
            cacheKey = key
            layouts = if (text.isBlank()) emptyList() else listOf(bigLayout(text, sheet.align, scale))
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
        val s = 1f + kickSwell() * 0.7f * sheet.kick
        canvas.scale(s, s, width / 2f, top + l.height / 2f)
        if (sheet.synced) {
            drawSweptPop(canvas, l, text, x, top, lo, hi, sheet.progress, chorus(sheet, sheet.index), "${sheet.id}|${sheet.index}", now)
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
        /** A break's dot that has not filled yet (Python: modes.lyrics.DOT_WAIT). */
        private const val DOT_WAIT = 0.36f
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
