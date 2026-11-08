package dev.spektr

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Typeface
import android.view.View

/**
 * Lyric lines in their own script, drawn over the grid with real shaping.
 *
 * The grid holds one code point a cell. Many of the world's scripts do not fit: a conjunct is three
 * code points drawn as one shape, a vowel sign typed after its consonant is drawn before it, Arabic
 * letters join and run right to left. So the engine writes the Indian scripts in Latin letters and
 * refuses the rest, unless the lyric script is "native": then the Lyrics mode leaves those cells
 * empty and hands each line over as text ([EngineManager.overlayText], encoded
 * by spektr_android.Engine.overlay). This view lays each line on its cells with the platform's
 * text stack, which shapes Malayalam, Arabic, Thai, Khmer, Devanagari and the rest through the
 * system's Noto fonts, right to left where the script is.
 *
 * The karaoke sweep is a clip, not a colour per character: the whole line in the low colour, then
 * again in the high colour clipped at the end of the last sung cluster. A colour change inside a
 * conjunct would break its shaping; a clip leaves the shapes whole. The sweep moves a whole cluster
 * at a time, and clusters are cut by the same rule as the engine's (lyrictext.clusters), so the
 * count it sends lands on the same letter here.
 */
class LyricOverlay(context: Context) : View(context) {
    /** The theme's ramp, which the engine's colour indices point into. */
    var ramp: IntArray = IntArray(0)

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Typeface.create("sans-serif", Typeface.NORMAL)
    }

    private val redraw: () -> Unit = { postInvalidateOnAnimation() }

    init {
        setWillNotDraw(false)
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        EngineManager.overlayInvalidate = redraw
    }

    override fun onDetachedFromWindow() {
        if (EngineManager.overlayInvalidate === redraw) EngineManager.overlayInvalidate = null
        super.onDetachedFromWindow()
    }

    override fun onDraw(canvas: Canvas) {
        val text = EngineManager.overlayText
        val cw = EngineManager.cellW
        val ch = EngineManager.cellH
        if (text.isEmpty() || cw <= 0f || ch <= 0f || ramp.isEmpty()) return
        for (record in text.split(RECORD)) {
            val f = record.split(FIELD, limit = 9)
            if (f.size < 8) continue
            val row = f[0].toIntOrNull() ?: continue
            val col = f[1].toIntOrNull() ?: continue
            val cells = f[2].toIntOrNull() ?: continue
            val lo = f[3].toIntOrNull() ?: continue
            val hi = f[4].toIntOrNull() ?: continue
            // The engine's count of lit clusters, snapped here on the text drawn (the sweep setting).
            val sung = (f[5].toIntOrNull() ?: 0).let { k ->
                if (k <= 0 || EngineManager.lyricSweep == "smooth") k
                else litClusters(f[7], k.toFloat() / clusterCount(f[7]).coerceAtLeast(1))
            }
            val align = f[6].firstOrNull() ?: 'l'
            // Field 8 is the line itself; a 9th number after it is a height in rows: a big block.
            val line = f[7]
            val rows = f.getOrNull(8)?.toIntOrNull() ?: 1
            if (line.isEmpty()) continue
            if (rows > 1) drawBlock(canvas, line, col * cw, row * ch, cells * cw, rows * ch, lo, hi, sung)
            else drawLine(canvas, line, col * cw, row * ch, cells * cw, ch, lo, hi, sung, align)
        }
    }

    // Bootleg's native line: one big block, laid out once per line and size.
    private var blockKey = ""
    private var block: android.text.StaticLayout? = null

    /** The font for a big block: the one picked for the mode on screen, else the song's language's. */
    private fun blockFace(): Typeface {
        val picked = EngineManager.stageFonts[EngineManager.mode].orEmpty()
        if (picked.isNotEmpty()) return EngineManager.typefaceFor(context, picked, Typeface.BOLD)
        val file = HERO_NAMES[EngineManager.songLanguage]?.second
        return if (file != null) EngineManager.typefaceFor(context, "asset:$file", Typeface.BOLD)
        else Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
    }

    /**
     * A line in its own script as large as fits [w] x [h] in up to three rows, centred, the first
     * [sung] clusters in [hi] and the rest in [lo] (a clip per row, reaching past the row's box for
     * the marks above and below, as LyricStage does).
     */
    private fun drawBlock(canvas: Canvas, text: String, left: Float, top: Float, w: Float, h: Float,
                          lo: Int, hi: Int, sung: Int) {
        val face = blockFace()
        val key = "$text|${w.toInt()}|${h.toInt()}|${face.hashCode()}"
        if (key != blockKey) {
            blockKey = key
            val tp = android.text.TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = face }
            var small = 8f
            var big = h
            var best: android.text.StaticLayout? = null
            repeat(10) {
                val mid = (small + big) / 2f
                tp.textSize = mid
                val l = android.text.StaticLayout.Builder.obtain(text, 0, text.length, tp, w.toInt().coerceAtLeast(1))
                    .setAlignment(android.text.Layout.Alignment.ALIGN_CENTER).setIncludePad(false).build()
                var widest = 0f
                for (i in 0 until l.lineCount) widest = maxOf(widest, l.getLineWidth(i))
                if (l.lineCount <= 3 && l.height <= h * 0.92f && widest <= w) { small = mid; best = l } else big = mid
            }
            tp.textSize = small
            block = best ?: android.text.StaticLayout.Builder.obtain(text, 0, text.length, tp, w.toInt().coerceAtLeast(1))
                .setAlignment(android.text.Layout.Alignment.ALIGN_CENTER).setIncludePad(false).build()
        }
        val l = block ?: return
        val y = top + (h - l.height) / 2f
        val paint = l.paint
        canvas.save()
        canvas.translate(left, y)
        paint.color = ramp.getOrElse(lo) { ramp.last() }
        l.draw(canvas)
        if (sung > 0 && hi != lo) {
            val end = clusterEnd(text, sung)
            paint.color = ramp.getOrElse(hi) { ramp.last() }
            // What each lit pass covered (left, right, bottom), to undo its reach into the next line.
            val reach = FloatArray(l.lineCount * 3)
            var lastLit = -1
            for (line in 0 until l.lineCount) {
                val start = l.getLineStart(line)
                val stop = l.getLineEnd(line)
                if (end <= start) break
                val lh = (l.getLineBottom(line) - l.getLineTop(line)).toFloat()
                val t = if (line == 0) -lh else l.getLineTop(line) - lh * 0.25f
                val b = l.getLineBottom(line) + lh * 0.5f
                var cl = 0f
                var cr = l.width.toFloat()
                if (end < stop) {
                    val at = l.getPrimaryHorizontal(end)
                    if (l.getParagraphDirection(line) == android.text.Layout.DIR_RIGHT_TO_LEFT) cl = at else cr = at
                }
                canvas.save()
                canvas.clipRect(cl, t, cr, b)
                l.draw(canvas)
                canvas.restore()
                reach[line * 3] = cl; reach[line * 3 + 1] = cr; reach[line * 3 + 2] = b
                lastLit = line
            }
            // The lit pass reaches half a line down for marks below (matras), and so lit the top of
            // the next line's own letters too (the top half of a big Japanese い, 2026-11-08): put its
            // unsung letters back in the low colour, drawn alone so the lit line's marks stay lit.
            paint.color = ramp.getOrElse(lo) { ramp.last() }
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
                    if (l.getParagraphDirection(next) == android.text.Layout.DIR_RIGHT_TO_LEFT) cr = minOf(cr, at) else cl = maxOf(cl, at)
                }
                if (cr <= cl) continue
                canvas.save()
                canvas.clipRect(cl, nTop, cr, bottom)
                drawLineAlone(canvas, l, next)
                canvas.restore()
            }
        }
        canvas.restore()
    }

    private fun drawLine(
        canvas: Canvas, line: String, left: Float, top: Float, avail: Float, ch: Float,
        lo: Int, hi: Int, sung: Int, align: Char,
    ) {
        paint.textSize = ch * TEXT_OF_ROW
        paint.textScaleX = 1f
        // The engine wraps by an estimate of the width; a line that came out wider is narrowed to
        // its cells rather than run into the next column.
        val natural = paint.measureText(line)
        if (natural > avail && natural > 0f) paint.textScaleX = avail / natural
        // Placed in its cells by the real width; the engine only knew an estimate.
        val width = minOf(natural, avail)
        val x = when (align) {
            'c' -> left + (avail - width) / 2f
            'r' -> left + avail - width
            else -> left
        }
        val fm = paint.fontMetrics
        val baseline = top + (ch - (fm.descent - fm.ascent)) / 2f - fm.ascent
        paint.color = ramp.getOrElse(lo) { ramp.last() }
        canvas.drawText(line, x, baseline, paint)
        if (sung <= 0 || hi == lo) return
        val end = clusterEnd(line, sung)
        val sungW = paint.measureText(line, 0, end) * (width / natural.coerceAtLeast(1f))
        canvas.save()
        // Right-to-left scripts (Arabic, Persian, Urdu) are read from the right: the sweep is too.
        if (rightToLeft(line)) {
            canvas.clipRect(x + width - sungW, top - ch, x + width + ch, top + 2f * ch)
        } else {
            canvas.clipRect(x - ch, top - ch, x + sungW, top + 2f * ch)
        }
        paint.color = ramp.getOrElse(hi) { ramp.last() }
        canvas.drawText(line, x, baseline, paint)
        canvas.restore()
    }

    companion object {
        private const val RECORD = '\u001e'
        private const val FIELD = '\u001f'

        /** The text's size against a grid row: Indian scripts carry marks above and below the line. */
        private const val TEXT_OF_ROW = 0.72f

        private val VIRAMAS = setOf(0x094D, 0x09CD, 0x0A4D, 0x0ACD, 0x0B4D, 0x0BCD, 0x0C4D, 0x0CCD, 0x0D4D)
        private const val ZWNJ = 0x200C
        private const val ZWJ = 0x200D

        private fun isMark(cp: Int): Boolean = when (Character.getType(cp).toByte()) {
            Character.NON_SPACING_MARK, Character.COMBINING_SPACING_MARK, Character.ENCLOSING_MARK -> true
            else -> false
        }

        /** Whether the line's first strong letter reads right to left. */
        fun rightToLeft(text: String): Boolean {
            var i = 0
            while (i < text.length) {
                val cp = text.codePointAt(i)
                when (Character.getDirectionality(cp)) {
                    Character.DIRECTIONALITY_RIGHT_TO_LEFT, Character.DIRECTIONALITY_RIGHT_TO_LEFT_ARABIC -> return true
                    Character.DIRECTIONALITY_LEFT_TO_RIGHT -> return false
                }
                i += Character.charCount(cp)
            }
            return false
        }

        /**
         * The char index where cluster number [n] ends, by the engine's rule (lyrictext.clusters):
         * a code point joins the cluster before it when it is a mark or a joiner, or a letter
         * after a virama.
         */
        /**
         * How many clusters of [text] are lit at [frac] (a share of the line) under the sweep setting:
         * "smooth" as it comes; "line" all once begun; "word" the nearest word end, so a word is lit
         * whole or not at all. A line with no spaces goes on cluster by cluster.
         */
        fun litClusters(text: String, frac: Float): Int {
            val clusters = clusterCount(text)
            val f = frac.coerceIn(0f, 1f)
            val n = kotlin.math.floor(f * clusters + 1e-6f).toInt()
            return when (EngineManager.lyricSweep) {
                "line" -> if (f > 0f) clusters else 0
                "word" -> {
                    if (f <= 0f || f >= 1f || text.trim().none { it.isWhitespace() }) return n
                    // Word ends as cluster counts: the count up to each space, and the end.
                    val ends = mutableListOf<Int>()
                    for ((i, c) in text.withIndex()) if (c.isWhitespace()) ends.add(clusterCount(text.substring(0, i)))
                    ends.add(clusters)
                    // The word the sweep is in lights whole at once: the next word end at or past
                    // the sweep. A share already on a word end (the engine snapped it) counts as on
                    // it, within a third of a cluster, since the engine counts cells and the app
                    // clusters. (Nearest end, until 2026-11-08, lit each word only half way through.)
                    val at = f * clusters
                    ends.firstOrNull { it >= at - 0.34f } ?: clusters
                }
                else -> n
            }
        }

        /** How many clusters [text] has, by the same rule as [clusterEnd]. */
        fun clusterCount(text: String): Int {
            var count = 0
            var i = 0
            var prev = -1
            while (i < text.length) {
                val cp = text.codePointAt(i)
                val joins = prev >= 0 && (isMark(cp) || cp == ZWJ || cp == ZWNJ ||
                    (prev in VIRAMAS && Character.isLetter(cp)))
                if (!joins) count++
                prev = cp
                i += Character.charCount(cp)
            }
            return count
        }

        fun clusterEnd(text: String, n: Int): Int {
            var count = 0
            var i = 0
            var prev = -1
            while (i < text.length) {
                val cp = text.codePointAt(i)
                val joins = prev >= 0 && (isMark(cp) || cp == ZWJ || cp == ZWNJ ||
                    (prev in VIRAMAS && Character.isLetter(cp)))
                if (!joins) {
                    if (count == n) return i
                    count++
                }
                prev = cp
                i += Character.charCount(cp)
            }
            return text.length
        }
    }
}
