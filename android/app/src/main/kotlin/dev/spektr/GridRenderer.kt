package dev.spektr

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Typeface
import android.opengl.GLES30
import android.opengl.GLSurfaceView
import android.util.Log
import java.nio.ByteBuffer
import java.nio.ByteOrder
import javax.microedition.khronos.egl.EGLConfig
import javax.microedition.khronos.opengles.GL10
import kotlin.math.ceil
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min

/**
 * The grid, drawn by the graphics chip.
 *
 * The Compose painter typeset every run of same-coloured glyphs with its own drawText call: about
 * 12 ms of the UI thread per frame on a braille mode, which capped a busy mode near 45 fps and made
 * 120 out of the question. Here every glyph a mode uses is drawn once into an atlas texture; each
 * frame uploads one small texture saying, per cell, which glyph and which two colours; and one
 * shader paints the screen in a single draw. The CPU cost of a frame is a loop over the cells.
 *
 * Braille, the block elements and the box-drawing lines are drawn as geometry into the atlas, not
 * typeset, so they fill their cells exactly and join their neighbours. Everything else comes from
 * the grid font, centred in its cell.
 *
 * Smooth frames (one index per pixel) take a second shader that looks the palette up per texel and
 * blends between texels, so a Chladni line is a curve. Glow is a blur of a quarter-size copy of the
 * picture, screen-blended on top: two small textures, three cheap passes.
 */
class GridRenderer(private val typeface: Typeface, private val fallbackTypeface: Typeface) : GLSurfaceView.Renderer {

    class Input(
        val frame: FrameBuf,
        val palette: Palette,
        val cellW: Float,
        val cellH: Float,
        val textSize: Float,
        val squeeze: Float,
        val glow: Float,        // blur radius in px; 0 is off
        val glowAlpha: Float,
        val dim: Float,         // 1 is full brightness
    )

    @Volatile private var pending: Input? = null
    @Volatile var failed = false
        private set

    fun submit(input: Input) {
        pending = input
    }

    private var viewW = 1
    private var viewH = 1
    private var gridProg = 0
    private var fieldProg = 0
    private var blurProg = 0
    private var copyProg = 0

    private var cellsTex = 0
    private var cellsW = 0
    private var cellsH = 0
    private var cellsBuf: ByteBuffer = ByteBuffer.allocateDirect(4)

    private var fieldTex = 0
    private var fieldW = 0
    private var fieldH = 0
    private var fieldBuf: ByteBuffer = ByteBuffer.allocateDirect(1)

    private var palTex = 0
    private var palFor: Palette? = null

    // The atlas: one slot per glyph, slotW x slotH texels, R8.
    private var atlasTex = 0
    private val atlasW = 1024
    private val atlasH = 2048
    private var slotW = 0
    private var slotH = 0
    private var slotCols = 0
    private var slotCap = 0
    private val slots = HashMap<Int, Int>(512)
    private var nextSlot = 1               // slot 0 is blank
    private var atlasKey = ""
    private var slotBitmap: Bitmap? = null
    private var slotPixels = IntArray(0)
    private var slotBytes: ByteBuffer = ByteBuffer.allocateDirect(1)
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFFFFF.toInt() }
    private val fallbackPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFFFFF.toInt() }
    private val shapePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFFFFF.toInt() }

    // Glow: quarter-size picture and its blur.
    private val glowFbo = IntArray(2)
    private val glowTex = IntArray(2)
    private var glowW = 0
    private var glowH = 0

    override fun onSurfaceCreated(gl: GL10?, config: EGLConfig?) {
        try {
            GLES30.glDisable(GLES30.GL_DEPTH_TEST)
            GLES30.glDisable(GLES30.GL_CULL_FACE)
            gridProg = program(GRID_FS)
            fieldProg = program(FIELD_FS)
            blurProg = program(BLUR_FS)
            copyProg = program(COPY_FS)
            cellsTex = texture(GLES30.GL_NEAREST)
            fieldTex = texture(GLES30.GL_NEAREST)
            palTex = texture(GLES30.GL_NEAREST)
            atlasTex = texture(GLES30.GL_LINEAR)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, atlasTex)
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R8, atlasW, atlasH, 0,
                GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, null)
            GLES30.glGenFramebuffers(2, glowFbo, 0)
            GLES30.glGenTextures(2, glowTex, 0)
            // A new context has none of the old textures: every glyph must be drawn again.
            slots.clear()
            nextSlot = 1
            atlasKey = ""
            palFor = null
            cellsW = 0
            fieldW = 0
            glowW = 0
        } catch (t: Throwable) {
            Log.e("spektr", "grid renderer failed to start", t)
            failed = true
        }
    }

    override fun onSurfaceChanged(gl: GL10?, width: Int, height: Int) {
        viewW = max(1, width)
        viewH = max(1, height)
    }

    override fun onDrawFrame(gl: GL10?) {
        if (failed) return
        val input = pending ?: run {
            GLES30.glClearColor(0f, 0f, 0f, 1f)
            GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT)
            return
        }
        try {
            draw(input)
        } catch (t: Throwable) {
            Log.e("spektr", "grid renderer failed", t)
            failed = true
        }
    }

    private fun draw(i: Input) {
        val p = i.palette
        uploadPalette(p)
        val f = i.frame
        val field = f.isField
        if (field) uploadField(f) else uploadCells(f, i)

        val bg = p.bg
        val br = ((bg shr 16) and 0xFF) / 255f
        val bgG = ((bg shr 8) and 0xFF) / 255f
        val bb = (bg and 0xFF) / 255f

        // The picture, to the screen.
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, 0)
        GLES30.glViewport(0, 0, viewW, viewH)
        GLES30.glDisable(GLES30.GL_BLEND)
        picture(i, field, viewW.toFloat(), viewH.toFloat(), br, bgG, bb, i.dim)

        if (i.glow <= 0f) return
        // The same picture at a quarter of the size, blurred twice, screened on top.
        ensureGlow()
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, glowFbo[0])
        GLES30.glViewport(0, 0, glowW, glowH)
        picture(i, field, glowW.toFloat(), glowH.toFloat(), 0f, 0f, 0f, i.dim, scaleX = glowW / viewW.toFloat(),
            scaleY = glowH / viewH.toFloat())
        val radius = i.glow / 4f
        blur(glowTex[0], glowFbo[1], radius, 0f)
        blur(glowTex[1], glowFbo[0], 0f, radius)
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, 0)
        GLES30.glViewport(0, 0, viewW, viewH)
        GLES30.glEnable(GLES30.GL_BLEND)
        GLES30.glBlendFunc(GLES30.GL_ONE_MINUS_DST_COLOR, GLES30.GL_ONE)   // screen: a + b - ab
        GLES30.glUseProgram(copyProg)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, glowTex[0])
        GLES30.glUniform1i(GLES30.glGetUniformLocation(copyProg, "uTex"), 0)
        GLES30.glUniform1f(GLES30.glGetUniformLocation(copyProg, "uAlpha"), i.glowAlpha)
        GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)
        GLES30.glDisable(GLES30.GL_BLEND)
    }

    /** One draw of the grid or the field into whatever is bound, [w] x [h] pixels. */
    private fun picture(i: Input, field: Boolean, w: Float, h: Float, br: Float, bg: Float, bb: Float, dim: Float,
                        scaleX: Float = 1f, scaleY: Float = 1f) {
        val prog = if (field) fieldProg else gridProg
        GLES30.glUseProgram(prog)
        GLES30.glClearColor(br, bg, bb, 1f)
        GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT)
        val f = i.frame
        GLES30.glUniform2f(loc(prog, "uView"), w, h)
        GLES30.glUniform3f(loc(prog, "uBg"), br, bg, bb)
        GLES30.glUniform1f(loc(prog, "uDim"), dim)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE1)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, palTex)
        GLES30.glUniform1i(loc(prog, "uPal"), 1)
        if (field) {
            GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, fieldTex)
            GLES30.glUniform1i(loc(prog, "uField"), 0)
            GLES30.glUniform2f(loc(prog, "uSize"), f.w.toFloat(), f.h.toFloat())
        } else {
            GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, cellsTex)
            GLES30.glUniform1i(loc(prog, "uCells"), 0)
            GLES30.glActiveTexture(GLES30.GL_TEXTURE2)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, atlasTex)
            GLES30.glUniform1i(loc(prog, "uAtlas"), 2)
            GLES30.glUniform2f(loc(prog, "uGrid"), f.w.toFloat(), f.h.toFloat())
            GLES30.glUniform2f(loc(prog, "uCellPx"), i.cellW * scaleX, i.cellH * scaleY)
            GLES30.glUniform2f(loc(prog, "uSlot"), slotW.toFloat(), slotH.toFloat())
            GLES30.glUniform2f(loc(prog, "uAtlasSize"), atlasW.toFloat(), atlasH.toFloat())
            GLES30.glUniform1f(loc(prog, "uSlotCols"), slotCols.toFloat())
        }
        GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)
    }

    private fun blur(src: Int, dst: Int, dx: Float, dy: Float) {
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, dst)
        GLES30.glViewport(0, 0, glowW, glowH)
        GLES30.glUseProgram(blurProg)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, src)
        GLES30.glUniform1i(loc(blurProg, "uTex"), 0)
        GLES30.glUniform2f(loc(blurProg, "uStep"), dx / glowW / 3f, dy / glowH / 3f)
        GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)
    }

    private fun ensureGlow() {
        val w = max(1, viewW / 4)
        val h = max(1, viewH / 4)
        if (w == glowW && h == glowH) return
        glowW = w
        glowH = h
        for (k in 0..1) {
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, glowTex[k])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RGBA8, w, h, 0,
                GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, null)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_LINEAR)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, GLES30.GL_CLAMP_TO_EDGE)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, GLES30.GL_CLAMP_TO_EDGE)
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, glowFbo[k])
            GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
                GLES30.GL_TEXTURE_2D, glowTex[k], 0)
        }
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, 0)
    }

    private fun uploadPalette(p: Palette) {
        if (p == palFor) return
        palFor = p
        val buf = ByteBuffer.allocateDirect(256 * 4).order(ByteOrder.nativeOrder())
        for (k in 0 until 256) {
            val c = if (k < p.ramp.size) p.ramp[k] else p.bg
            buf.put(((c shr 16) and 0xFF).toByte()).put(((c shr 8) and 0xFF).toByte())
                .put((c and 0xFF).toByte()).put(0xFF.toByte())
        }
        buf.position(0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, palTex)
        GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RGBA8, 256, 1, 0,
            GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, buf)
    }

    private fun uploadField(f: FrameBuf) {
        val src = f.cidx ?: return
        val n = f.w * f.h
        if (fieldBuf.capacity() < n) fieldBuf = ByteBuffer.allocateDirect(n).order(ByteOrder.nativeOrder())
        fieldBuf.clear()
        fieldBuf.put(src, 0, n)
        fieldBuf.position(0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, fieldTex)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        if (f.w != fieldW || f.h != fieldH) {
            fieldW = f.w
            fieldH = f.h
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R8, f.w, f.h, 0,
                GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, fieldBuf)
        } else {
            GLES30.glTexSubImage2D(GLES30.GL_TEXTURE_2D, 0, 0, 0, f.w, f.h,
                GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, fieldBuf)
        }
    }

    private fun uploadCells(f: FrameBuf, i: Input) {
        ensureAtlas(i)
        val n = f.w * f.h
        val need = n * 4
        if (cellsBuf.capacity() < need) cellsBuf = ByteBuffer.allocateDirect(need).order(ByteOrder.nativeOrder())
        cellsBuf.clear()
        val codes = f.codes
        val fg = f.cidx
        val bgp = f.bidx
        var lastCode = Int.MIN_VALUE
        var lastSlot = 0
        for (k in 0 until n) {
            val code = codes[k]
            val slot = if (code == lastCode) lastSlot else slotFor(code).also { lastCode = code; lastSlot = it }
            cellsBuf.put((slot and 0xFF).toByte())
            cellsBuf.put(((slot shr 8) and 0xFF).toByte())
            cellsBuf.put(fg?.get(k) ?: 0)
            cellsBuf.put(bgp?.get(k) ?: 0xFF.toByte())
        }
        cellsBuf.position(0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, cellsTex)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        if (f.w != cellsW || f.h != cellsH) {
            cellsW = f.w
            cellsH = f.h
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RGBA8, f.w, f.h, 0,
                GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, cellsBuf)
        } else {
            GLES30.glTexSubImage2D(GLES30.GL_TEXTURE_2D, 0, 0, 0, f.w, f.h,
                GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, cellsBuf)
        }
    }

    /** The atlas follows the cell size; a new size draws every glyph again. */
    private fun ensureAtlas(i: Input) {
        val key = "${i.cellW}x${i.cellH}x${i.textSize}x${i.squeeze}"
        if (key == atlasKey) return
        atlasKey = key
        slotW = max(2, ceil(i.cellW).toInt())
        slotH = max(2, ceil(i.cellH).toInt())
        slotCols = atlasW / slotW
        slotCap = slotCols * (atlasH / slotH)
        slots.clear()
        nextSlot = 1
        slotBitmap?.recycle()
        slotBitmap = Bitmap.createBitmap(slotW, slotH, Bitmap.Config.ARGB_8888)
        slotPixels = IntArray(slotW * slotH)
        slotBytes = ByteBuffer.allocateDirect(slotW * slotH).order(ByteOrder.nativeOrder())
        for (paint in listOf(textPaint, fallbackPaint)) {
            paint.textSize = i.textSize
            paint.textScaleX = i.squeeze
        }
        textPaint.typeface = typeface
        fallbackPaint.typeface = fallbackTypeface
        // Clear the whole atlas: a stale glyph in a reused slot would show up as the wrong letter.
        val zero = ByteBuffer.allocateDirect(atlasW * atlasH)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, atlasTex)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        GLES30.glTexSubImage2D(GLES30.GL_TEXTURE_2D, 0, 0, 0, atlasW, atlasH,
            GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, zero)
    }

    private fun slotFor(code: Int): Int {
        if (code == 0 || code == 0x20) return 0
        slots[code]?.let { return it }
        if (nextSlot >= slotCap) {
            // Full: start over. Thousands of distinct glyphs on screen at once does not happen.
            slots.clear()
            nextSlot = 1
        }
        val slot = nextSlot++
        drawSlot(code, slot)
        slots[code] = slot
        return slot
    }

    private fun drawSlot(code: Int, slot: Int) {
        val bmp = slotBitmap ?: return
        bmp.eraseColor(0)
        val c = Canvas(bmp)
        val w = slotW.toFloat()
        val h = slotH.toFloat()
        if (!Shapes.draw(c, code, w, h, shapePaint)) {
            val text = String(Character.toChars(code))
            val paint = if (textPaint.hasGlyph(text)) textPaint else fallbackPaint
            val adv = paint.measureText(text)
            // Baseline so ascent..descent sits centred in the cell. At -fontMetrics.top (the
            // tallest glyph's top, above the ascent) the line sat low and `_`, which hangs under
            // the baseline, fell off the bottom: figlet letters lost their top and bottom strokes.
            val fm = paint.fontMetrics
            c.drawText(text, (w - adv) / 2f, (h - (fm.descent - fm.ascent)) / 2f - fm.ascent, paint)
        }
        bmp.getPixels(slotPixels, 0, slotW, 0, 0, slotW, slotH)
        slotBytes.clear()
        for (px in slotPixels) slotBytes.put(((px ushr 24) and 0xFF).toByte())
        slotBytes.position(0)
        val sx = (slot % slotCols) * slotW
        val sy = (slot / slotCols) * slotH
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, atlasTex)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        GLES30.glTexSubImage2D(GLES30.GL_TEXTURE_2D, 0, sx, sy, slotW, slotH,
            GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, slotBytes)
    }

    private val locs = HashMap<Long, Int>()
    private fun loc(prog: Int, name: String): Int {
        val key = (prog.toLong() shl 32) or name.hashCode().toLong().and(0xFFFFFFFFL)
        return locs.getOrPut(key) { GLES30.glGetUniformLocation(prog, name) }
    }

    private fun texture(filter: Int): Int {
        val t = IntArray(1)
        GLES30.glGenTextures(1, t, 0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, t[0])
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, filter)
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, filter)
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, GLES30.GL_CLAMP_TO_EDGE)
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, GLES30.GL_CLAMP_TO_EDGE)
        return t[0]
    }

    private fun program(fs: String): Int {
        val vsh = compile(GLES30.GL_VERTEX_SHADER, VS)
        val fsh = compile(GLES30.GL_FRAGMENT_SHADER, fs)
        val prog = GLES30.glCreateProgram()
        GLES30.glAttachShader(prog, vsh)
        GLES30.glAttachShader(prog, fsh)
        GLES30.glLinkProgram(prog)
        val ok = IntArray(1)
        GLES30.glGetProgramiv(prog, GLES30.GL_LINK_STATUS, ok, 0)
        if (ok[0] == 0) error("grid shader link failed: " + GLES30.glGetProgramInfoLog(prog))
        GLES30.glDeleteShader(vsh)
        GLES30.glDeleteShader(fsh)
        return prog
    }

    private fun compile(type: Int, source: String): Int {
        val sh = GLES30.glCreateShader(type)
        GLES30.glShaderSource(sh, source)
        GLES30.glCompileShader(sh)
        val ok = IntArray(1)
        GLES30.glGetShaderiv(sh, GLES30.GL_COMPILE_STATUS, ok, 0)
        if (ok[0] == 0) error("grid shader compile failed: " + GLES30.glGetShaderInfoLog(sh))
        return sh
    }

    /** Braille, block elements and box drawing as shapes, white on clear, filling the slot. */
    private object Shapes {
        private val dotX = floatArrayOf(0.25f, 0.25f, 0.25f, 0.75f, 0.75f, 0.75f, 0.25f, 0.75f)
        private val dotY = floatArrayOf(0.125f, 0.375f, 0.625f, 0.125f, 0.375f, 0.625f, 0.875f, 0.875f)

        fun draw(c: Canvas, code: Int, w: Float, h: Float, p: Paint): Boolean {
            p.alpha = 255
            when {
                code in 0x2801..0x28FF -> {
                    val bits = code - 0x2800
                    val r = min(w / 2f, h / 4f) * 0.36f
                    for (b in 0 until 8) if ((bits shr b) and 1 == 1) c.drawCircle(dotX[b] * w, dotY[b] * h, r, p)
                }
                code == 0x2800 -> {}
                code == 0x2580 -> c.drawRect(0f, 0f, w, h / 2f, p)                      // ▀
                code in 0x2581..0x2588 -> c.drawRect(0f, h * (1f - (code - 0x2580) / 8f), w, h, p)  // ▁..█
                code in 0x2589..0x258F -> c.drawRect(0f, 0f, w * (0x2590 - code) / 8f, h, p)       // ▉..▏
                code == 0x2590 -> c.drawRect(w / 2f, 0f, w, h, p)                       // ▐
                code in 0x2591..0x2593 -> { p.alpha = 64 * (code - 0x2590); c.drawRect(0f, 0f, w, h, p) }  // ░▒▓
                code == 0x2594 -> c.drawRect(0f, 0f, w, h / 8f, p)                      // ▔
                code == 0x2595 -> c.drawRect(w * 7f / 8f, 0f, w, h, p)                  // ▕
                code in 0x2596..0x259F -> {
                    // quadrants: bit 0 upper left, 1 upper right, 2 lower left, 3 lower right
                    val q = QUADS[code - 0x2596]
                    if (q and 1 != 0) c.drawRect(0f, 0f, w / 2f, h / 2f, p)
                    if (q and 2 != 0) c.drawRect(w / 2f, 0f, w, h / 2f, p)
                    if (q and 4 != 0) c.drawRect(0f, h / 2f, w / 2f, h, p)
                    if (q and 8 != 0) c.drawRect(w / 2f, h / 2f, w, h, p)
                }
                BoxArt.handles(code) -> BoxArt.draw(c, code, 1, 0f, 0f, w, h, p)
                else -> return false
            }
            return true
        }

        // ▖ ▗ ▘ ▙ ▚ ▛ ▜ ▝ ▞ ▟
        private val QUADS = intArrayOf(4, 8, 1, 1 or 4 or 8, 1 or 8, 1 or 2 or 4, 1 or 2 or 8, 2, 2 or 4, 2 or 4 or 8)
    }

    companion object {
        private const val VS = """#version 300 es
precision highp float;
out vec2 vUv;
void main() {
    vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
    vUv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}"""

        private const val GRID_FS = """#version 300 es
precision highp float;
uniform sampler2D uCells;
uniform sampler2D uAtlas;
uniform sampler2D uPal;
uniform vec2 uView;
uniform vec2 uGrid;
uniform vec2 uCellPx;
uniform vec2 uSlot;
uniform vec2 uAtlasSize;
uniform float uSlotCols;
uniform vec3 uBg;
uniform float uDim;
in vec2 vUv;
out vec4 o;
void main() {
    vec2 px = vec2(vUv.x, 1.0 - vUv.y) * uView;
    vec2 cf = px / uCellPx;
    vec2 cell = floor(cf);
    if (cell.x >= uGrid.x || cell.y >= uGrid.y) { o = vec4(uBg * uDim, 1.0); return; }
    vec4 c = texelFetch(uCells, ivec2(cell), 0) * 255.0 + 0.5;
    float slot = floor(c.r) + floor(c.g) * 256.0;
    vec3 fg = texelFetch(uPal, ivec2(int(c.b), 0), 0).rgb;
    vec3 bg = c.a > 255.0 ? uBg : texelFetch(uPal, ivec2(int(c.a), 0), 0).rgb;
    float a = 0.0;
    if (slot > 0.5) {
        vec2 sub = clamp(fract(cf) * uSlot, vec2(0.5), uSlot - 0.5);
        vec2 at = vec2(mod(slot, uSlotCols), floor(slot / uSlotCols)) * uSlot;
        a = texture(uAtlas, (at + sub) / uAtlasSize).r;
    }
    o = vec4(mix(bg, fg, a) * uDim, 1.0);
}"""

        private const val FIELD_FS = """#version 300 es
precision highp float;
uniform sampler2D uField;
uniform sampler2D uPal;
uniform vec2 uView;
uniform vec2 uSize;
uniform vec3 uBg;
uniform float uDim;
in vec2 vUv;
out vec4 o;
vec3 col(ivec2 p) {
    p = clamp(p, ivec2(0), ivec2(uSize) - 1);
    int k = int(texelFetch(uField, p, 0).r * 255.0 + 0.5);
    return k == 255 ? uBg : texelFetch(uPal, ivec2(k, 0), 0).rgb;
}
void main() {
    // Bilinear between the palette colours of the four nearest texels: a smooth curve, not steps.
    vec2 t = vec2(vUv.x, 1.0 - vUv.y) * uSize - 0.5;
    ivec2 i = ivec2(floor(t));
    vec2 f = fract(t);
    vec3 a = mix(col(i), col(i + ivec2(1, 0)), f.x);
    vec3 b = mix(col(i + ivec2(0, 1)), col(i + ivec2(1, 1)), f.x);
    o = vec4(mix(a, b, f.y) * uDim, 1.0);
}"""

        private const val BLUR_FS = """#version 300 es
precision highp float;
uniform sampler2D uTex;
uniform vec2 uStep;
in vec2 vUv;
out vec4 o;
void main() {
    // Nine taps of a Gaussian, the step set from the radius.
    vec3 s = texture(uTex, vUv).rgb * 0.227;
    s += (texture(uTex, vUv + uStep).rgb + texture(uTex, vUv - uStep).rgb) * 0.194;
    s += (texture(uTex, vUv + 2.0 * uStep).rgb + texture(uTex, vUv - 2.0 * uStep).rgb) * 0.121;
    s += (texture(uTex, vUv + 3.0 * uStep).rgb + texture(uTex, vUv - 3.0 * uStep).rgb) * 0.054;
    s += (texture(uTex, vUv + 4.0 * uStep).rgb + texture(uTex, vUv - 4.0 * uStep).rgb) * 0.016;
    o = vec4(s, 1.0);
}"""

        private const val COPY_FS = """#version 300 es
precision highp float;
uniform sampler2D uTex;
uniform float uAlpha;
in vec2 vUv;
out vec4 o;
void main() { o = vec4(texture(uTex, vUv).rgb * uAlpha, 1.0); }"""
    }
}
