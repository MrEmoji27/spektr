package dev.spektr

import kotlin.math.PI
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * OLED protection: the whole picture, the controls and the words drift a few pixels in a slow
 * orbit, a pixel every several seconds, so nothing sits on the same pixels for hours. Too slow to
 * see. The GL renderers draw to the screen offset by ([dx], [dy]) (GL's y runs up); Compose moves
 * the controls and the lyric overlays by (dx, -dy), so the words stay on the grid's cells.
 */
object OledShift {
    /** The current offset in screen pixels. Read by the GL threads every frame. */
    @Volatile var dx = 0
        private set
    @Volatile var dy = 0
        private set

    /** Seconds for one swing across and one swing down: unlike, so the path never repeats soon. */
    private const val PERIOD_X_S = 431.0
    private const val PERIOD_Y_S = 307.0

    /** Moves to where the orbit is at [nowMs]; ([dx], [dy]) are 0 when [on] is false. Returns
     *  whether the offset changed. [ampPx] is the farthest it goes each way. */
    fun step(nowMs: Long, ampPx: Int, on: Boolean): Boolean {
        val t = nowMs / 1000.0
        val nx = if (on) (ampPx * sin(2 * PI * t / PERIOD_X_S)).roundToInt() else 0
        val ny = if (on) (ampPx * sin(2 * PI * t / PERIOD_Y_S + 1.0)).roundToInt() else 0
        if (nx == dx && ny == dy) return false
        dx = nx
        dy = ny
        return true
    }
}
