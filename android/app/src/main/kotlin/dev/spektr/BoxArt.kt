package dev.spektr

import android.graphics.Canvas
import android.graphics.Paint

/**
 * Box-drawing characters drawn as lines, not as font glyphs.
 *
 * The grid pads every glyph out to one cell and centres it, which keeps braille on the grid but
 * leaves a gap either side of a `─`: frames came out as dashes, the joins missing. A terminal draws
 * these edge to edge, so here they are drawn the same way: each character is up to four arms from
 * the cell's centre (left, right, up, down), light, heavy or double.
 */
object BoxArt {
    private const val NONE = 0
    private const val LIGHT = 1
    private const val HEAVY = 2
    private const val DOUBLE = 3

    /** Codepoint to arms, packed as left | right << 2 | up << 4 | down << 6. */
    private val table = HashMap<Int, Int>(64).apply {
        fun put(code: Int, l: Int, r: Int, u: Int, d: Int) { this[code] = l or (r shl 2) or (u shl 4) or (d shl 6) }
        put(0x2500, 1, 1, 0, 0); put(0x2501, 2, 2, 0, 0); put(0x2502, 0, 0, 1, 1); put(0x2503, 0, 0, 2, 2)
        put(0x250C, 0, 1, 0, 1); put(0x250F, 0, 2, 0, 2); put(0x2510, 1, 0, 0, 1); put(0x2513, 2, 0, 0, 2)
        put(0x2514, 0, 1, 1, 0); put(0x2517, 0, 2, 2, 0); put(0x2518, 1, 0, 1, 0); put(0x251B, 2, 0, 2, 0)
        put(0x251C, 0, 1, 1, 1); put(0x2523, 0, 2, 2, 2); put(0x2524, 1, 0, 1, 1); put(0x252B, 2, 0, 2, 2)
        put(0x252C, 1, 1, 0, 1); put(0x2533, 2, 2, 0, 2); put(0x2534, 1, 1, 1, 0); put(0x253B, 2, 2, 2, 0)
        put(0x253C, 1, 1, 1, 1); put(0x254B, 2, 2, 2, 2)
        put(0x2550, 3, 3, 0, 0); put(0x2551, 0, 0, 3, 3); put(0x2554, 0, 3, 0, 3); put(0x2557, 3, 0, 0, 3)
        put(0x255A, 0, 3, 3, 0); put(0x255D, 3, 0, 3, 0); put(0x2560, 0, 3, 3, 3); put(0x2563, 3, 0, 3, 3)
        put(0x2566, 3, 3, 0, 3); put(0x2569, 3, 3, 3, 0); put(0x256C, 3, 3, 3, 3)
        // Rounded corners: drawn square; at this size the curve is a pixel or two.
        put(0x256D, 0, 1, 0, 1); put(0x256E, 1, 0, 0, 1); put(0x256F, 1, 0, 1, 0); put(0x2570, 0, 1, 1, 0)
        put(0x2574, 1, 0, 0, 0); put(0x2575, 0, 0, 1, 0); put(0x2576, 0, 1, 0, 0); put(0x2577, 0, 0, 0, 1)
        put(0x2578, 2, 0, 0, 0); put(0x2579, 0, 0, 2, 0); put(0x257A, 0, 2, 0, 0); put(0x257B, 0, 0, 0, 2)
    }

    fun handles(code: Int): Boolean = table.containsKey(code)

    /**
     * Draws [n] copies of [code] starting at cell ([x], [y]) of size [cw] x [ch].
     * A run of a pure horizontal line is one rectangle per stroke, not [n].
     */
    fun draw(canvas: Canvas, code: Int, n: Int, x: Float, y: Float, cw: Float, ch: Float, paint: Paint) {
        val arms = table[code] ?: return
        val l = arms and 3
        val r = (arms shr 2) and 3
        val u = (arms shr 4) and 3
        val d = (arms shr 6) and 3
        val light = maxOf(1.5f, ch * 0.055f)
        if (u == NONE && d == NONE && l == r) {
            hStroke(canvas, x, x + n * cw, y + ch / 2f, l, light, paint)
            return
        }
        for (k in 0 until n) {
            val x0 = x + k * cw
            val cx = x0 + cw / 2f
            val cy = y + ch / 2f
            if (l != NONE) hStroke(canvas, x0, cx + reach(l, u, d, light), cy, l, light, paint)
            if (r != NONE) hStroke(canvas, cx - reach(r, u, d, light), x0 + cw, cy, r, light, paint)
            if (u != NONE) vStroke(canvas, y, cy + reach(u, l, r, light), cx, u, light, paint)
            if (d != NONE) vStroke(canvas, cy - reach(d, l, r, light), y + ch, cx, d, light, paint)
        }
    }

    /** How far an arm runs past the centre, so it meets the crossing arms with no notch. */
    private fun reach(style: Int, a: Int, b: Int, light: Float): Float {
        val other = maxOf(a, b)
        return when {
            other == NONE -> width(style, light) / 2f
            other == DOUBLE -> light * 1.5f + light / 2f
            else -> width(other, light) / 2f
        }
    }

    private fun width(style: Int, light: Float) = if (style == HEAVY) light * 2.2f else light

    private fun hStroke(c: Canvas, x0: Float, x1: Float, cy: Float, style: Int, light: Float, p: Paint) {
        if (style == DOUBLE) {
            val g = light * 1.5f
            c.drawRect(x0, cy - g - light / 2f, x1, cy - g + light / 2f, p)
            c.drawRect(x0, cy + g - light / 2f, x1, cy + g + light / 2f, p)
        } else {
            val half = width(style, light) / 2f
            c.drawRect(x0, cy - half, x1, cy + half, p)
        }
    }

    private fun vStroke(c: Canvas, y0: Float, y1: Float, cx: Float, style: Int, light: Float, p: Paint) {
        if (style == DOUBLE) {
            val g = light * 1.5f
            c.drawRect(cx - g - light / 2f, y0, cx - g + light / 2f, y1, p)
            c.drawRect(cx + g - light / 2f, y0, cx + g + light / 2f, y1, p)
        } else {
            val half = width(style, light) / 2f
            c.drawRect(cx - half, y0, cx + half, y1, p)
        }
    }
}
