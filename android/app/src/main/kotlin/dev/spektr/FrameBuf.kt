package dev.spektr

import java.nio.ByteBuffer
import java.nio.ByteOrder

/** One rendered frame, parsed from the bridge's wire format. */
class FrameBuf(
    val w: Int,
    val h: Int,
    val planes: Int,
    val codes: IntArray,
    val cidx: ByteArray?,
    val bidx: ByteArray?,
    val fvals: FloatArray? = null,
    /** A GPU field scene's bytes after its floats (`planes == 7`): Skyline's window lights, and its
     *  town when it is sent. */
    val bytes: ByteArray? = null,
    /** A GPU frame under an animated theme: 1 + how far round its loop it has turned, in ramp
     *  steps. 0: a still theme. The colouring shader applies it (`uTurn`). */
    val turn: Int = 0,
) {
    /** Native-script lines to shape over the grid ([LyricOverlay]), when the lyric script is native. */
    @Volatile var overlay: String? = null

    val size: Int get() = w * h

    /** True when this is a picture to blit rather than a grid to typeset. */
    val isField: Boolean get() = planes == 1

    /** True when this frame is scene parameters rather than anything to draw. */
    val isScene: Boolean get() = planes == 5 && fvals != null

    /** True when this frame is a dot mode's numbers for [GridRenderer]'s shader (`planes == 6`): the mode's state as floats, the dots found on the GPU. */
    val isDots: Boolean get() = planes == 6 && fvals != null

    /** True when this frame is a GPU field mode's numbers (`planes == 7`): the shader whose id is
     *  [h] (1 Lanterns, 2 Breakers...) draws the scene from them at the screen's own detail, into
     *  the field [GridRenderer] shows. */
    val isGpuField: Boolean get() = planes == 7 && fvals != null

    companion object {
        const val MAGIC = "SPKT"
        const val VERSION = 3

        /** Floats in a scene frame. */
        const val SCENE_FLOATS = 40
        const val SCENE_HEAD = 16
        const val SCENE_BANDS = 24
        const val HEADER_SIZE = 12

        /** Ramp indices are 0..63, so 255 is free to mean "background here". */
        const val FIELD_EMPTY = 255

        /** Strict parser: returns null for any unrecognised or truncated buffer. */
        fun parse(data: ByteArray): FrameBuf? {
            if (data.size < HEADER_SIZE) return null
            val bb = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN)
            val magic = ByteArray(4)
            bb.get(magic)
            if (String(magic, Charsets.US_ASCII) != MAGIC) return null
            val version = bb.short.toInt() and 0xFFFF
            val planes = bb.short.toInt() and 0xFFFF
            val w = bb.short.toInt() and 0xFFFF
            val h = bb.short.toInt() and 0xFFFF
            if (version != VERSION) return null
            if (planes < 1 || planes > 7) return null
            if (w == 0 || h == 0) return null
            val cells = w * h
            if (planes == 1) {
                if (data.size != HEADER_SIZE + cells) return null
                val field = ByteArray(cells)
                bb.get(field)
                return FrameBuf(w, h, 1, IntArray(0), field, null)
            }
            if (planes == 5) {
                if (h != 1 || w != SCENE_FLOATS) return null
                if (data.size != HEADER_SIZE + w * 4) return null
                val floats = FloatArray(w)
                bb.asFloatBuffer().get(floats)
                return FrameBuf(w, 1, 5, IntArray(0), null, null, floats)
            }
            if (planes == 6 || planes == 7) {
                val id = h and 0xFF
                val turn = h shr 8
                if ((planes == 6 && id != 1) || (planes == 7 && (id == 0 || id > 64)) || turn > 64 || w > 1024) return null
                val tail = data.size - (HEADER_SIZE + w * 4)
                if (tail < 0 || (planes == 6 && tail != 0)) return null
                val floats = FloatArray(w)
                bb.asFloatBuffer().get(floats)
                val bytes = if (tail > 0) data.copyOfRange(HEADER_SIZE + w * 4, data.size) else null
                return FrameBuf(w, id, planes, IntArray(0), null, null, floats, bytes, turn)
            }
            val expected = HEADER_SIZE + cells * 4 + cells + if (planes == 3) cells else 0
            if (data.size != expected) return null
            val codes = IntArray(cells)
            for (i in 0 until cells) codes[i] = bb.int
            val cidx = ByteArray(cells)
            bb.get(cidx)
            val bidx = if (planes == 3) {
                ByteArray(cells).also { bb.get(it) }
            } else {
                null
            }
            return FrameBuf(w, h, planes, codes, cidx, bidx)
        }
    }
}
