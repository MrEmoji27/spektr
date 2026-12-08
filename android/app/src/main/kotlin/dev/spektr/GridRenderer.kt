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
import kotlin.math.roundToInt
import kotlin.math.sqrt

/** The grid, drawn by the graphics chip. */
class GridRenderer(
    private val typeface: Typeface,
    private val fallbackTypeface: Typeface,
    private val monoTypeface: Typeface? = null,
) : GLSurfaceView.Renderer {

    class Input(
        val frame: FrameBuf,
        val palette: Palette,
        val cellW: Float,
        val cellH: Float,
        val textSize: Float,
        val squeeze: Float,
        val glow: Float,
        val glowAlpha: Float,
    )

    @Volatile private var pending: Input? = null
    @Volatile var failed = false
        private set

    fun submit(input: Input) {
        pending = input
    }

    /** The frame the view shows now, so a redraw for a new palette keeps the picture current. */
    val showing: FrameBuf? get() = pending?.frame

    private var viewW = 1
    private var viewH = 1
    private var gridProg = 0
    private var fieldProg = 0
    private var blurProg = 0
    private var copyProg = 0
    private var xcProg = 0
    private var dotsProg = 0

    // A dot mode's own picture, one texel a dot: r lit, g shade.
    private val dotFbo = IntArray(1)
    private val dotTex = IntArray(1)
    private var dotW = 0
    private var dotH = 0

    private var cellsTex = 0
    private var textTex = 0
    private var textProg = 0
    private var textW = 0
    private var textH = 0
    private var cellsW = 0
    private var cellsH = 0
    private var cellsBuf: ByteBuffer = ByteBuffer.allocateDirect(4)

    private var fieldTex = 0
    private var fieldW = 0
    private var fieldH = 0

    // A GPU field mode (Lanterns, Breakers...): its shader draws straight into fieldTex, through
    // this. One program a scene, by the id the frame carries (FrameBuf.h); 0 where none.
    private val gpuProgs = IntArray((GPU_FIELD_SHADERS.keys.maxOrNull() ?: 0) + 1)
    private val lanFbo = IntArray(1)
    private var gpuQuad = FloatArray(0)

    // Skyline's town (RGBA), the window each dot belongs to (RG, 16 bits) and the windows' light (R,
    // 256 a row): the town comes once per size, the lights every frame.
    private val skyTex = IntArray(3)

    /** Kaleidoscope's 144 cuts (cos, sin, offset, 0), kept from when the glass comes. */
    private val kalCuts = FloatArray(144 * 4)

    /** Star Trails' long exposure, kept on the GPU. */
    private val trails = TrailsGpu()
    private val maelstrom = MaelstromGpu()

    /** The particle scenes' path (Snow, Rain, Ember). */
    private val points = PointsGpu()

    // Screen-aware detail for the GPU scenes: how many screen pixels a dot is, per scene, steered by
    // what the scene's pass really costs the GPU (EXT_disjoint_timer_query), read a few frames late.
    private val gpuTimer = IntArray(3)
    private val timerScene = IntArray(3)
    private var timerOk = false
    private var timerAt = 0
    private val dotPx = HashMap<Int, Float>()
    private var steerScene = -1
    private var steerEma = 0.0
    private var steerN = 0
    private var skyW = 0
    private var skyH = 0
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
    private var nextSlot = 1
    private var atlasKey = ""
    private var slotBitmap: Bitmap? = null
    private var slotPixels = IntArray(0)
    private var slotBytes: ByteBuffer = ByteBuffer.allocateDirect(1)
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFFFFF.toInt() }
    private val fallbackPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFFFFF.toInt() }
    /** Scratch for a glyph's ink bounds in [drawSlot]. */
    private val inkBox = android.graphics.Rect()
    /** Letters (below U+0500) in the monospace face, one advance = one cell; see GridPaints. */
    private val monoPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFFFFF.toInt() }
    private val shapePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFFFFF.toInt() }

    // Glow: quarter-size picture and its blur.
    private val glowFbo = IntArray(2)
    private val glowTex = IntArray(2)
    private var glowW = 0
    private var glowH = 0

    override fun onSurfaceCreated(gl: GL10?, config: EGLConfig?) {
        try {
            glInfo = listOfNotNull(GLES30.glGetString(GLES30.GL_RENDERER), GLES30.glGetString(GLES30.GL_VERSION))
                .joinToString(", ")
            GLES30.glDisable(GLES30.GL_DEPTH_TEST)
            GLES30.glDisable(GLES30.GL_CULL_FACE)
            gridProg = program(GRID_FS)
            fieldProg = program(FIELD_FS)
            blurProg = program(BLUR_FS)
            copyProg = program(COPY_FS)
            xcProg = program(XC_FS)
            dotsProg = program(DOTS_FS)
            textProg = try { program(TEXT_FS) } catch (t: Throwable) { Log.e("spektr", "text pass failed to compile", t); 0 }
            // Each scene on its own: a shader the driver refuses costs that scene its GPU path, not
            // the whole renderer (2026-11-24: one "half", a reserved word, blanked every mode).
            val failed = mutableSetOf<Int>()
            for ((id, fs) in GPU_FIELD_SHADERS) {
                gpuProgs[id] = try { program(fs.first) } catch (t: Throwable) {
                    Log.e("spektr", "GPU scene $id failed to compile", t)
                    failed += id
                    0
                }
            }
            GLES30.glGenFramebuffers(1, lanFbo, 0)
            timerOk = GLES30.glGetString(GLES30.GL_EXTENSIONS)?.contains("GL_EXT_disjoint_timer_query") == true
            if (timerOk) GLES30.glGenQueries(3, gpuTimer, 0)
            timerScene.fill(-1)
            trails.init()
            maelstrom.init()
            points.init()
            // A scene this GPU cannot build goes back to the engine's cells, not to a blank screen.
            if (!points.ok) failed += POINTS_IDS
            if (!TrailsGpu.ok) failed += TRAILS_ID
            if (!MaelstromGpu.ok) failed += MaelstromGpu.ID
            gpuFailed = failed
            GLES30.glGenTextures(3, skyTex, 0)
            for (tex in skyTex) {
                GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex)
                GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_NEAREST)
                GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_NEAREST)
            }
            skyW = 0
            skyH = 0
            // A new context has none of the scenes' textures: the engine sends them again.
            EngineManager.gpuSurfaceNew = true
            GLES30.glGenFramebuffers(1, dotFbo, 0)
            GLES30.glGenTextures(1, dotTex, 0)
            dotW = 0
            cellsTex = texture(GLES30.GL_NEAREST)
            textTex = texture(GLES30.GL_NEAREST)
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
        if (width != viewW || height != viewH) dotPx.clear()
        viewW = max(1, width)
        viewH = max(1, height)
        viewPxW = viewW
        viewPxH = viewH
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
            badFrames = 0
        } catch (t: Throwable) {
            // One bad frame (a mode switch handing over a frame of another shape) must not end the
            // renderer for the rest of the session: only a run of them does. 2026-11-25: a single
            // frame did, and every mode after it lost the GPU until the app restarted.
            if (badFrames == 0) Log.e("spektr", "grid renderer: a frame failed", t)
            if (++badFrames >= GIVE_UP_FRAMES) {
                Log.e("spektr", "grid renderer failed: $badFrames frames in a row", t)
                failed = true
            }
        }
    }

    /** Frames in a row that threw; [GIVE_UP_FRAMES] of them and the renderer stops. */
    private var badFrames = 0

    private fun draw(i: Input) {
        val p = i.palette
        uploadPalette(p)
        val f = i.frame
        val field = f.isField || f.isGpuField
        when {
            f.isDots -> runDots(f)
            f.isGpuField -> runGpuField(f)
            field -> uploadField(f)
            else -> uploadCells(f, i)
        }

        val bg = p.bg
        val br = ((bg shr 16) and 0xFF) / 255f
        val bgG = ((bg shr 8) and 0xFF) / 255f
        val bb = (bg and 0xFF) / 255f

        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, 0)
        // OLED protection: the picture lands a few pixels off, on a slow orbit (OledShift).
        val sx = OledShift.dx
        val sy = OledShift.dy
        GLES30.glViewport(sx, sy, viewW, viewH)
        GLES30.glDisable(GLES30.GL_BLEND)
        val dim = CaptureController.brightness()
        picture(i, field, viewW.toFloat(), viewH.toFloat(), br, bgG, bb, dim)
        if (f.isGpuField && f.h in STYLED_IDS && textProg != 0 && uploadText(f, i)) drawText(dim, f.turn)

        if (i.glow <= 0f) return
        ensureGlow()
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, glowFbo[0])
        GLES30.glViewport(0, 0, glowW, glowH)
        picture(i, field, glowW.toFloat(), glowH.toFloat(), 0f, 0f, 0f, dim, scaleX = glowW / viewW.toFloat(),
            scaleY = glowH / viewH.toFloat())
        val radius = i.glow / 4f
        blur(glowTex[0], glowFbo[1], radius, 0f)
        blur(glowTex[1], glowFbo[0], 0f, radius)
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, 0)
        GLES30.glViewport(sx, sy, viewW, viewH)
        GLES30.glEnable(GLES30.GL_BLEND)
        GLES30.glBlendFunc(GLES30.GL_ONE_MINUS_DST_COLOR, GLES30.GL_ONE)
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
        val f = i.frame
        val prog = if (f.isDots) dotsProg else if (field) fieldProg else gridProg
        GLES30.glUseProgram(prog)
        GLES30.glClearColor(br, bg, bb, 1f)
        GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT)
        GLES30.glUniform2f(loc(prog, "uView"), w, h)
        GLES30.glUniform3f(loc(prog, "uBg"), br, bg, bb)
        GLES30.glUniform1f(loc(prog, "uDim"), dim)
        GLES30.glUniform1i(loc(prog, "uTurn"), f.turn)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE1)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, palTex)
        GLES30.glUniform1i(loc(prog, "uPal"), 1)
        if (f.isDots) {
            val v = f.fvals!!
            GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, dotTex[0])
            GLES30.glUniform1i(loc(prog, "uDots"), 0)
            // A dot mode built finer than the cells (head slot 20, the bridge's GPU_FINE): as many
            // braille cells each way inside one of the screen's, the discs as much smaller.
            val fine = max(1f, v[20])
            GLES30.glUniform2f(loc(prog, "uGrid"), v[0] / 2f, v[1] / 4f)
            GLES30.glUniform2f(loc(prog, "uCellPx"), i.cellW * scaleX / fine, i.cellH * scaleY / fine)
            GLES30.glUniform2f(loc(prog, "uRamp"), v[17], v[18])
        } else if (field) {
            GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, fieldTex)
            GLES30.glUniform1i(loc(prog, "uField"), 0)
            GLES30.glUniform2f(loc(prog, "uSize"), fieldW.toFloat(), fieldH.toFloat())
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

    /** A dot mode: the shader decides every dot, into a texture one texel a dot. */
    private fun runDots(f: FrameBuf) {
        val v = f.fvals ?: return
        val w = max(1, v[0].toInt())
        val h = max(1, v[1].toInt())
        if (w != dotW || h != dotH) {
            dotW = w
            dotH = h
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, dotTex[0])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RGBA8, w, h, 0,
                GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, null)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_NEAREST)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_NEAREST)
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, dotFbo[0])
            GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
                GLES30.GL_TEXTURE_2D, dotTex[0], 0)
        }
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, dotFbo[0])
        GLES30.glViewport(0, 0, w, h)
        GLES30.glDisable(GLES30.GL_BLEND)
        GLES30.glUseProgram(xcProg)
        GLES30.glUniform1fv(loc(xcProg, "uP"), min(v.size, XC_FLOATS), v, 0)
        GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)
    }

    /** A GPU field mode: its shader works out every dot, at [GPU_DOT_PX] screen pixels a dot (as
     *  fine as the screen goes while the dither still reads as dots), into fieldTex as palette
     *  indices; the field program then draws it as it draws any field. */
    private fun runGpuField(f: FrameBuf) {
        val v = f.fvals ?: return
        // A scene built at the size it is drawn (Skyline: its town is one texel a dot) sets the
        // field's size itself; the rest work out every dot at GPU_DOT_PX pixels a dot.
        val own = f.h in OWN_SIZE_SCENES && v.size > 1
        readTimers()
        val px = if (own) viewW / max(1f, v[0]) else dotPxFor(f.h)
        lastDotPx = px
        val w = if (own) max(1, v[0].toInt()) else max(1, (viewW / px).roundToInt())
        val h = if (own) max(1, v[1].toInt()) else max(1, (viewH / px).roundToInt())
        if (f.h == SKYLINE_ID) uploadSkyline(f, w, h)
        if (f.h == CHART_ID) uploadStars(f)
        if (f.h == KAL_ID) uploadGlass(f)
        if (f.h == VAL_ID || f.h == LOCKET_ID || f.h == LOCKET_BEAT_ID) uploadOutline(f)
        if (f.h == RETRO_ID) uploadRow(f, v[0].toInt())
        if (f.h == JP_BARS_ID || f.h == JP_DRIFT_ID) uploadLed(f, v[0].toInt(), v[2].toInt())
        if (f.h in STYLED_IDS) uploadStyled(f, v[0].toInt(), v[1].toInt())
        if (f.h in TABLE_IDS) uploadTable(f)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, fieldTex)
        if (w != fieldW || h != fieldH) {
            fieldW = w
            fieldH = h
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R8, w, h, 0,
                GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, null)
        }
        if (f.h == TRAILS_ID) {
            timed(TRAILS_ID) { trails.run(f, w, h, fieldTex, lanFbo[0]) }
            return
        }
        if (f.h == MaelstromGpu.ID) {
            timed(MaelstromGpu.ID) { maelstrom.run(f, w, h, fieldTex, lanFbo[0]) }
            return
        }
        if (f.h in POINTS_IDS) {
            timed(f.h) { points.run(f, w, h, fieldTex, lanFbo[0]) }
            return
        }
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, lanFbo[0])
        GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
            GLES30.GL_TEXTURE_2D, fieldTex, 0)
        GLES30.glViewport(0, 0, w, h)
        GLES30.glDisable(GLES30.GL_BLEND)
        val id = f.h
        val prog = gpuProgs.getOrElse(id) { 0 }
        val floats = GPU_FIELD_SHADERS[id]?.second ?: return
        if (prog == 0) return
        GLES30.glUseProgram(prog)
        val quads = loc(prog, "uQ")
        if (quads >= 0) {
            // A long list goes up as vec4s: a float array may take a whole vector a float.
            val n = (floats + 3) / 4
            if (gpuQuad.size < n * 4) gpuQuad = FloatArray(n * 4)
            java.util.Arrays.fill(gpuQuad, 0f)
            System.arraycopy(v, 0, gpuQuad, 0, min(v.size, floats))
            GLES30.glUniform4fv(quads, n, gpuQuad, 0)
        } else {
            GLES30.glUniform1fv(loc(prog, "uP"), min(v.size, floats), v, 0)
        }
        GLES30.glUniform2f(loc(prog, "uOut"), w.toFloat(), h.toFloat())
        if (f.h == KAL_ID) GLES30.glUniform4fv(loc(prog, "uCut"), 144, kalCuts, 0)
        if (f.h == SKYLINE_ID || f.h == CHART_ID || f.h == KAL_ID || f.h == VAL_ID || f.h == LOCKET_ID ||
            f.h == LOCKET_BEAT_ID || f.h == RETRO_ID || f.h == JP_BARS_ID || f.h == JP_DRIFT_ID || f.h in STYLED_IDS ||
            f.h in TABLE_IDS) {
            for ((unit, name) in listOf(3 to "uTown", 4 to "uIds", 5 to "uWin")) {
                GLES30.glActiveTexture(GLES30.GL_TEXTURE0 + unit)
                GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[unit - 3])
                GLES30.glUniform1i(loc(prog, name), unit)
            }
            GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
        }
        timed(if (own) -2 else id) { GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3) }
    }

    /** Runs [pass] inside a GPU timer when one is free; its answer steers scene [id] (-2: none). */
    private inline fun timed(id: Int, pass: () -> Unit) {
        val timing = timerOk && timerScene[timerAt] == -1
        if (timing) GLES30.glBeginQuery(TIME_ELAPSED, gpuTimer[timerAt])
        pass()
        if (timing) {
            GLES30.glEndQuery(TIME_ELAPSED)
            timerScene[timerAt] = id
            timerAt = (timerAt + 1) % gpuTimer.size
        }
    }

    /** Screen pixels a dot for GPU scene [id]: from the screen's pixel count at first (as fine
     *  as [START_PIXELS] fragments allow, never under one pixel), then steered by its cost. */
    private fun dotPxFor(id: Int): Float {
        val forced = EngineManager.fixedDotPx
        if (forced > 0f) return forced
        return dotPx.getOrPut(id) {
            sqrt(viewW.toDouble() * viewH / START_PIXELS).toFloat().coerceIn(MIN_DOT_PX, MAX_DOT_PX)
        }
    }

    /** Collects the GPU timers that have answered and steers each scene's dot size: coarser when
     *  its pass costs more than its share of a frame, finer while it costs well under. */
    private fun readTimers() {
        if (!timerOk) return
        val one = IntArray(1)
        for (k in gpuTimer.indices) {
            val id = timerScene[k]
            if (id == -1) continue
            GLES30.glGetQueryObjectuiv(gpuTimer[k], GLES30.GL_QUERY_RESULT_AVAILABLE, one, 0)
            if (one[0] == 0) continue
            GLES30.glGetQueryObjectuiv(gpuTimer[k], GLES30.GL_QUERY_RESULT, one, 0)
            timerScene[k] = -1
            val disjoint = IntArray(1)
            GLES30.glGetIntegerv(GPU_DISJOINT, disjoint, 0)
            if (disjoint[0] != 0) continue
            val ms = (one[0].toLong() and 0xFFFFFFFFL) / 1e6
            lastGpuMs = ms
            if (id >= 0 && EngineManager.fixedDotPx <= 0f) steer(id, ms)
        }
    }

    private fun steer(id: Int, ms: Double) {
        if (id != steerScene) {
            steerScene = id
            steerEma = ms
            steerN = 0
        }
        steerEma = steerEma * 0.9 + ms * 0.1
        if (++steerN < STEER_EVERY) return
        val budget = (GPU_SHARE * 1000.0 / EngineManager.fps.coerceAtLeast(30)).coerceIn(2.5, 7.0)
        val px = dotPxFor(id)
        val next = when {
            steerEma > budget * 1.15 -> min(MAX_DOT_PX, px * 1.12f)
            steerEma < budget * 0.5 && px > MIN_DOT_PX -> max(MIN_DOT_PX, px / 1.06f)
            else -> px
        }
        if (next != px) {
            dotPx[id] = next
            steerN = 0
            val r = (px / next).toDouble()
            steerEma = ms * r * r
        } else {
            steerN = STEER_EVERY / 2
        }
    }

    /** Skyline's bytes: the windows' light every frame, and the town (RGBA, then window ids) when it
     *  comes, for a [w] x [h] dot picture. */
    private fun uploadSkyline(f: FrameBuf, w: Int, h: Int) {
        val b = f.bytes ?: return
        val v = f.fvals ?: return
        val k = max(0, v[11].toInt())
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        if (b.size >= k + w * h * 6) {
            val town = ByteBuffer.allocateDirect(w * h * 4).order(ByteOrder.nativeOrder())
            town.put(b, k, w * h * 4).position(0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[0])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RGBA8, w, h, 0,
                GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, town)
            val ids = ByteBuffer.allocateDirect(w * h * 2).order(ByteOrder.nativeOrder())
            ids.put(b, k + w * h * 4, w * h * 2).position(0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[1])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RG8, w, h, 0,
                GLES30.GL_RG, GLES30.GL_UNSIGNED_BYTE, ids)
            skyW = w
            skyH = h
        }
        if (k > 0 && b.size >= k) {
            val rows = (k + 255) / 256
            val lights = ByteBuffer.allocateDirect(rows * 256).order(ByteOrder.nativeOrder())
            lights.put(b, 0, k).position(0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[2])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R8, 256, rows, 0,
                GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, lights)
        }
    }

    /** Constellations' bytes: every star's light (each frame) into the lights texture, and when it
     *  comes the star each design dot holds (16 bits) into the ids texture, at the design size. */
    private fun uploadStars(f: FrameBuf) {
        val b = f.bytes ?: return
        val v = f.fvals ?: return
        val dw = max(1, v[0].toInt())
        val dh = max(1, v[1].toInt())
        val k = max(0, v[2].toInt())
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        if (b.size >= k + dw * dh * 2) {
            val ids = ByteBuffer.allocateDirect(dw * dh * 2).order(ByteOrder.nativeOrder())
            ids.put(b, k, dw * dh * 2).position(0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[1])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RG8, dw, dh, 0,
                GLES30.GL_RG, GLES30.GL_UNSIGNED_BYTE, ids)
        }
        if (k > 0 && b.size >= k) {
            val rows = (k + 255) / 256
            val lights = ByteBuffer.allocateDirect(rows * 256).order(ByteOrder.nativeOrder())
            lights.put(b, 0, k).position(0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[2])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R8, 256, rows, 0,
                GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, lights)
        }
    }

    /** Kaleidoscope's bytes: each fragment's light (every frame) into the lights texture, and when
     *  they come the glass: the cuts (cos, sin, offset, 0; 36 a chamber) into the town texture and
     *  the sorted fragment codes (int32, 512 a chamber) into the ids texture. */
    private fun uploadGlass(f: FrameBuf) {
        val b = f.bytes ?: return
        val v = f.fvals ?: return
        val k = max(0, v[5].toInt())
        val cuts = 4 * 36 * 16
        val codes = 4 * 512 * 4
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        if (b.size >= k + cuts + codes) {
            val c = ByteBuffer.allocateDirect(cuts).order(ByteOrder.nativeOrder())
            c.put(ByteBuffer.wrap(b, k, cuts).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer().let { fb ->
                val tmp = ByteBuffer.allocate(cuts).order(ByteOrder.nativeOrder())
                while (fb.hasRemaining()) tmp.putFloat(fb.get())
                tmp.array()
            }).position(0)
            c.asFloatBuffer().get(kalCuts)
            val ib = ByteBuffer.allocateDirect(codes).order(ByteOrder.nativeOrder())
            val src = ByteBuffer.wrap(b, k + cuts, codes).order(ByteOrder.LITTLE_ENDIAN).asIntBuffer()
            while (src.hasRemaining()) ib.putInt(src.get())
            ib.position(0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[1])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R32I, 512, 4, 0,
                GLES30.GL_RED_INTEGER, GLES30.GL_INT, ib)
        }
        if (k > 0 && b.size >= k) {
            val rows = (k + 255) / 256
            val lights = ByteBuffer.allocateDirect(rows * 256).order(ByteOrder.nativeOrder())
            lights.put(b, 0, k).position(0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[2])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R8, 256, rows, 0,
                GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, lights)
        }
    }

    /** Valentine's outline, when it comes: the big heart's radius at 1024 angles (R32F) into the
     *  town texture. */
    private fun uploadOutline(f: FrameBuf) {
        val b = f.bytes ?: return
        if (b.size < 1024 * 4) return
        val buf = ByteBuffer.allocateDirect(1024 * 4).order(ByteOrder.nativeOrder())
        val src = ByteBuffer.wrap(b, 0, 1024 * 4).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        while (src.hasRemaining()) buf.putFloat(src.get())
        buf.position(0)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 4)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[0])
        GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R32F, 1024, 1, 0,
            GLES30.GL_RED, GLES30.GL_FLOAT, buf)
    }

    /** A scene's float table (Night Train's skylines and streaks) into the town texture, R32F,
     *  1024 wide, row by row. Sent once per size: a frame with no bytes keeps the last one. */
    private fun uploadTable(f: FrameBuf) {
        val b = f.bytes ?: return
        val n = b.size / 4
        if (n <= 0) return
        val rows = (n + 1023) / 1024
        val buf = ByteBuffer.allocateDirect(rows * 1024 * 4).order(ByteOrder.nativeOrder())
        val src = ByteBuffer.wrap(b, 0, n * 4).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        while (src.hasRemaining()) buf.putFloat(src.get())
        while (buf.hasRemaining()) buf.putFloat(0f)
        buf.position(0)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 4)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[0])
        GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R32F, 1024, rows, 0,
            GLES30.GL_RED, GLES30.GL_FLOAT, buf)
    }

    /** A row of floats (Retro's spectrum, a level a column) into the town texture, R32F. */
    /** A styled-cells mode's shapes and colours: two bytes a cell, [w] by [h], the top row first. */
    private fun uploadStyled(f: FrameBuf, w: Int, h: Int) {
        val b = f.bytes ?: return
        if (w <= 0 || h <= 0 || b.size < w * h * 2) return
        val buf = ByteBuffer.allocateDirect(w * h * 2).order(ByteOrder.nativeOrder())
        buf.put(b, 0, w * h * 2)
        buf.position(0)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[0])
        GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RG8, w, h, 0,
            GLES30.GL_RG, GLES30.GL_UNSIGNED_BYTE, buf)
    }

    /** A styled-cells mode's words into [textTex]: each text cell's atlas slot and colour. */
    private fun uploadText(f: FrameBuf, i: Input): Boolean {
        val v = f.fvals ?: return false
        val b = f.bytes ?: return false
        val w = v[0].toInt()
        val h = v[1].toInt()
        val n = w * h
        if (w <= 0 || h <= 0 || b.size < n * 4) return false
        ensureAtlas(i)
        val need = n * 4
        if (cellsBuf.capacity() < need) cellsBuf = ByteBuffer.allocateDirect(need).order(ByteOrder.nativeOrder())
        cellsBuf.clear()
        var any = false
        for (k in 0 until n) {
            val code = (b[n * 2 + k * 2].toInt() and 0xFF) or ((b[n * 2 + k * 2 + 1].toInt() and 0xFF) shl 8)
            val slot = if (code > 32) slotFor(code) else 0
            if (slot > 0) any = true
            cellsBuf.put((slot and 0xFF).toByte())
            cellsBuf.put(((slot shr 8) and 0xFF).toByte())
            cellsBuf.put(b[k * 2 + 1])
            cellsBuf.put(0xFF.toByte())
        }
        cellsBuf.position(0)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, textTex)
        GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RGBA8, w, h, 0,
            GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, cellsBuf)
        textW = w
        textH = h
        return any
    }

    /** The words over the picture, blended, at the viewport already set. */
    private fun drawText(dim: Float, turn: Int) {
        GLES30.glEnable(GLES30.GL_BLEND)
        GLES30.glBlendFunc(GLES30.GL_SRC_ALPHA, GLES30.GL_ONE_MINUS_SRC_ALPHA)
        GLES30.glUseProgram(textProg)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, textTex)
        GLES30.glUniform1i(loc(textProg, "uCells"), 0)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE1)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, palTex)
        GLES30.glUniform1i(loc(textProg, "uPal"), 1)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE2)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, atlasTex)
        GLES30.glUniform1i(loc(textProg, "uAtlas"), 2)
        GLES30.glUniform2f(loc(textProg, "uGrid"), textW.toFloat(), textH.toFloat())
        GLES30.glUniform2f(loc(textProg, "uSlot"), slotW.toFloat(), slotH.toFloat())
        GLES30.glUniform2f(loc(textProg, "uAtlasSize"), atlasW.toFloat(), atlasH.toFloat())
        GLES30.glUniform1f(loc(textProg, "uSlotCols"), slotCols.toFloat())
        GLES30.glUniform1f(loc(textProg, "uDim"), dim)
        GLES30.glUniform1i(loc(textProg, "uTurn"), turn)
        GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)
        GLES30.glDisable(GLES30.GL_BLEND)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
    }

    /** The JP LED panel's bulbs: a byte each, [w] columns by [nb] bulbs, bulb 0 at the bottom. */
    private fun uploadLed(f: FrameBuf, w: Int, nb: Int) {
        val b = f.bytes ?: return
        if (w <= 0 || nb <= 0 || b.size < w * nb) return
        val buf = ByteBuffer.allocateDirect(w * nb).order(ByteOrder.nativeOrder())
        buf.put(b, 0, w * nb)
        buf.position(0)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 1)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[0])
        GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R8, w, nb, 0,
            GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, buf)
    }

    private fun uploadRow(f: FrameBuf, n: Int) {
        val b = f.bytes ?: return
        if (n <= 0 || b.size < n * 4) return
        val buf = ByteBuffer.allocateDirect(n * 4).order(ByteOrder.nativeOrder())
        val src = ByteBuffer.wrap(b, 0, n * 4).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        while (src.hasRemaining()) buf.putFloat(src.get())
        buf.position(0)
        GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 4)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, skyTex[0])
        GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R32F, n, 1, 0,
            GLES30.GL_RED, GLES30.GL_FLOAT, buf)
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
        // A frame without cells (a scene's, caught on the way in or out of one) has nothing here.
        if (f.codes.size < n) return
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
        monoTypeface?.let { face ->
            monoPaint.typeface = face
            monoPaint.textSize = i.textSize
            monoPaint.textScaleX = 1f
            val natural = monoPaint.measureText("M")
            monoPaint.textScaleX = if (natural > 0f) i.cellW / natural else i.squeeze
        }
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
            val paint = when {
                monoTypeface != null && code in 0x21 until 0x0500 && monoPaint.hasGlyph(text) -> monoPaint
                textPaint.hasGlyph(text) -> textPaint
                else -> fallbackPaint
            }
            val adv = paint.measureText(text)
            paint.getTextBounds(text, 0, text.length, inkBox)
            val fm = paint.fontMetrics
            var x = (w - adv) / 2f
            val inkW = inkBox.width().toFloat()
            if (inkW <= w) {
                if (x + inkBox.right > w) x = w - inkBox.right
                if (x + inkBox.left < 0f) x = -inkBox.left.toFloat()
            } else {
                x = (w - inkW) / 2f - inkBox.left
            }
            c.drawText(text, x, (h - (fm.descent - fm.ascent)) / 2f - fm.ascent, paint)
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
                code == 0x25CF || code == 0x2B24 -> c.drawCircle(w / 2f, h / 2f, min(w, h) * 0.42f, p)
                code == 0x2022 -> c.drawCircle(w / 2f, h / 2f, min(w, h) * 0.22f, p)
                code == 0x2580 -> c.drawRect(0f, 0f, w, h / 2f, p)
                code in 0x2581..0x2588 -> c.drawRect(0f, h * (1f - (code - 0x2580) / 8f), w, h, p)
                code in 0x2589..0x258F -> c.drawRect(0f, 0f, w * (0x2590 - code) / 8f, h, p)
                code == 0x2590 -> c.drawRect(w / 2f, 0f, w, h, p)
                code in 0x2591..0x2593 -> { p.alpha = 64 * (code - 0x2590); c.drawRect(0f, 0f, w, h, p) }
                code == 0x2594 -> c.drawRect(0f, 0f, w, h / 8f, p)
                code == 0x2595 -> c.drawRect(w * 7f / 8f, 0f, w, h, p)
                code in 0x2596..0x259F -> {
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
        /** The GPU and its GL version, read when the surface is made; the doctor shows it. */
        @Volatile var glInfo = ""

        /** GPU scene ids this GPU could not build, set when the surface is made: the engine draws
         *  those in cells instead. */
        @Volatile var gpuFailed: Set<Int> = emptySet()

        /** The full-screen triangle every field pass draws with (also [TrailsGpu]). */
        const val VS = """#version 300 es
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

        /** Python's scenes.XC_GPU_FLOATS: 24 head, 16 flashes, 16 bands. */
        const val XC_FLOATS = 56

        /** Screen pixels a dot, for a GPU field mode. */
        const val GPU_DOT_PX = 2

        /** Fragments a GPU scene starts at, whatever the screen (2.2 M: the tablet's 2560x1536 at
         *  1.34 px a dot, a 1080p phone at one pixel a dot); its cost then steers it. */
        const val START_PIXELS = 2.2e6
        const val MIN_DOT_PX = 1f
        const val MAX_DOT_PX = 3f

        /** A GPU scene's pass may take this share of a frame at the chosen rate (2.5 to 7 ms; the tablet held 60 fps at 10). */
        const val GPU_SHARE = 0.4
        const val STEER_EVERY = 30
        private const val TIME_ELAPSED = 0x88BF
        private const val GPU_DISJOINT = 0x8FBB

        /** What the last timed GPU scene pass cost and its dot size, for the stats line. */
        @Volatile var lastGpuMs = 0.0
        @Volatile var lastDotPx = 0f

        /** The surface's size in pixels, for the engine's choice of a texel scene's design size. */
        @Volatile var viewPxW = 0
        @Volatile var viewPxH = 0

        /** Floats in a Lanterns frame (spektr_audio.modes.lanterns.GPU_FLOATS). */
        const val LANTERNS_FLOATS = 97

        /** Floats in a Breakers frame (spektr_audio.modes.breakers.GPU_FLOATS). */
        const val BREAKERS_FLOATS = 135

        /** Floats in a Lighthouse frame (spektr_audio.modes.lighthouse.GPU_FLOATS). */
        const val LIGHTHOUSE_FLOATS = 217

        /** Floats in a Skyline frame (spektr_audio.modes.skyline.GPU_FLOATS); its id. */
        const val SKYLINE_FLOATS = 81
        const val SKYLINE_ID = 4

        /** Scenes drawn at the size the engine built them, one texel a dot. */
        val OWN_SIZE_SCENES = setOf(SKYLINE_ID)

        /** Skyline: the town from its textures one texel a dot (built by
         *  spektr_audio.modes.skyline at the size it is drawn), the windows' light, the masts' lamps,
         *  the plane and the traffic from the floats; stars and grain by a hash.
         *  tests/test_skyline_gpu.py runs a numpy copy of this shader on the same bytes. */
        private const val SKYLINE_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[81];
uniform sampler2D uTown;
uniform sampler2D uIds;
uniform sampler2D uWin;
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) {
    return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0;
}
void main() {
    float dc = uP[0], dr = uP[1], unit = uP[3], t = uP[4];
    ivec2 ip = ivec2(gl_FragCoord.xy);
    float col = float(ip.x), row = float(ip.y);
    vec4 town = texelFetch(uTown, ip, 0);
    bool land = town.a > 0.5;
    // The sky: the glow behind the town (the chord), a few stars; then the town itself.
    float heat = max(town.g * uP[5], town.r);
    if (!land && row < dr * 0.5) {
        uvec2 c = uvec2(ip);
        if (h01(c, 7u) < 0.0012) heat = 0.2 + 0.1 * sin(h01(c, 11u) * 6.2832 + t * 1.7);
    }
    // A window is a whole square: its light, and lit while it is above the dark level.
    vec2 idv = texelFetch(uIds, ip, 0).rg;
    int id = int(idv.r * 255.0 + 0.5) + 256 * int(idv.g * 255.0 + 0.5);
    float shine = 0.0;
    if (id > 0) {
        int k = id - 1;
        shine = texelFetch(uWin, ivec2(k % 256, k / 256), 0).r;
        heat = shine;
    }
    // The masts' lamps, swollen by the blink; the plane; the traffic.
    heat = max(heat, town.b * uP[6]);
    float px = uP[7], py = uP[8];
    if (px >= 0.0 && px < dc - unit && row >= py && row < py + unit && col >= px && col < px + 2.0 * unit) heat = uP[9];
    float tail = uP[10];
    for (int k = 0; k < 12; k++) {
        float x = uP[16 + 4 * k], r0 = uP[17 + 4 * k];
        bool right = uP[18 + 4 * k] > 0.5;
        if (row < r0 || row >= r0 + unit) continue;
        float a = right ? x - tail : x + 1.0;
        if (col >= max(0.0, a) && col < min(dc, a + tail)) {
            float i = col - a;
            float f = 0.12 + 0.48 * (right ? i : tail - 1.0 - i) / max(1.0, tail - 1.0);
            heat = max(heat, f);
        }
        if (x >= 0.0 && x < dc && col >= max(0.0, x - unit) && col < x + unit) heat = 1.0;
    }
    bool lit = id > 0 ? shine > uP[12] : h01(uvec2(ip), 3u) < heat * 1.7;
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? uP[64 + q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Static Shooting Star frame (spektr_audio.modes.cosmos.GPU_FLOATS); its id. */
        const val STAR_FLOATS = 513
        const val STAR_ID = 5
        /** Shooting Star: STAR_FS again, its head's scene flag 0 (no ridge, no glow). */
        const val SHOOT_ID = 7

        /** Static Shooting Star, one fragment a dot, at the screen's own detail: the ridge, the
         *  chord's glow and the stars from formulas and a hash; each meteor's trail as a line whose
         *  light is the time since its head passed. tests/test_static_shooting_star_gpu.py runs a
         *  numpy copy of this shader. */
        private const val STAR_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[129];
uniform vec2 uOut;
out vec4 o;
float P(int i) { return uQ[i >> 2][i & 3]; }
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) {
    return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0;
}
void main() {
    float dc = P(0), dr = P(1), t = P(2), lift = P(3), warm = P(4), top = P(5), drive = P(7);
    int n = int(P(6));
    bool scene = P(8) > 0.5;
    vec2 p = floor(gl_FragCoord.xy);
    uvec2 pu = uvec2(p);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float row = floor(Y + 0.5), col = floor(X + 0.5);
    float grain = h01(pu, 9u);

    // The ridge: two ranges of hills in one line.
    float u = X / max(1.0, dc - 1.0);
    float ridge = min(dr * (0.86 - 0.05 * sin(u * 5.3 + 0.8) - 0.03 * sin(u * 13.0 + 2.1)
        - 0.012 * sin(u * 37.0)), dr - 2.0);
    if (!scene) ridge = 1e9;
    bool land = Y >= ridge;

    float field = 0.0;
    // The stars, one in about 260 design dots: a round dot with a soft halo, so a star is as big
    // as the terminal's at any detail; each flashes now and then and settles over a few tenths.
    {
        uvec2 cell = uvec2(ivec2(col, row) + 8192);
        if (h01(cell, 1u) < 1.0 / 260.0 && Y < ridge - 1.0) {
            vec2 at = vec2(col, row) + (vec2(h01(cell, 3u), h01(cell, 4u)) - 0.5) * 0.3;
            float d = length(vec2(X, Y) - at);
            float mag = pow(0.1 + 0.9 * h01(cell, 2u), 2.2);
            float gain = 1.0, fall = 1.0;
            uint tick = uint(max(0.0, floor(t * 10.0)));
            for (uint k = 0u; k < 6u; k++) {
                if (tick >= k && h01(cell, (tick - k) * 7u + 101u) < 0.055 + 0.06 * drive) {
                    gain = 1.0 + (0.04 + 0.24 * h01(cell, (tick - k) * 7u + 102u)) * fall;
                    break;
                }
                fall *= 0.52;
            }
            float shape = d <= 0.45 ? 1.0 : 0.35 * smoothstep(1.1, 0.45, d);
            field = max(field, clamp(mag * gain * lift, 0.0, 1.0) * shape);
        }
    }

    // The meteors: a trail is a line behind the head, dimmer the longer ago the head was there.
    float trail = 0.0;
    for (int k = 0; k < 40; k++) {
        if (k >= n) break;
        int b = 16 + 12 * k;
        float hy = P(b), hx = P(b + 1), uy = P(b + 2), ux = P(b + 3), sp = P(b + 4);
        float since = P(b + 5), len = P(b + 6), bright = P(b + 7), fade = P(b + 8), hw = P(b + 9);
        int flags = int(P(b + 10));
        float last = P(b + 11);
        float ry = Y - hy, rx = X - hx;
        if (len > 0.0) {
            float mx = max(abs(ux), abs(uy));
            float along = -(rx * ux + ry * uy);
            float across = ry * ux - rx * uy;
            if (along * mx >= -0.5 && (along - len) * mx <= 0.5) {
                float v = bright * exp(-(since + clamp(along, 0.0, len) / sp) / fade);
                if ((flags & 2) != 0) v = min(v, 1.0);
                v *= hw;
                if (abs(across) < 0.5 * mx) trail = max(trail, v);
                if ((flags & 1) != 0 && v > 0.62 && abs(across - 1.0) < 0.5 * mx) trail = max(trail, 0.9 * v);
            }
        }
        float ky = row - floor(hy + 0.5), kx = col - floor(hx + 0.5);
        if ((flags & 4) != 0) {
            if (ky == 0.0 && kx == 0.0) field = max(field, last);
            if ((flags & 1) != 0 && last > 0.5 && abs(ky) + abs(kx) == 1.0) field = max(field, 0.5 * last);
        }
        if ((flags & 8) != 0) {
            float full = max(2.0, min(dr, dc) * 0.04);
            float r = full * sqrt(sin(3.14159265 * last)) * (0.55 + 0.45 * cos(last * 6.2831853 * 3.0));
            float arm = floor(r);
            float a = max(abs(ky), abs(kx));
            float tv = 1.0 - 0.7 * a / max(r, 1.0);
            if (a <= arm) {
                if (kx == 0.0 || ky == 0.0) field = max(field, tv);
                else if (abs(ky) == abs(kx) && a <= r * 0.45) field = max(field, 0.7 * tv);
            }
        }
    }
    if (trail < 0.55 && trail < 0.04 + (0.55 - 0.04) * grain) trail = 0.0;
    field = max(field, trail);

    // The ground: the chord's glow behind the ridge, thinning upward; the ridge one faint line.
    if (scene && warm > 0.02 && row >= top && !land) {
        float v = exp(-max(ridge - Y, 0.0) / (dr * 0.09)) * 0.75 * warm;
        if (grain < v) field = max(field, 0.1 + 0.5 * v);
    }
    if (land) field = 0.0;
    if (scene && abs(Y - ridge) < 0.5) field = 0.2 + 0.35 * warm;
    bool lit = field > 0.04;
    int q = int(floor(clamp(field, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? P(496 + q) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Vinyl frame (spektr_audio.modes.lofi.VINYL_GPU_FLOATS); its id. */
        const val VINYL_FLOATS = 49
        const val VINYL_ID = 6

        /** Vinyl, one fragment a dot, at the screen's own detail: the grooves, each a spiral lit by
         *  its band, the label, dust by a hash, the glint and the arm.
         *  tests/test_vinyl_gpu.py runs a numpy copy of this shader. */
        private const val VINYL_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[49];
uniform vec2 uOut;
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) {
    return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0;
}
void main() {
    float dc = uP[0], dr = uP[1], cx = uP[2], cy = uP[3], xs = uP[4];
    float discR = uP[5], labelR = uP[6], holeR = uP[7], spin = uP[8], warm = uP[9];
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float dx = (X - cx) * xs, dy = Y - cy;
    float dist = sqrt(dx * dx + dy * dy);
    float ang = atan(dy, dx);
    if (ang < 0.0) ang += 6.2831853;
    float turn = ang / 6.2831853;
    bool onDisc = dist <= discR;
    float heat = 0.0;
    // The grooves: a spiral every 2.6 dots, wobbling with the warmth, lit where its band is loud.
    if (onDisc && dist > labelR) {
        float g = sin(dist * 0.35 - spin * 3.0) * (warm * 2.2 / 2.6) + dist / 2.6 - labelR / 2.6;
        g -= floor(g);
        int band = clamp(int((dist - labelR) / max(discR - labelR, 1e-6) * 14.0), 0, 13);
        float lv = uP[16 + band];
        heat = g < 0.16 + 0.34 * lv ? 0.12 + 0.8 * lv : 0.0;
    }
    if (onDisc && dist <= labelR && dist > holeR) heat = 0.35 + 0.5 * uP[10];
    if (onDisc && h01(uvec2(p), 31u) < 0.0035) heat = max(heat, 0.55);
    float lo = uP[12], hi = uP[13];
    bool glint = lo < hi ? (turn >= lo && turn < hi) : (turn >= lo || turn < hi);
    if (onDisc && dist > holeR && glint) heat = max(heat, 0.8 + 0.2 * uP[11]);
    float ad = abs(turn - 0.08);
    ad = min(ad, 1.0 - ad);
    if (ad < 0.006 && dist > labelR * 0.55 && dist < discR * 1.03) heat = max(heat, 0.45 + 0.4 * warm);
    heat = clamp(heat, 0.0, 1.0);
    int q = int(floor(heat * 16.0 + 0.5));
    o = vec4(heat > 0.03 ? uP[32 + q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Supernova frame (spektr_audio.modes.cosmos.NOVA_GPU_FLOATS); its id. */
        const val NOVA_FLOATS = 33
        const val NOVA_ID = 8

        /** Supernova, one fragment a dot, at the screen's own detail: the galaxy's faint band and the
         *  stars by a hash, then the event: a flash with four spikes, a shell with gaps, the remnant.
         *  tests/test_supernova_gpu.py runs a numpy copy of this shader. */
        private const val NOVA_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[33];
uniform vec2 uOut;
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) {
    return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0;
}
void main() {
    float dc = uP[0], dr = uP[1], t = uP[2], lift = uP[3], drive = uP[4], ang = uP[5], sigma = uP[6];
    vec2 p = floor(gl_FragCoord.xy);
    uvec2 pu = uvec2(p);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float row = floor(Y + 0.5), col = floor(X + 0.5);

    // The galaxy: a faint grainy band across the middle.
    float dperp = abs((X - dc * 0.5) * sin(ang) - (Y - dr * 0.5) * cos(ang));
    float band = exp(-(dperp * dperp) / (2.0 * sigma * sigma));
    band = h01(pu, 556u) < 0.18 ? band * (0.35 + 0.65 * h01(pu, 555u)) * 0.11 : 0.0;
    float field = band > 0.04 ? band : 0.0;

    // The stars, one in about 300 design dots: a round dot with a soft halo, so a star is as big
    // as the terminal's at any detail; each flashes now and then and settles over a few tenths.
    {
        uvec2 cell = uvec2(ivec2(col, row) + 8192);
        if (h01(cell, 1u) < 1.0 / 300.0) {
            vec2 at = vec2(col, row) + (vec2(h01(cell, 3u), h01(cell, 4u)) - 0.5) * 0.3;
            float d = length(vec2(X, Y) - at);
            float mag = pow(0.15 + 0.85 * h01(cell, 2u), 2.2);
            float gain = 1.0, fall = 1.0;
            uint tick = uint(max(0.0, floor(t * 10.0)));
            for (uint k = 0u; k < 6u; k++) {
                if (tick >= k && h01(cell, (tick - k) * 7u + 101u) < 0.055 + 0.06 * drive) {
                    gain = 1.0 + (0.04 + 0.24 * h01(cell, (tick - k) * 7u + 102u)) * fall;
                    break;
                }
                fall *= 0.52;
            }
            float shape = d <= 0.45 ? 1.0 : 0.35 * smoothstep(1.1, 0.45, d);
            field = max(field, clamp(mag * gain * lift, 0.0, 1.0) * shape);
        }
    }

    // The event.
    if (uP[7] > 0.5) {
        float age = uP[8], s = uP[9];
        float dx = X - uP[10], dy = Y - uP[11];
        float dist = sqrt(dx * dx + dy * dy);
        if (age < 0.3) {
            float f = 1.0 - age / 0.3;
            if (dist <= 1.5 + 11.0 * (age / 0.3)) field = max(field, min(1.0, 0.85 + 0.15 * s));
            float span = dc * 0.09 * f;
            bool spike = (abs(dx) < span && abs(dy) < 0.9) || (abs(dy) < span && abs(dx) < 0.9);
            if (spike) field = max(field, 0.7 * f * (0.6 + 0.4 * s));
            field = min(field + 0.1 * f, 1.0);
        }
        if (age < 5.5) {
            float frac = age / 5.5;
            float radius = 0.085 * min(dr, dc) * age;
            float width = max(1.1, 2.6 * (1.0 - frac));
            if (abs(dist - radius) <= width && h01(pu, uint(uP[12]) + 900u) < 0.72)
                field = max(field, s * pow(1.0 - frac, 1.4) * 0.95);
        }
        float glow = 0.9 * exp(-age / 6.0) * s;
        if (glow > 0.04 && dist <= 2.2) field = max(field, glow);
    }
    int q = int(floor(clamp(field, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(field > 0.04 ? uP[16 + q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Constellations frame (spektr_audio.modes.cosmos.CHART_GPU_FLOATS); its id. */
        const val CHART_FLOATS = 321
        const val CHART_ID = 9

        /** Star Trails: not a shader of its own but [TrailsGpu]'s passes. */
        /** Frames in a row that may throw before the renderer gives up for the session. */
        private const val GIVE_UP_FRAMES = 30

        const val TRAILS_ID = 10

        /** The points path's scenes ([PointsGpu]): Snow. */
        const val SNOW_ID = 11
        const val RAIN_ID = 12
        const val EMBER_ID = 13
        const val WARP_ID = 24
        const val STORMS_ID = 30
        const val SPIDER_ID = 41
        const val HIGAN_ID = 42
        val POINTS_IDS = setOf(SNOW_ID, RAIN_ID, EMBER_ID, WARP_ID, STORMS_ID, SPIDER_ID, HIGAN_ID)

        /** Constellations, one fragment a dot, at the screen's own detail: each star a round dot on
         *  its design dot (which star from uIds, its light from uWin), the lines between them as
         *  thin straight strokes, their ends a little brighter.
         *  tests/test_constellations_gpu.py runs a numpy copy of this shader. */
        private const val CHART_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[81];
uniform vec2 uOut;
uniform sampler2D uIds;
uniform sampler2D uWin;
out vec4 o;
float P(int i) { return uQ[i >> 2][i & 3]; }
void main() {
    float dc = P(0), dr = P(1);
    int lines = int(P(3));
    // Thin (head slot 4, the bridge's GPU_THIN): lines that many times thinner, stars the root
    // of it smaller; the chart itself (its stars, where they sit) is the same.
    float thin = max(1.0, P(4));
    float rs = 0.5 / sqrt(thin);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float row = floor(Y + 0.5), col = floor(X + 0.5);
    float field = 0.0;
    // A star: round, on its own design dot.
    if (col >= 0.0 && row >= 0.0 && col < dc && row < dr) {
        vec2 idv = texelFetch(uIds, ivec2(col, row), 0).rg;
        int id = int(idv.r * 255.0 + 0.5) + 256 * int(idv.g * 255.0 + 0.5);
        if (id > 0 && length(vec2(X - col, Y - row)) <= rs) {
            int k = id - 1;
            field = texelFetch(uWin, ivec2(k % 256, k / 256), 0).r;
        }
    }
    for (int k = 0; k < 36; k++) {
        if (k >= lines) break;
        // A line is two whole vec4s: its ends, then its weight.
        vec4 e = uQ[4 + 2 * k];
        float x0 = e.x, y0 = e.y, x1 = e.z, y1 = e.w;
        if (X < min(x0, x1) - 1.0 || X > max(x0, x1) + 1.0 || Y < min(y0, y1) - 1.0 || Y > max(y0, y1) + 1.0) continue;
        float w = uQ[5 + 2 * k].x;
        vec2 d = vec2(x1 - x0, y1 - y0);
        float len = length(d);
        if (len > 0.0) {
            vec2 u = d / len;
            float mx = max(abs(u.x), abs(u.y));
            float along = (X - x0) * u.x + (Y - y0) * u.y;
            float across = (Y - y0) * u.x - (X - x0) * u.y;
            if (along * mx >= -0.5 && (along - len) * mx <= 0.5 && abs(across) < 0.5 * mx / thin) field = max(field, w);
        }
        // Its two stars, brighter while it is up.
        if (length(vec2(X - x0, Y - y0)) <= rs || length(vec2(X - x1, Y - y1)) <= rs) field = max(field, min(1.0, w + 0.2));
    }
    int q = int(floor(clamp(field, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(field > 0.04 ? P(304 + q) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Plasma frame (spektr_audio.modes.field_spectral.PLASMA_GPU_FLOATS); its id. */
        const val PLASMA_FLOATS = 33
        const val PLASMA_ID = 14

        /** Plasma at the screen's own detail: four waves, the colour steps blended by a fine noise.
         *  tests/test_plasma_gpu.py runs a numpy copy of this shader. */
        private const val PLASMA_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[33];
uniform vec2 uOut;
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
void main() {
    float dc = uP[0], dr = uP[1], t = uP[2], lows = uP[3], mids = uP[4], highs = uP[5], energy = uP[6];
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float x = X / max(1.0, dc - 1.0), y = Y / max(1.0, dr - 1.0);
    float r = sqrt((x - 0.5) * (x - 0.5) * 2.2 + (y - 0.5) * (y - 0.5)) * 7.0;
    float ph = t * 2.2 * (0.4 + highs * 2.0);
    float v = sin(r - ph) + sin(2.0 * x + 2.0 * y + t * 0.9);
    v += sin((x * 3.0 + t * 0.7) * (1.0 + lows * 1.4));
    v += sin((y * 2.5 - t * 0.5) * (1.0 + mids * 1.2));
    float field = clamp((v + 4.0) * 0.125 * (0.35 + energy * 1.5), 0.0, 1.0);
    uvec2 q = uvec2(p);
    float n = float(pcg(q.x + pcg(q.y + 31u)) & 0xFFFFu) / 65536.0;
    int k = clamp(int(floor(field * 16.0 + n)), 0, 16);
    o = vec4(uP[16 + k] / 255.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Chladni frame (spektr_audio.modes.field_chladni.CHLADNI_GPU_FLOATS); the
         *  three plates share one shader, the variant in the head. */
        const val CHLADNI_FLOATS = 33
        const val CHLADNI_ID = 15
        const val CHLADNI_FLOW_ID = 16
        const val CHLADNI_EXTREME_ID = 17

        /** The Chladni plates at the screen's own detail: the nodal lines of two plate modes (turned
         *  for Flow and Extreme, a harmonic mixed in for Extreme), continuous where the terminal
         *  rounds them to 12 or 8 steps, the colour steps blended by a fine noise.
         *  tests/test_chladni_gpu.py runs a numpy copy of this shader. */
        private const val CHLADNI_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[33];
uniform vec2 uOut;
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float plate(float m, float n, float ax, float by, float cs, float sn) {
    const float PI = 3.14159265;
    float mx = sin(m * PI * (cs * ax - sn * by) + m * PI * 0.5);
    float my = sin(m * PI * (sn * ax + cs * by) + m * PI * 0.5);
    float nx = sin(n * PI * (cs * ax - sn * by) + n * PI * 0.5);
    float ny = sin(n * PI * (sn * ax + cs * by) + n * PI * 0.5);
    return mx * ny - nx * my;
}
void main() {
    float dc = uP[0], dr = uP[1], m = uP[3], n = uP[4], cs = uP[5], sn = uP[6], sharp = uP[7];
    int variant = int(uP[2] + 0.5);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float z;
    if (variant == 0) {
        float x = (X + 0.5) / dc, y = (Y + 0.5) / dr;
        const float PI = 3.14159265;
        z = sin(m * PI * x) * sin(n * PI * y) - sin(n * PI * x) * sin(m * PI * y);
    } else {
        float ax = X / max(1.0, dc - 1.0) - 0.5, by = Y / max(1.0, dr - 1.0) - 0.5;
        z = plate(m, n, ax, by, cs, sn);
        if (uP[10] > 0.0) z = z * (1.0 - uP[10]) + plate(uP[8], uP[9], ax, by, cs, sn) * uP[10];
    }
    float nodal = clamp(1.0 - abs(z) * sharp, 0.0, 1.0);
    nodal *= nodal;
    uvec2 q = uvec2(p);
    float noise = float(pcg(q.x + pcg(q.y + 53u)) & 0xFFFFu) / 65536.0;
    int k = clamp(int(floor(nodal * 16.0 + noise)), 0, 16);
    o = vec4(uP[16 + k] / 255.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Kaleidoscope frame (spektr_audio.modes.field_kaleidoscope.KAL_GPU_FLOATS). */
        const val KAL_FLOATS = 33
        const val KAL_ID = 18

        /** Kaleidoscope at the screen's own detail: each pixel folded into its mirrored wedge, then
         *  the glass made here from its 36 cuts (uCut: cos, sin, offset per cut, 36 a chamber),
         *  so a fragment's edge is a straight line at any detail; its number found by a binary search
         *  of the chamber's sorted codes (uIds), its light in uWin. Continuous where the terminal
         *  rounds to 32 levels, the colour steps blended. tests/test_kaleidoscope_gpu.py runs a numpy
         *  copy of this shader. */
        private const val KAL_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[33];
uniform vec2 uOut;
uniform vec4 uCut[144];
uniform highp isampler2D uIds;
uniform sampler2D uWin;
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
void main() {
    float dc = uP[0], dr = uP[1], k = uP[2], spin = uP[3];
    int chamber = int(uP[4] + 0.5);
    int n = int(uP[5] + 0.5);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float cx = (dc - 1.0) * 0.5, cy = (dr - 1.0) * 0.5;
    float dx = abs(X - cx) * (cy / max(cx, 1.0)), dy = Y - cy;
    float ang = atan(dy, dx);
    if (ang < 0.0) ang += 6.2831853;
    float turn = ang / 6.2831853;
    float r = sqrt(dx * dx + dy * dy) / max(cy - 1.0, 1.0);
    float rr = min(r / 1.45, 1.0) * 0.8 + 0.2;
    float wedge = turn * k;
    float m = floor(wedge);
    float u = wedge - m;
    if (mod(m, 2.0) > 0.5) u = 1.0 - u;
    float src = fract(u * min(0.5, 2.0 / k) + spin / 6.2831853);
    float gx = rr * cos(src * 6.2831853), gy = rr * sin(src * 6.2831853);
    int code = 0;
    int c0 = chamber * 36;
    for (int i = 0; i < 36; i++) {
        vec4 c = uCut[c0 + i];
        code = (code << 1) | (gx * c.x + gy * c.y > c.z ? 1 : 0);
    }
    int lo = 0, hi = max(n - 1, 0);
    for (int i = 0; i < 10; i++) {
        if (lo >= hi) break;
        int mid = (lo + hi) / 2;
        if (texelFetch(uIds, ivec2(mid, chamber), 0).r < code) lo = mid + 1; else hi = mid;
    }
    float bright = texelFetch(uWin, ivec2(lo % 256, lo / 256), 0).r;
    float field = clamp((bright - uP[6]) / max(uP[7] - uP[6], 0.05), 0.0, 1.0) * uP[8];
    uvec2 q = uvec2(p);
    float nz = float(pcg(q.x + pcg(q.y + 61u)) & 0xFFFFu) / 65536.0;
    int s = clamp(int(floor(clamp(field, 0.0, 1.0) * 16.0 + nz)), 0, 16);
    o = vec4(uP[16 + s] / 255.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Valentine frame (spektr_audio.modes.field_hearts.VAL_GPU_FLOATS); its id. */
        const val VAL_FLOATS = 129
        const val VAL_ID = 19

        /** Valentine at the screen's own detail: the big heart from its outline (uTown, its radius
         *  at 1024 angles, read between them), brighter toward its middle; the small hearts as the
         *  heart curve itself. tests/test_valentine_gpu.py runs a numpy copy of this shader. */
        private const val VAL_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[33];
uniform vec2 uOut;
uniform sampler2D uTown;
out vec4 o;
float P(int i) { return uQ[i >> 2][i & 3]; }
void main() {
    float dc = P(0), dr = P(1), scale = P(2);
    int n = int(P(3));
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float cx = (dc - 1.0) * 0.5, cy = (dr - 1.0) * 0.5;
    float gx = (X - cx) / max(cx, 1.0), gy = (cy - Y) / max(cy, 1.0);
    float w = gy + 0.05;
    float a = (atan(w, gx) + 3.14159265) / 6.2831853 * 1024.0;
    float a0 = floor(a);
    float f = a - a0;
    int i0 = int(mod(a0, 1024.0));
    float rh = mix(texelFetch(uTown, ivec2(i0, 0), 0).r, texelFetch(uTown, ivec2((i0 + 1) % 1024, 0), 0).r, f);
    float t = sqrt(gx * gx + w * w) / rh / scale;
    float field = t <= 1.0 ? 0.45 + 0.55 * (1.0 - t) : 0.0;
    for (int k = 0; k < 24; k++) {
        if (k >= n) break;
        vec4 h = uQ[4 + k];
        float sx = (gx - h.x) / h.z, sy = (gy - h.y) / h.z * 1.15;
        if (abs(sx) > 1.7 || abs(sy) > 2.0) continue;
        float q = sx * sx + sy * sy - 1.0;
        if (q * q * q - sx * sx * sy * sy * sy <= 0.0) field = max(field, 0.9);
    }
    int s = int(floor(clamp(field, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(field > 0.0 ? P(112 + s) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Locket frame (spektr_audio.modes.field_hearts.LOCKET_GPU_FLOATS); the two
         *  Lockets share one shader. */
        const val LOCKET_FLOATS = 89
        const val LOCKET_ID = 20
        const val LOCKET_BEAT_ID = 21

        /** Locket at the screen's own detail: every pixel measured in heart radii (the outline in
         *  uTown, read between angles), the rim swelling by its band, the rings by their profile
         *  (1 - d^2 or 1 - d^3) continuous where the terminal steps through a table, each as thick
         *  all the way round as on the heart's sides.
         *  tests/test_locket_gpu.py runs a numpy copy of this shader. */
        private const val LOCKET_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[23];
uniform vec2 uOut;
uniform sampler2D uTown;
out vec4 o;
float P(int i) { return uQ[i >> 2][i & 3]; }
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
void main() {
    float dc = P(0), dr = P(1), core = P(2), beat = P(3);
    int n = int(P(4));
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float cx = (dc - 1.0) * 0.5, cy = (dr - 1.0) * 0.5;
    float gx = (X - cx) / max(cx, 1.0), gy = (cy - Y) / max(cy, 1.0);
    float ang = atan(gy, gx);
    float a = (ang + 3.14159265) / 6.2831853 * 1024.0;
    float a0 = floor(a);
    int i0 = int(mod(a0, 1024.0));
    float rh = mix(texelFetch(uTown, ivec2(i0, 0), 0).r, texelFetch(uTown, ivec2((i0 + 1) % 1024, 0), 0).r, a - a0);
    float scale = sqrt(gx * gx + gy * gy) / max(rh, 1e-3);
    float turn = fract((ang + 1.5707963) / 6.2831853);
    float tpos = (1.0 - abs(turn * 2.0 - 1.0)) * 7.0;
    int t0 = int(floor(tpos));
    int t1 = min(t0 + 1, 7);
    float tf = (1.0 - cos((tpos - float(t0)) * 3.14159265)) * 0.5;
    float band = mix(P(16 + t0), P(16 + t1), tf);
    // A width in heart radii is thick on the heart's sides and thin on its lower arcs, where the
    // radii change fastest across the screen: there a ring broke up. Every distance is measured by
    // how fast the heart radii change here against a middle rate (between the sides' and the
    // top's), so a ring is about as thick all the way round.
    // The slope worked out from the formula (dFdx steps in 2 x 2 blocks and frays the edges):
    // scale = rad / rh(angle), in picture units, then in pixels across and down.
    float rad = sqrt(gx * gx + gy * gy);
    // The outline's slope, blended between neighbouring angles (one step's slope jumps at the next
    // and serrates the edge).
    float rm = texelFetch(uTown, ivec2((i0 + 1023) % 1024, 0), 0).r;
    float r0 = texelFetch(uTown, ivec2(i0, 0), 0).r;
    float r1 = texelFetch(uTown, ivec2((i0 + 1) % 1024, 0), 0).r;
    float r2 = texelFetch(uTown, ivec2((i0 + 2) % 1024, 0), 0).r;
    float drh = mix(r1 - rm, r2 - r0, a - a0) * 0.5 * (1024.0 / 6.2831853);
    vec2 dRad = vec2(gx, gy) / max(rad, 1e-4);
    vec2 dAng = vec2(-gy, gx) / max(rad * rad, 1e-6);
    vec2 slope = dRad / max(rh, 1e-3) - rad * drh * dAng / max(rh * rh, 1e-6);
    float sxp = dc / (uOut.x * max(cx, 1.0)), syp = dr / (uOut.y * max(cy, 1.0));
    float gs = length(slope * vec2(sxp, syp));
    float side = texelFetch(uTown, ivec2(512, 0), 0).r;
    float g0 = sqrt(sxp * syp) / max(side, 1e-3);
    float even = clamp(g0 / max(gs, 1e-6), 0.5, 2.0);
    float glow = 0.0;
    float rimR = core * (0.94 + 0.16 * band), rimW = 0.020 + 0.018 * beat + 0.016 * band;
    if (abs(scale - rimR) * even < rimW) glow = 0.45 + 0.30 * band + 0.25 * beat;
    for (int k = 0; k < 12; k++) {
        if (k >= n) break;
        vec4 r = uQ[6 + k];
        float d = abs(scale - r.x) * even / r.y;
        if (d < 1.0) glow = max(glow, r.z * (1.0 - (r.w > 2.5 ? d * d * d : d * d)));
    }
    uvec2 q = uvec2(p);
    float nz = float(pcg(q.x + pcg(q.y + 83u)) & 0xFFFFu) / 65536.0;
    int s = clamp(int(floor(clamp(glow, 0.0, 1.0) * 16.0 + nz)), 0, 16);
    o = vec4(glow > 0.10 ? P(72 + s) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Tunnel frame (spektr_audio.modes.scenes.TUNNEL_GPU_FLOATS); both tunnels
         *  share one shader. */
        const val TUNNEL_FLOATS = 49
        const val TUNNEL_ID = 22
        const val TUNNEL_IN_ID = 23

        /** The tunnels at the screen's own detail: the pipe's 16 spokes and its ribs, every dot's
         *  geometry worked out here from the formulas the terminal caches per size (scenes.
         *  _tunnel_geometry), the ribs widened by the band at their angle.
         *  tests/test_tunnel_gpu.py runs a numpy copy of this shader. */
        private const val TUNNEL_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[49];
uniform vec2 uOut;
out vec4 o;
void main() {
    float dc = uP[0], dr = uP[1], shift = uP[2], kick = uP[3], snare = uP[4], ring = uP[5];
    float intensity = uP[6], spin = uP[7], lo = uP[9];
    int n = int(uP[8] + 0.5);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float cx = dc * 0.5, cy = dr * 0.5;
    float s = cy / max(cx, 1.0);
    float xx = X - cx, yy = Y - cy;
    float dist = sqrt((xx * s) * (xx * s) + yy * yy);
    float ang = atan(yy, xx * s);
    if (ang < 0.0) ang += 6.2831853;
    float turn = ang / 6.2831853;
    float maxR = max(1.0, cy - 1.0);
    float safe = max(dist, 0.5);
    float near = clamp(dist / maxR, 0.0, 1.0);
    float grad = sqrt(s * s * (xx * s) * (xx * s) + yy * yy) / safe;
    float perDot = 0.55 * maxR * grad / (safe * safe);
    float cut = sqrt(1.8 * 0.55 * maxR);
    float ringFade = clamp((dist - cut) / (0.6 * cut), 0.0, 1.0);

    // The spokes: 16 lines out of the middle, thin inside a hole, the hole's edge fading in.
    int spoke = int(floor(turn * 16.0 + 0.5)) % 16;
    float k = float(spoke) * 6.2831853 / 16.0;
    float ux = cos(k) / s, uy = sin(k);
    float perp = abs(xx * uy - yy * ux) / sqrt(ux * ux + uy * uy);
    float step = 6.2831853 / 16.0;
    float hole = min(0.25 * maxR, max(0.07 * maxR, 3.0 / step));
    float dots = sqrt(xx * xx + yy * yy);
    float reachIn = spoke % 4 == 0 ? 2.5 / (4.0 * step) : (spoke % 2 == 0 ? 2.5 / (2.0 * step) : 2.5 / step);
    bool outer = perp <= 0.55 + 0.45 * near && dist > hole;
    bool inner = perp <= 0.5 && dist <= hole && dots >= reachIn;
    float edge = dots * hole / max(dist, 1e-3);
    float spokeFade = inner ? pow(clamp((dots - reachIn) / max(edge - reachIn, 1e-3), 0.0, 1.0), 1.5) : 0.0;
    float spokeValue = outer ? 0.25 + 0.35 * clamp((dist - hole) / (0.8 * maxR), 0.0, 1.0) : 0.0;

    // The ribs, travelling: as wide as the band at their angle, and the kick.
    float depth = maxR / max(dist, 0.9) * 0.55;
    float f = depth - shift;
    float centre = floor(f + 0.5);
    f = abs(f - centre);
    float pos = fract(turn + spin) * float(n);
    int b0 = int(floor(pos)) % n;
    float tm = (1.0 - cos(fract(pos) * 3.14159265)) * 0.5;
    float nrg = mix(uP[16 + b0], uP[16 + (b0 + 1) % n], tm);
    float reach = min(perDot * 1.1 * (nrg + 0.6 * kick) + perDot * (0.55 + 0.30 * near), 0.14);
    if (dist < 3.0 * cut) reach = max(reach, perDot * 0.8);
    bool rib = f <= reach && centre + shift <= 0.55 * maxR / cut;

    bool lit = rib || outer || inner;
    float shade = rib ? (nrg * 0.55 + 0.3 + 0.15 * intensity + 0.35 * ring) * (ringFade * (0.5 + 0.5 * near)) : 0.0;
    shade = max(shade, spokeValue * (1.0 + 0.8 * snare));
    shade = (lo + (1.0 - lo) * shade) * (lit ? 1.0 : 0.0);
    shade = max(shade, spokeFade * (lo + (1.0 - lo) * 0.25));
    int q = int(floor(clamp(shade, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? uP[32 + q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in an Auroras frame (spektr_audio.modes.scenes.AURORA_GPU_FLOATS); its id. */
        const val AURORA_FLOATS = 49
        const val AURORA_ID = 25

        /** Auroras at the screen's own detail: each pixel's column profile worked out from the
         *  bands (the terminal builds it per column), sheared by the sway smoothly where the terminal
         *  moves whole columns, lit by a grain, the hat sparkling on the rim.
         *  tests/test_auroras_gpu.py runs a numpy copy of this shader. */
        private const val AURORA_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[49];
uniform vec2 uOut;
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
void main() {
    float dc = uP[0], dr = uP[1], t = uP[2];
    int n = int(uP[3] + 0.5);
    float lows = uP[4], treble = uP[5], pulse = uP[6], intensity = uP[7];
    float kick = uP[8], ripple = uP[9], hat = uP[10], flare = uP[11];
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float y = Y / max(1.0, dr - 1.0);
    float sway = min((0.03 + 0.10 * treble + 0.12 * ripple) * dc, dc * 0.9);
    float shift = sin(y * 3.1 + t * 0.9) * sway + sin(y * 7.7 - t * 0.55) * sway * 0.4;
    float c = mod(X + shift, dc);
    float spacing = dc / float(n);
    float wsum = 1e-3, gsum = 0.0, bsum = 0.0, hsum = 0.0;
    for (int i = 0; i < 14; i++) {
        if (i >= n) break;
        float level = uP[16 + i];
        float fi = float(i);
        float centre = (fi + 0.5) * spacing + sin(t * (0.21 + 0.06 * fi) + fi * 2.1) * spacing * 0.35;
        float edge = clamp(1.0 - abs(c - centre) / (spacing * 0.9), 0.0, 1.0);
        float w = edge * edge + 0.02;
        wsum += w;
        gsum += w * (0.18 + 0.82 * level) * (1.0 + 0.15 * pulse);
        bsum += w * (0.34 + 0.52 * level);
        hsum += w * (0.26 + 0.40 * level);
    }
    float bright = gsum / wsum;
    float invH = 1.0 / max(hsum / wsum, 1e-3);
    bright *= 0.66 + 0.34 * sin(c * (0.8 * (160.0 / dc)) + t * 0.5);
    bright *= (0.6 + 0.55 * intensity) * (1.0 + 0.25 * flare);
    float u = (bsum / wsum) * invH - y * invH;
    float rim = clamp(1.0 - u * 5.0, 0.0, 1.0) * 0.9 + 0.16 + 0.34 * (1.0 - u);
    rim *= 0.55 + 0.75 * lows + 0.4 * kick;
    float heat = (u >= 0.0 && u <= 1.0) ? bright * rim : 0.0;
    uvec2 q = uvec2(p);
    float grain = float(pcg(q.x + pcg(q.y + 31u)) & 0xFFFFFFu) / 16777216.0;
    bool lit = grain < heat * 1.9;
    if (hat > 0.1 && u >= 0.0 && u <= 0.12 && grain > 1.0 - 0.06 * hat) lit = true;
    int s = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? uP[32 + s] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Retro frame (spektr_audio.modes.scenes.RETRO_GPU_FLOATS); its id. */
        const val RETRO_FLOATS = 161
        const val RETRO_ID = 26

        /** Retro at the screen's own detail: the striped sun, the horizon, the floor's 19
         *  perspective lines and its 10 rows scrolling smoothly (the terminal snaps them to dots), the
         *  spectrum's skyline (uTown, a level a column, read between columns), the twinkling stars.
         *  tests/test_retro_gpu.py runs a numpy copy of this shader. */
        private const val RETRO_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[41];
uniform vec2 uOut;
uniform sampler2D uTown;
out vec4 o;
float P(int i) { return uQ[i >> 2][i & 3]; }
float level(float c, float dc) {
    float x = clamp(c, 0.0, dc - 1.0);
    int i = int(floor(x));
    float a = texelFetch(uTown, ivec2(i, 0), 0).r;
    float b = texelFetch(uTown, ivec2(min(i + 1, int(dc) - 1), 0), 0).r;
    return mix(a, b, x - float(i));
}
void main() {
    float dc = P(0), dr = P(1), h = P(2), stripe = P(3), scroll = P(4), intensity = P(5), surge = P(6);
    int stars = int(P(7));
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float floorR = dr - h, cx = (dc - 1.0) * 0.5, sunR = h * 0.85;
    float heat = 0.0;
    bool lit = false;

    // The sun: a disc above the horizon, its lower part cut by stripes that slide down.
    float rd = h - Y;
    if (Y < h && rd <= sunR && abs(X - cx) <= sqrt(max(sunR * sunR - rd * rd, 0.0))) {
        float zone = sunR * 0.62, period = max(3.0, sunR * 0.17);
        float sink = clamp(1.0 - rd / max(zone, 1e-6), 0.0, 1.0);
        float slit = clamp(period * (0.22 + sink * 0.28), 0.8, 3.0);
        float into = mod(rd + stripe * period, period);
        if (!(rd < zone && into < slit)) {
            lit = true;
            heat = 0.34 + 0.38 * clamp(1.0 - rd / max(sunR, 1e-6), 0.0, 1.0);
        }
    }

    // The floor: the horizon, 19 lines to the vanishing point, 10 rows coming at you.
    float lineV = 0.08 + 0.14 * intensity + 0.1 * min(1.0, surge);
    bool line = abs(Y - h) < 0.5;
    if (Y > h) {
        float t = (Y - h) / max(1.0, floorR - 1.0);
        float run = 1.0 / max(1.0, floorR - 1.0);
        for (int i = 0; i < 19; i++) {
            float bx = float(i) * (dc - 1.0) / 18.0;
            float slope = (bx - cx) * run;
            if (abs(X - (cx + (bx - cx) * t)) / sqrt(1.0 + slope * slope) < 0.5) line = true;
        }
        for (int k = 0; k < 10; k++) {
            float z = fract((float(k) + scroll) / 10.0);
            float yk = h + 1.0 + z * z * max(1.0, floorR - 2.0);
            if (yk < dr && abs(Y - yk) < 0.5) line = true;
        }
    }
    if (line) { lit = true; heat = lineV; }

    // The spectrum as the skyline over the horizon.
    float maxWv = h * 0.85;
    float w0 = clamp(h - max(level(X - 0.5, dc), 0.03) * maxWv, 0.0, dr - 1.0);
    float w1 = clamp(h - max(level(X + 0.5, dc), 0.03) * maxWv, 0.0, dr - 1.0);
    if (Y >= min(w0, w1) - 0.5 && Y <= max(w0, w1) + 0.5) { lit = true; heat = 1.0; }

    // The stars, where nothing else is.
    if (!lit) {
        for (int k = 0; k < 32; k++) {
            if (k >= stars) break;
            vec4 s = uQ[4 + k];
            if (length(vec2(X - s.x, Y - s.y)) <= 0.5) { lit = true; heat = s.z; }
        }
    }
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? P(144 + q) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Radial or Arcs frame (spektr_audio.modes.particles.POLAR_GPU_FLOATS). */
        const val POLAR_FLOATS = 81
        const val RADIAL_ID = 27
        const val ARCS_ID = 28

        /** Radial at the screen's own detail: every spoke as long as the band at its angle, blended
         *  between bands where the terminal steps through 512, round the inner ring.
         *  tests/test_polar_gpu.py runs a numpy copy of this shader. */
        private const val RADIAL_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[21];
uniform vec2 uOut;
out vec4 o;
float P(int i) { return uQ[i >> 2][i & 3]; }
float bandAt(float turn, float spin, int n, int base) {
    float pos = fract(turn + spin) * float(n);
    int b0 = int(floor(pos)) % n;
    float tm = (1.0 - cos(fract(pos) * 3.14159265)) * 0.5;
    return mix(P(base + b0), P(base + (b0 + 1) % n), tm);
}
void main() {
    float dc = P(0), dr = P(1), spin = P(3), gain = P(4);
    int n = int(P(2) + 0.5);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float cx = dc * 0.5, cy = dr * 0.5;
    float xs = (X - cx) * (cy / max(cx, 1.0)), ys = Y - cy;
    float dist = sqrt(xs * xs + ys * ys);
    float turn = fract(atan(ys, xs) / 6.2831853 + 1.0);
    float maxR = max(1.0, cy - 1.0), inner = maxR * 0.18;
    float span = (maxR - inner) * bandAt(turn, spin, n, 16) * gain;
    float wedge = fract(turn * float(n));
    bool outside = dist >= inner && !(wedge < 0.06 || wedge > 0.94);
    bool lit = (dist <= inner + span && outside) || abs(dist - inner) < 0.9;
    float heat = lit ? clamp((dist - inner) / max(span, 1e-6), 0.0, 1.0) : 0.0;
    int q = int(floor(heat * 16.0 + 0.5));
    o = vec4(lit ? P(64 + q) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Arcs at the screen's own detail: a ring per band at its level's radius, brighter by the
         *  band at its angle. tests/test_polar_gpu.py runs a numpy copy of this shader. */
        private const val ARCS_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[21];
uniform vec2 uOut;
out vec4 o;
float P(int i) { return uQ[i >> 2][i & 3]; }
float bandAt(float turn, float spin, int n, int base) {
    float pos = fract(turn + spin) * float(n);
    int b0 = int(floor(pos)) % n;
    float tm = (1.0 - cos(fract(pos) * 3.14159265)) * 0.5;
    return mix(P(base + b0), P(base + (b0 + 1) % n), tm);
}
void main() {
    float dc = P(0), dr = P(1), spin = P(3);
    int n = int(P(2) + 0.5), m = int(P(4) + 0.5);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float cx = dc * 0.5, cy = dr * 0.5;
    float xs = (X - cx) * (cy / max(cx, 1.0)), ys = Y - cy;
    float u = sqrt(xs * xs + ys * ys) / max(1.0, cy - 1.0);
    float turn = fract(atan(ys, xs) / 6.2831853 + 1.0);
    float ring = 0.0;
    for (int j = 0; j < 12; j++) {
        if (j >= n) break;
        float r = P(16 + 3 * j), w = P(17 + 3 * j), a = P(18 + 3 * j);
        float near = abs(u - r);
        if (near < w) ring = max(ring, (1.0 - near / w) * a);
    }
    float heat = ring > 0.06 ? ring * (bandAt(turn, spin, m, 52) * 0.45 + 0.55) : 0.0;
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(heat > 0.06 ? P(64 + q) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Riptide frame (spektr_audio.modes.wild.RIPTIDE_GPU_FLOATS); its id. */
        const val RIPTIDE_FLOATS = 57
        const val RIPTIDE_ID = 29

        /** Riptide at the screen's own detail: both currents' wave lines and the shockwaves' bends,
         *  per pixel. tests/test_riptide_gpu.py runs a numpy copy of this shader. */
        private const val RIPTIDE_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[57];
uniform vec2 uOut;
out vec4 o;
void main() {
    float dc = uP[0], dr = uP[1], a = uP[2], b = uP[3], wave = uP[4], pa = uP[5], pb = uP[6];
    float width = uP[7], cross = uP[8], sixteenth = uP[9], kick = uP[10], hat = uP[11];
    float intensity = uP[12], pulse = uP[13];
    int shocks = int(uP[14] + 0.5);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float half_ = dr * 0.5;
    float y = (Y - half_ + 0.5) / half_, x = (X - dc * 0.5 + 0.5) / half_;
    float ca = cos(0.55), sa = sin(0.55);
    float ua = x * ca + y * sa, ub = x * ca - y * sa;
    float va = -x * sa + y * ca, vb = x * sa + y * ca;
    float bend = 0.0;
    for (int k = 0; k < 6; k++) {
        if (k >= shocks) break;
        float r = length(vec2(x - uP[16 + 4 * k], y));
        bend += uP[18 + 4 * k] * max(0.0, 1.0 - abs(r - uP[17 + 4 * k]) / 0.2);
    }
    float spacing = 3.5;
    float ta = (ua + wave * sin(va * 3.1 + pa) + bend) * spacing - a;
    float tb = (ub + wave * sin(vb * 2.7 + pb) - bend) * spacing + b;
    float da = abs(ta - floor(ta + 0.5)), db = abs(tb - floor(tb + 0.5));
    bool onA = da < width, onB = db < width;
    if (cross > 0.3) {
        onA = onA && fract(va * 5.0 + sixteenth * 0.37) > 0.3;
        onB = onB && fract(vb * 5.0 + sixteenth * 0.61) > 0.3;
    }
    float heat = onA ? 0.12 + 0.3 * intensity + 0.35 * kick : 0.0;
    if (onB) heat = max(heat, 0.38 + 0.25 * intensity + 0.3 * hat + 0.12 * pulse);
    if (onA && onB) heat = 0.82 + 0.1 * cross + 0.08 * pulse;
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(onA || onB ? uP[40 + q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a Needle frame (spektr_audio.modes.field_meters.NEEDLE_GPU_FLOATS); its id. */
        const val NEEDLE_FLOATS = 24
        const val NEEDLE_ID = 31

        /** Needle at the screen's own detail: a thin arc with a bolder red zone, the six ticks and
         *  finer ones between, a tapered needle, the peak flag, the pivot. Worked in cell heights
         *  from the pivot, as the glyph meter is. tests/test_needle_gpu.py runs a numpy copy. */
        private const val NEEDLE_FS = """#version 300 es
precision highp float;
uniform float uP[24];
uniform vec2 uOut;
out vec4 o;
void main() {
    float w = uP[0], h = uP[1], ca = uP[2], r = uP[3];
    float sweep = uP[4], pk = uP[5], redFrom = uP[6], lo = uP[7], hi = uP[8];
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * w - 0.5;
    float Y = (p.y + 0.5) / uOut.y * h - 0.5;
    float px = h / uOut.y;
    vec2 q = vec2((X - (w - 1.0) * 0.5) / ca, (h - 1.0) - Y);
    float d = length(q);
    float a = atan(q.y, q.x);
    float idx = -1.0;
    float ring = abs(d - r);
    bool onScale = a <= lo && a >= hi;
    if (onScale && ring < max(0.09, 0.9 * px)) idx = uP[9];
    float f = (a - lo) / (hi - lo);
    if (f >= -0.01 && f <= 1.01) {
        float span = abs(hi - lo);
        float m = f * 20.0;
        if (d * abs(m - floor(m + 0.5)) / 20.0 * span < max(0.06, 0.7 * px) && d > r * 0.93 && d < r) idx = uP[9];
        float M = f * 5.0;
        float k = floor(M + 0.5);
        if (d * abs(M - k) / 5.0 * span < max(0.13, 1.2 * px) && d > r * 0.80 && d < r * 0.92) {
            int ik = int(k);
            idx = ik == 0 ? uP[14] : ik == 1 ? uP[15] : ik == 2 ? uP[16] : ik == 3 ? uP[17] : ik == 4 ? uP[18] : uP[19];
        }
    }
    if (a <= redFrom && a >= hi && ring < max(0.22, 1.8 * px)) idx = uP[10];
    vec2 dir = vec2(cos(sweep), sin(sweep));
    vec2 tip = dir * r * 0.92;
    float t = clamp(dot(q, tip) / dot(tip, tip), 0.0, 1.0);
    if (length(q - tip * t) < max(mix(0.24, 0.05, t), 0.8 * px)) idx = uP[11];
    vec2 pd = vec2(cos(pk), sin(pk));
    float u = (dot(q, pd) - r * 1.015) / (r * 0.10);
    if (u >= 0.0 && u <= 1.0 && abs(dot(q, vec2(-pd.y, pd.x))) < 0.45 * u + 0.02) idx = uP[12];
    if (d < 1.3) idx = uP[13];
    if (d < 0.45) idx = uP[11];
    o = vec4(idx < 0.0 ? 1.0 : idx / 255.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in an LED panel frame (spektr_audio.modes.jp.LED_GPU_FLOATS); the ids using it. */
        const val JP_LED_FLOATS = 48
        const val JP_BARS_ID = 32
        const val JP_DRIFT_ID = 33

        /** The JP LED panel at the screen's own detail: every bulb a lamp, rounded at the panel's
         *  edges, lit in its zone's colour with a brighter core, unlit ones a faint outline, the peak
         *  lamps and caps slim bars. One byte a bulb (uTown, columns across, bulbs up). The bytes
         *  are the glyphs exactly: tests/test_jp_led_gpu.py. */
        private const val JP_LED_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[48];
uniform sampler2D uTown;
uniform vec2 uOut;
out vec4 o;
float bulb(int c, int k, int W) {
    if (c < 0 || c >= W) return 255.0;
    return floor(texelFetch(uTown, ivec2(c, k), 0).r * 255.0 + 0.5);
}
void main() {
    float w = uP[0], rows = uP[1];
    int nb = int(uP[2] + 0.5);
    int W = int(w + 0.5), R = int(rows + 0.5);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * w, Y = (p.y + 0.5) / uOut.y * rows;
    int c = int(floor(X)), r = int(floor(Y));
    float fx = X - float(c), fy = Y - float(r);
    int up = R - 1 - r;
    float idx = -1.0;
    if (up >= 0 && up % 2 == 0 && up / 2 < nb) {
        int k = up / 2;
        float s = bulb(c, k, W);
        if (s < 254.5) {
            float cw = (uOut.x / w) / (uOut.y / rows);
            float x = fx * cw;
            float left = bulb(c - 1, k, W) > 254.5 ? 0.07 * cw : -1.0;
            float right = bulb(c + 1, k, W) > 254.5 ? cw - 0.07 * cw : cw + 1.0;
            bool lamp = s > 1.5;
            float top = lamp ? 0.74 : 0.26, bot = 0.96, rad = lamp ? 0.08 : 0.14;
            float dxl = x - left, dxr = right - x, dyt = fy - top, dyb = bot - fy;
            if (dxl >= 0.0 && dxr >= 0.0 && dyt >= 0.0 && dyb >= 0.0) {
                float ex = min(dxl, dxr), ey = min(dyt, dyb);
                bool corner = ex < rad && ey < rad && length(vec2(rad - ex, rad - ey)) > rad;
                if (!corner) {
                    if (s < 0.5) {
                        // Unlit: the lamp's outline only, in the measured recede colour. A filled
                        // lens at a lower ramp index was a wall of red on ruby: ramp index is not
                        // brightness, so the lens matched the lit bars (2026-12-09).
                        if (ex < 0.05 || ey < 0.05) idx = uP[3];
                    } else {
                        idx = uP[8 + k];
                        if (!lamp && ey > 0.17 && ex > 0.11) idx = min(63.0, idx + 4.0);
                    }
                }
            }
        }
    }
    o = vec4(idx < 0.0 ? 1.0 : idx / 255.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a JP Pulse frame (spektr_audio.modes.jp.JP_PULSE_GPU_FLOATS); its id. */
        const val JP_PULSE_FLOATS = 81
        const val JP_PULSE_ID = 34

        /** JP Pulse at the screen's own detail: the ring of spokes, each band's bulbs lamps on its
         *  spoke, lit in their zone with a brighter core, the beat's flash on the outer ring, the
         *  peaks thin arcs, unlit bulbs two faint lines. tests/test_jp_pulse_gpu.py runs a numpy copy. */
        private const val JP_PULSE_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[81];
uniform vec2 uOut;
out vec4 o;
float zone(float up) {
    if (up >= 0.8) return 0.9 + (up - 0.8) * 0.5;
    if (up >= 0.55) return 0.6 + (up - 0.55) * 0.4;
    return 0.22 + up * 0.3;
}
void main() {
    float dc = uP[0], dr = uP[1];
    int n = int(uP[2] + 0.5);
    float spin = uP[3], flash = uP[4], maxr = uP[5], rec = uP[6];
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float cx = dc * 0.5, cy = dr * 0.5;
    vec2 q = vec2((X - cx) * (cy / max(cx, 1.0)), Y - cy);
    float dist = length(q);
    float turn = atan(q.y, q.x) / 6.2831853;
    if (turn < 0.0) turn += 1.0;
    float pos = fract(turn + spin) * float(n);
    int band = min(int(floor(pos)), n - 1);
    float gut = pos - float(band);
    bool spoke = gut > 0.16 && gut < 0.84;
    float r0 = maxr * 0.26, r1 = maxr * 0.94, segs = 12.0;
    float pitch = (r1 - r0) / segs;
    float s = (dist - r0) * segs / (r1 - r0);
    float b = floor(s), f = s - b;
    bool inside = s >= 0.0 && s < segs;
    float idx = -1.0;
    if (spoke && inside) {
        float top = uP[16 + band], pk = uP[40 + band];
        float warm = floor(zone(clamp(s / segs, 0.0, 1.0)) * 16.0 + 0.5);
        if (f < 0.6) {
            if (b < top || (flash > 0.5 && b == segs - 1.0)) {
                float qn = warm;
                if (f > 0.1 && f < 0.5 && gut > 0.3 && gut < 0.7) qn = min(16.0, qn + 2.0);
                idx = uP[64 + int(qn)];
            } else if (f < 0.07 || f > 0.53) {
                // Unlit: a thin line at each end of the segment, in the measured recede colour
                // (a filled segment at a lower ramp index read as lit on red themes).
                idx = rec;
            }
        }
        if (pk > top && b == pk && f < min(0.6, max(0.22, 1.05 / pitch))) idx = uP[64 + int(warm)];
    }
    o = vec4(idx < 0.0 ? 1.0 : idx / 255.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a JP Sequencer frame (spektr_audio.modes.jp_music.JP_SEQ_GPU_FLOATS); its id. */
        const val JP_SEQ_FLOATS = 160
        const val JP_SEQ_ID = 35

        /** JP Sequencer at the screen's own detail: 8 by 8 rounded pads, fully lit with a brighter
         *  core, half lit from the foot, a glowing bar along the foot, or a dim dot; the playhead's
         *  eight lamps above. The states are the glyphs' own (tests/test_jp_sequencer_gpu.py). */
        private const val JP_SEQ_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[40];
uniform vec2 uOut;
out vec4 o;
float P(int i) {
    vec4 v = uQ[i >> 2];
    int j = i & 3;
    return j == 0 ? v.x : j == 1 ? v.y : j == 2 ? v.z : v.w;
}
bool box(vec2 q, vec2 a, vec2 b, float r) {
    if (q.x < a.x || q.y < a.y || q.x > b.x || q.y > b.y) return false;
    vec2 e = min(q - a, b - q);
    return !(e.x < r && e.y < r && length(vec2(r) - e) > r);
}
void main() {
    vec4 h0 = uQ[0], h1 = uQ[1], h2 = uQ[2];
    float w = h0.x, rows = h0.y, padH = h0.z, padW = h0.w;
    float gr = h1.x, gc = h1.y, x0 = h1.z, y0 = h1.w, rec = h2.x;
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * w, Y = (p.y + 0.5) / uOut.y * rows;
    float cw = (uOut.x / w) / (uOut.y / rows);
    float pitchX = padW + gc, pitchY = padH + gr;
    float idx = -1.0;
    float c = floor((X - x0) / pitchX), r = floor((Y - y0) / pitchY);
    if (c >= 0.0 && c < 8.0 && r >= 0.0 && r < 8.0) {
        float inX = (X - x0 - c * pitchX) * cw, inY = Y - y0 - r * pitchY;
        float pw = padW * cw;
        if (inX < pw && inY < padH) {
            int k = int(r) * 8 + int(c);
            float kind = P(16 + k), tint = P(80 + k);
            vec2 q = vec2(inX, inY);
            float m = 0.1;
            if (kind > 2.5) {
                if (box(q, vec2(m), vec2(pw - m, padH - m), 0.3)) {
                    idx = tint;
                    if (box(q, vec2(pw * 0.22, padH * 0.22), vec2(pw * 0.78, padH * 0.78), 0.25)) idx = min(63.0, tint + 3.0);
                }
            } else if (kind > 1.5) {
                if (box(q, vec2(m, padH * 0.5), vec2(pw - m, padH - m), 0.22)) idx = tint;
            } else if (kind > 0.5) {
                if (box(q, vec2(m, padH - m - 0.2), vec2(pw - m, padH - m), 0.08)) idx = tint;
            } else {
                vec2 ctr = vec2((floor(padW * 0.5) + 0.5) * cw, floor((padH - 1.0) * 0.5) + 0.5);
                if (length(q - ctr) < 0.13) idx = max(1.0, rec);
            }
        }
    }
    float lr = y0 - 2.0;
    if (Y >= lr && Y < lr + 1.0) {
        float lc = floor((X - x0) / pitchX);
        if (lc >= 0.0 && lc < 8.0) {
            float mid = x0 + lc * pitchX + floor(padW * 0.5);
            vec2 q = vec2((X - mid) * cw, Y - lr);
            float lamp = P(144 + int(lc)), col = P(152 + int(lc));
            if (lamp > 2.5) {
                if (box(q, vec2(0.04, 0.3), vec2(cw - 0.04, 0.95), 0.12)) idx = col;
            } else if (lamp > 0.5) {
                if (box(q, vec2(0.04, 0.8), vec2(cw - 0.04, 0.95), 0.05)) idx = col;
            } else if (length(q - vec2(cw * 0.5, 0.5)) < 0.1) {
                idx = max(1.0, col);
            }
        }
    }
    o = vec4(idx < 0.0 ? 1.0 : idx / 255.0, 0.0, 0.0, 1.0);
}"""

        /** Floats in a styled-cells frame (spektr_audio.modes.jp_music.STYLED_GPU_FLOATS); the ids. */
        const val STYLED_FLOATS = 8
        const val JP_PANEL_ID = 36
        const val JP_CHORDS_ID = 37
        const val JP_TRACKER_ID = 38
        val STYLED_IDS = setOf(JP_PANEL_ID, JP_CHORDS_ID, JP_TRACKER_ID)
        /** Scenes whose static data is a float table in uTown (uploadTable). */
        val TABLE_IDS = setOf(NTRAIN_ID, ACCEL_ID)

        /** A glyph mode's cells drawn as shapes at the screen's own detail (jp_music.CELL_*): lamps
         *  merging with their like neighbours into solid pads, a brighter core, bars along a foot
         *  or a head, dots, box lines with round corners, full blocks, shade. Words are left to the
         *  text pass (TEXT_FS), in the app's own font. Shape and colour a cell in uTown (RG8). */
        private const val STYLED_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[8];
uniform sampler2D uTown;
uniform vec2 uOut;
out vec4 o;
int W, H;
vec2 at(int c, int r) {
    if (c < 0 || r < 0 || c >= W || r >= H) return vec2(-1.0);
    return floor(texelFetch(uTown, ivec2(c, r), 0).rg * 255.0 + 0.5);
}
bool cut(float ex, float ey, float rad) {
    return ex < rad && ey < rad && length(vec2(rad - ex, rad - ey)) > rad;
}
void main() {
    W = int(uP[0] + 0.5);
    H = int(uP[1] + 0.5);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * uP[0], Y = (p.y + 0.5) / uOut.y * uP[1];
    int c = int(floor(X)), r = int(floor(Y));
    float cw = (uOut.x / uP[0]) / (uOut.y / uP[1]);
    float px = uP[1] / uOut.y;
    vec2 q = vec2((X - float(c)) * cw, Y - float(r));
    vec2 me = at(c, r);
    float s = me.x, col = me.y;
    float idx = -1.0;
    float th = max(0.045, 0.8 * px);
    if (s == 1.0 || s == 12.0) {
        bool L = at(c - 1, r) == me, R = at(c + 1, r) == me, U = at(c, r - 1) == me, D = at(c, r + 1) == me;
        bool lamp = s == 1.0;
        float m = lamp ? 0.07 * cw : 0.02;
        float x0 = L ? 0.0 : m, x1 = R ? cw : cw - m;
        float y0 = U ? 0.0 : (lamp ? 0.18 : 0.03), y1 = D ? 1.0 : 0.97;
        if (q.x >= x0 && q.x <= x1 && q.y >= y0 && q.y <= y1) {
            float ex = min(L ? 9.0 : q.x - x0, R ? 9.0 : x1 - q.x);
            float ey = min(U ? 9.0 : q.y - y0, D ? 9.0 : y1 - q.y);
            if (!cut(ex, ey, lamp ? 0.16 : 0.06)) {
                idx = col;
                if (lamp && min(ex, ey) > 0.2) idx = min(63.0, col + 3.0);
            }
        }
    } else if (s == 13.0) {
        idx = max(1.0, floor(col * 0.5));
    } else if (s >= 2.0 && s <= 4.0) {
        bool L = at(c - 1, r).x == s, R = at(c + 1, r).x == s;
        float y0 = s == 2.0 ? 0.70 : s == 3.0 ? 0.84 : 0.04;
        float y1 = s == 4.0 ? 0.16 : 0.96;
        float m = 0.06 * cw;
        float x0 = L ? 0.0 : m, x1 = R ? cw : cw - m;
        if (q.x >= x0 && q.x <= x1 && q.y >= y0 && q.y <= y1) {
            float ex = min(L ? 9.0 : q.x - x0, R ? 9.0 : x1 - q.x);
            if (!cut(ex, min(q.y - y0, y1 - q.y), 0.05)) idx = col;
        }
    } else if (s == 5.0) {
        if (length(q - vec2(cw * 0.5, 0.5)) < 0.085) idx = max(1.0, col);
    } else if (s >= 6.0 && s <= 11.0) {
        vec2 d = q - vec2(cw * 0.5, 0.5);
        bool on = false;
        if (s == 6.0) on = abs(d.y) < th;
        else if (s == 7.0) on = abs(d.x) < th;
        else {
            float sx = (s == 8.0 || s == 10.0) ? 1.0 : -1.0;
            float sy = (s == 8.0 || s == 9.0) ? 1.0 : -1.0;
            vec2 l = d * vec2(sx, sy);
            float rr = min(0.3, cw * 0.5);
            on = (l.x >= rr && abs(l.y) < th) || (l.y >= rr && abs(l.x) < th) ||
                (l.x < rr && l.y < rr && l.x > -th && l.y > -th && abs(length(l - vec2(rr)) - rr) < th);
        }
        if (on) idx = col;
    }
    o = vec4(idx < 0.0 ? 1.0 : idx / 255.0, 0.0, 0.0, 1.0);
}"""

        /** The words over a styled-cells mode: each text cell's glyph from the atlas, in its colour,
         *  blended over the picture. The grid is stretched over the view as the field is. */
        private const val TEXT_FS = """#version 300 es
precision highp float;
uniform sampler2D uCells;
uniform sampler2D uAtlas;
uniform sampler2D uPal;
uniform vec2 uGrid;
uniform vec2 uSlot;
uniform vec2 uAtlasSize;
uniform float uSlotCols;
uniform float uDim;
uniform int uTurn;
in vec2 vUv;
out vec4 o;
void main() {
    vec2 cf = vec2(vUv.x, 1.0 - vUv.y) * uGrid;
    vec2 cell = floor(cf);
    if (cell.x < 0.0 || cell.y < 0.0 || cell.x >= uGrid.x || cell.y >= uGrid.y) discard;
    vec4 c = texelFetch(uCells, ivec2(cell), 0) * 255.0 + 0.5;
    float slot = floor(c.r) + floor(c.g) * 256.0;
    if (slot < 0.5) discard;
    vec2 sub = clamp(fract(cf) * uSlot, vec2(0.5), uSlot - 0.5);
    vec2 at = vec2(mod(slot, uSlotCols), floor(slot / uSlotCols)) * uSlot;
    float a = texture(uAtlas, (at + sub) / uAtlasSize).r;
    if (a < 0.01) discard;
    int k = int(c.b);
    if (uTurn > 0) k = (k + int(floor(cell.x / uGrid.x * 64.0 + 0.5)) + uTurn - 1) & 63;
    o = vec4(texelFetch(uPal, ivec2(k, 0), 0).rgb * uDim, a);
}"""

        /** Every GPU field scene's shader and float count, by the id its frames carry
         *  (spektr_android.GPU_FIELD_NAMES). A shader with `uQ` gets its floats as vec4s. */
        val GPU_FIELD_SHADERS: Map<Int, Pair<String, Int>> by lazy {
            mapOf(1 to (LANTERNS_FS to LANTERNS_FLOATS), 2 to (BREAKERS_FS to BREAKERS_FLOATS),
                3 to (LIGHTHOUSE_FS to LIGHTHOUSE_FLOATS), SKYLINE_ID to (SKYLINE_FS to SKYLINE_FLOATS),
                STAR_ID to (STAR_FS to STAR_FLOATS),
                VINYL_ID to (VINYL_FS to VINYL_FLOATS),
                SHOOT_ID to (STAR_FS to STAR_FLOATS), NOVA_ID to (NOVA_FS to NOVA_FLOATS),
                CHART_ID to (CHART_FS to CHART_FLOATS), PLASMA_ID to (PLASMA_FS to PLASMA_FLOATS),
                CHLADNI_ID to (CHLADNI_FS to CHLADNI_FLOATS), CHLADNI_FLOW_ID to (CHLADNI_FS to CHLADNI_FLOATS),
                CHLADNI_EXTREME_ID to (CHLADNI_FS to CHLADNI_FLOATS), KAL_ID to (KAL_FS to KAL_FLOATS),
                VAL_ID to (VAL_FS to VAL_FLOATS), LOCKET_ID to (LOCKET_FS to LOCKET_FLOATS),
                LOCKET_BEAT_ID to (LOCKET_FS to LOCKET_FLOATS), TUNNEL_ID to (TUNNEL_FS to TUNNEL_FLOATS),
                TUNNEL_IN_ID to (TUNNEL_FS to TUNNEL_FLOATS), AURORA_ID to (AURORA_FS to AURORA_FLOATS),
                RETRO_ID to (RETRO_FS to RETRO_FLOATS), RADIAL_ID to (RADIAL_FS to POLAR_FLOATS),
                ARCS_ID to (ARCS_FS to POLAR_FLOATS), RIPTIDE_ID to (RIPTIDE_FS to RIPTIDE_FLOATS),
                NEEDLE_ID to (NEEDLE_FS to NEEDLE_FLOATS),
                JP_BARS_ID to (JP_LED_FS to JP_LED_FLOATS), JP_DRIFT_ID to (JP_LED_FS to JP_LED_FLOATS),
                JP_PULSE_ID to (JP_PULSE_FS to JP_PULSE_FLOATS), JP_SEQ_ID to (JP_SEQ_FS to JP_SEQ_FLOATS),
                JP_PANEL_ID to (STYLED_FS to STYLED_FLOATS), JP_CHORDS_ID to (STYLED_FS to STYLED_FLOATS),
                JP_TRACKER_ID to (STYLED_FS to STYLED_FLOATS), NTRAIN_ID to (NIGHT_TRAIN_FS to NTRAIN_FLOATS),
                ACCEL_ID to (ACCELERANDO_FS to ACCEL_FLOATS))
        }

        /** Lighthouse, one fragment a dot, at the screen's own detail: the headland, the tower,
         *  the sea's crests in their lanes, the ships, the beam, the lamp and the spray, from
         *  spektr_audio.modes.lighthouse's formulas at fractional design dots; stars and grain by a
         *  hash. 217 floats, so they come as 55 vec4s (uQ). tests/test_lighthouse_gpu.py runs a
         *  numpy copy of this shader's maths against the Python picture. */
        private const val LIGHTHOUSE_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[55];
uniform vec2 uOut;
out vec4 o;
float P(int i) { return uQ[i >> 2][i & 3]; }
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) {
    return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0;
}
void main() {
    float dc = P(0), dr = P(1), yh = P(2), unit = P(3), t = P(4), asp = P(5);
    vec2 p = floor(gl_FragCoord.xy);
    uvec2 pu = uvec2(p);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float row = floor(Y + 0.5), col = floor(X + 0.5);

    // The headland: it climbs out of the sea, and its foot runs down the picture towards us.
    float uu = clamp((X / dc - 0.66) / (1.0 - 0.66), 0.0, 1.0);
    float rise = uu * uu * (3.0 - 2.0 * uu);
    float crag = uu > 0.02 ? 0.012 * sin(uu * 31.0) + 0.008 * sin(uu * 77.0 + 1.0) : 0.0;
    // Sizes go by the scene's height (spektr_audio.modes.scene_height), places by dr.
    float sh = min(dr, dc / (asp * 1.5));
    float top = yh - sh * (0.2 * clamp(rise * 1.6, 0.0, 1.0) + crag);
    float foot = yh + dr * (0.03 + 0.3 * uu + 0.012 * sin(uu * 53.0));
    bool on = X / dc >= 0.66;
    bool land = on && Y >= top && Y < foot;
    float still = 0.0;
    if (on && abs(Y - top) < 1.0) still = 0.4;
    if (on && abs(Y - foot) < 1.0) still = 0.22;

    // The tower: tapered, in three bands, a gallery, the lamp room and its cap.
    float cx = P(16), base = P(17), tall = P(18), ty = P(19), room = P(20), capY = P(21), capH = P(22), ly = P(23);
    float climb = clamp((base - Y) / tall, 0.0, 1.0);
    float halfW = (0.105 - 0.045 * climb) * tall * asp;
    float off = abs(X - cx);
    bool tower = Y >= ty && Y < base && off <= halfW;
    if (tower) {
        still = mod(floor((base - Y) * 3.0 / max(1.0, tall)), 2.0) == 0.0 ? 0.6 : 0.0;
        if (off >= halfW - 1.0) still = 0.6;
    }
    bool gallery = Y >= ty - unit && Y < ty && off <= 0.1 * tall * asp;
    bool lampRoom = Y >= ty - unit - room && Y < ty - unit && off <= 0.045 * tall * asp;
    bool cap = Y < capY && Y >= capY - capH && off <= 0.06 * tall * asp * (1.0 - (capY - Y) / capH);
    if (gallery || cap) still = 0.55;
    if (lampRoom) still = off >= 0.045 * tall * asp - 1.0 ? 0.45 : 0.0;
    land = land || tower || gallery || lampRoom || cap;

    // The sky: the glow on the horizon (the chord), the stars.
    float glow = (row < yh && !land) ? exp(-max(yh - Y, 0.0) / (sh * 0.08)) : 0.0;
    float heat = max(glow * P(6), still);
    if (!land && row < yh - dr * 0.06 && col >= 0.0 && row >= 0.0) {
        uvec2 c = uvec2(col, row);
        if (h01(c, 7u) < 0.002) heat = 0.22 + 0.12 * sin(h01(c, 11u) * 6.2832 + t * 1.7);
    }

    // The sea: crests run in towards the rocks, in bands of rows, thin far off, thick near us.
    if (row >= yh) {
        float depth = (Y - yh) / max(1.0, dr - yh);
        int band = int(floor(sqrt(max(depth, 0.0)) * 40.0));
        float a = (X / dc * 380.0) * (0.5 / (0.3 + 1.7 * depth)) + P(72 + band);
        float b = a * 0.19 + P(136 + band);
        float gain = (band % 2 == 0 && !land) ? 0.35 + 0.5 * depth : 0.0;
        float ph = P(8), slow = 0.35 * t;
        float crest = sin(a) * cos(ph) - cos(a) * sin(ph) + 0.6 * sin(b) * cos(slow) + 0.6 * cos(b) * sin(slow) - P(9);
        heat = max(heat, max(crest, 0.0) * gain * 3.0);
        if (row == yh) heat = max(heat, P(7));
    }

    // The ships: a lamp and a mast on the horizon, their light lying on the water in a trembling line.
    int ns = int(P(28));
    float swell = P(10);
    for (int k = 0; k < 10; k++) {
        if (k >= ns) break;
        float x = P(32 + 4 * k), light = P(33 + 4 * k), n = P(34 + 4 * k), phase = P(35 + 4 * k);
        if (row >= yh - 2.0 * unit && row < yh && col >= max(0.0, x - unit) && col < x + unit + 1.0) heat = light;
        if (row >= max(0.0, yh - 4.0 * unit) && row < yh - 2.0 * unit && col >= x && col < x + max(1.0, floor(unit / 2.0))) heat = 0.5 * light;
        if (row >= yh + 1.0 && row < min(dr, yh + 1.0 + n)) {
            float kk = row - (yh + 1.0);
            float sway = sin(kk * 0.9 / unit + t * 2.1 + phase) * (0.5 + kk * 0.05) * (1.0 + 1.5 * swell);
            float c0 = clamp(x + trunc(sway), 0.0, dc - unit - 1.0);
            if (col >= c0 - unit && col < c0 + unit) {
                heat = max(heat, light * (1.0 - kk / n) * (0.5 + 0.5 * sin(kk * 1.7 / unit - t * 3.0 + phase)));
            }
        }
    }

    // The two beams of the lens, seen from the side; the headland and the tower stand in front.
    float turn = P(11);
    if (row >= P(14) && row < P(15) && !land) {
        float side = sin(turn), facing = cos(turn);
        for (int w = 0; w < 2; w++) {
            float way = w == 0 ? 1.0 : -1.0;
            float length = P(13) * abs(side);
            if (length < 2.0) continue;
            float along = (X - cx) * (side >= 0.0 ? way : -way);
            float wide = 1.0 + 0.7 * way * facing;
            float hw = unit + along * 0.07 * wide;
            float power = along > 0.0 ? clamp(1.0 - along / length, 0.0, 1.0) * (0.3 + 0.22 * wide) : 0.0;
            float dy = abs(Y - ly) * asp;
            heat = max(heat, clamp((hw - dy) / (0.4 * hw + 0.5), 0.0, 1.0) * power);
        }
    }

    // The lamp: always a glow, a flare each time a beam swings through us.
    float rl = P(27);
    if (abs(Y - ly) <= rl && abs(X - cx) <= rl) {
        float flare = pow(abs(cos(turn)), 8.0);
        float d = sqrt((X - cx) * (X - cx) + (Y - ly) * asp * (Y - ly) * asp);
        float radius = rl * (0.3 + 0.7 * flare);
        heat = max(heat, clamp(1.0 - d / radius, 0.0, 1.0) * (0.7 + 0.9 * flare));
    }

    // Spray: the downbeat's wave breaks on the foot of the rocks, opens out and is gone.
    float crash = P(12);
    float sx = P(24), sy = P(25), rs = P(26);
    if (crash > 0.02 && row >= sy - rs && row < sy + floor(rs / 3.0) && col >= sx - rs && col < sx + rs) {
        float d = sqrt((X - sx) * (X - sx) + (Y - sy) * asp * (Y - sy) * asp);
        float opened = rs * (1.0 - 0.75 * crash);
        heat = max(heat, clamp(1.0 - d / opened, 0.0, 1.0) * 0.75 * crash);
    }

    bool lit = h01(pu, 3u) < heat * 1.7;
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? P(200 + q) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Breakers, one fragment a dot, at the screen's own detail. The formulas are
         *  spektr_audio.modes.breakers' (_scenery, _roller, _wash, _heat) asked at fractional design
         *  dots; foam, sand and stars by a hash. tests/test_breakers_gpu.py runs a numpy copy of this
         *  shader's maths against the Python picture. uP: see breakers_gpu. */
        private const val BREAKERS_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[135];
uniform vec2 uOut;
out vec4 o;
const float TAU = 6.28318531;
const float PI = 3.14159265;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) {
    return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0;
}
void main() {
    float dc = uP[0], dr = uP[1], yh = uP[2], ys = uP[3], t = uP[4], lift = uP[5];
    float asp = uP[8], mx = uP[9], mr = uP[10], unit = uP[11];
    vec2 p = floor(gl_FragCoord.xy);
    uvec2 pu = uvec2(p);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float row = floor(Y + 0.5), col = floor(X + 0.5);
    float u = X / dc;
    float foam = h01(pu, 5u);
    float heat = 0.0;
    if (row < yh) {
        // The sky: the moon half out of the sea, its halo (the chord), the stars.
        float d = sqrt(((X - mx) / asp) * ((X - mx) / asp) + (Y - yh) * (Y - yh));
        float still = clamp(mr + 0.5 - d, 0.0, 1.0) * 0.95;
        float halo = d > mr ? exp(-max(d - mr, 0.0) / (mr * 1.5)) : 0.0;
        heat = max(halo * uP[6], still);
        if (row < yh - dr * 0.03 && d > mr * 1.6 && col >= 0.0) {
            uvec2 c = uvec2(col, row);
            if (h01(c, 7u) < 0.0028) heat = max(heat, 0.22 + 0.12 * sin(h01(c, 11u) * 6.2832 + t * 1.7));
        }
    } else if (row < ys) {
        // The open water: the moon's path, narrow far off, wide at our feet, shimmering.
        float depth = (Y - yh) / max(1.0, ys - yh);
        float wide = dc * (0.02 + 0.2 * depth);
        float path = exp(-((X - mx) / wide) * ((X - mx) / wide)) * (0.9 - 0.45 * depth);
        float a = X / dc * 300.0 / (0.25 + 1.6 * depth) + Y * 1.9;
        float ph = t * 0.7;
        float streak = sin(a) * 0.5 * cos(ph) + cos(a) * 0.5 * sin(ph) + 0.5;
        heat = path * streak * uP[7];
        if (row == yh) heat = max(heat, 0.1);
    } else {
        heat = h01(pu, 13u) < 0.012 ? 0.16 : 0.0;
    }
    // The rollers, far to near: a near one hides what is behind it; a broken one washes up the sand.
    int nr = int(uP[12]);
    for (int k = 0; k < 8; k++) {
        if (k >= nr) break;
        float dist = uP[16 + 4 * k], phase = uP[17 + 4 * k], amp = uP[18 + 4 * k];
        if (dist < 1.0) {
            if (row < yh || row >= ys + 1.0) continue;
            float e = min(1.0, dist);
            float base = yh + (ys - yh) * pow(e, 1.7);
            float tall = min(dr, dc / (asp * 1.5)) * (0.004 + 0.085 * e * e) * amp * lift;
            float shape = 0.72 + 0.2 * sin(u * TAU * 1.5 + phase + t * 0.35) + 0.08 * sin(u * TAU * 5.0 - phase * 2.0);
            float top = base - tall * shape;
            float rel = Y - top;
            float span = max(base - top, 1.0);
            if (rel < 0.0 || rel >= span) continue;
            float edge = max(1.0, tall * 0.16);
            float value = rel < edge ? 0.4 + 0.55 * e : pow(clamp(1.0 - rel / span, 0.0, 1.0), 1.6) * (0.1 + 0.3 * e);
            float breaking = (e - 0.76) / 0.24;
            if (breaking > 0.0 && rel < span * (0.35 + 0.65 * breaking) && foam < 0.75 * breaking) value = 0.85;
            heat = value;
        } else if (row >= ys) {
            float w = min(1.0, (dist - 1.0) / 0.25);
            float run = w < 1.0 / 1.15 ? pow(sin(PI * min(1.0, w * 1.15)), 0.8) : 0.0;
            float front = ys + (dr - ys) * 0.8 * run * amp + unit * 2.0 * sin(u * TAU * 3.0 + phase);
            float rel = Y - front;
            float fade = 1.0 - w;
            float sheet = (rel < 0.0 && foam < 0.25 + 0.6 * fade) ? 0.12 + 0.3 * fade : 0.0;
            float line = abs(rel) < 1.0 + unit ? 0.35 + 0.55 * fade : 0.0;
            heat = max(heat, max(sheet, line));
        }
    }
    // The glints: a four-point sparkle for each melody note, a long arm across, a short one up.
    int ng = int(uP[13]);
    float thin = max(1.0, floor(unit / 2.0));
    for (int k = 0; k < 14; k++) {
        if (k >= ng) break;
        float cx = uP[48 + 5 * k], cy = uP[49 + 5 * k], across = uP[50 + 5 * k], up = uP[51 + 5 * k], v = uP[52 + 5 * k];
        bool arm = row >= max(yh, cy) && row < min(ys, cy + thin) && col >= max(0.0, cx - across) && col < min(dc, cx + across + 1.0);
        bool stem = row >= max(yh, cy - up) && row < min(ys, cy + up + 1.0) && col >= max(0.0, cx) && col < min(dc, cx + thin);
        if (arm || stem) heat = max(heat, v);
    }
    bool lit = h01(pu, 3u) < heat * 1.7;
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? uP[118 + q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        const val NTRAIN_ID = 39
        /** Floats in a Night Train frame (spektr_audio.modes.train.GPU_FLOATS). */
        const val NTRAIN_FLOATS = 193

        /** Night Train, one fragment a dot, at the screen's own detail: the window, the sky and
         *  moon, the mountains, the hills and their village, the wood, the ground, the poles and
         *  wires and the passing train, from spektr_audio.modes.train's rules (_heat) at
         *  fractional design dots. The skylines and the ballast's streaks are a float table in
         *  uTown (1024 wide), sent once per size; stars and grain by a hash. uQ: see
         *  night_train_gpu. tests/test_night_train_gpu.py runs a numpy copy of this shader. */
        private const val NIGHT_TRAIN_FS = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 uQ[49];
uniform vec2 uOut;
uniform sampler2D uTown;
out vec4 o;
float hw;    // a line's half width in design dots: half a dot, thinner on a fine screen
float P(int i) { return uQ[i >> 2][i & 3]; }
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) { return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0; }
float tab(int i) { return texelFetch(uTown, ivec2(i % 1024, i / 1024), 0).r; }
float loopAt(int off, int n, float u) {
    u = mod(u, float(n));
    float i0 = floor(u);
    int a = int(i0) % n;
    int b = (a + 1) % n;
    return mix(tab(off + a), tab(off + b), u - i0);
}
bool inside(float X, float Y) {
    float dc = P(0), dr = P(1), asp = P(3), mx = P(12), my = P(13), rc = P(14);
    float ix = max(max(mx + rc - X, X - (dc - 1.0 - mx - rc)), 0.0);
    float iy = max(max(my + rc / asp - Y, Y - (dr - 1.0 - my - rc / asp)), 0.0) * asp;
    return sqrt(ix * ix + iy * iy) <= rc - 1e-3 && X >= mx && X < dc - mx && Y >= my && Y < dr - my;
}
bool line(float Ys, float y) { return abs(Ys - y) < hw; }
// The blue-noise stipple (64 x 64 in the table at boff) at a dot row and world column, in specks.
float blue(int boff, float s, float row, float wcol) {
    int r = int(mod(floor(row / s), 64.0));
    int c = int(mod(floor(wcol / s), 64.0));
    return tab(boff + r * 64 + c);
}
// A layer's moonlit face: stipple under its ridge, thinning down the slope, more where it faces the moon.
float moonlit(float heat, float rr, float depth, float face, float rank, float light, float fall, float sh,
              float yg, float level) {
    float density = light * face * exp(-depth / max(1.0, fall * sh));
    if (depth > 1.0 && rr < yg && rank < density) heat = max(heat, level);
    return heat;
}
// The passing train at (X, rr): (heat, covered), rule after rule as train._carriage.
vec2 carriage(float X, float rr, float front, float topY, float H, float dc, int hoff) {
    float ua = (X - front) / dc;
    float car = floor(ua);
    float u = ua - car;
    float v = (rr - topY) / H;
    float px = 1.0 / dc, py = 1.0 / H;
    bool engine = car == 0.0, coach = car > 0.0;
    float end = min(u, 1.0 - u);
    bool gap = end < 0.006;
    float rf = clamp(1.0 - end / 0.025, 0.0, 1.0);
    float roof = 0.05 * rf * rf;
    if (engine) roof = max(roof, clamp(1.0 - u / 0.11, 0.0, 1.0) * 0.4);
    bool body = v >= roof && v <= 1.0 && !gap;
    bool cover = body;
    float val = 0.0;
    if (body && v < roof + py * 1.2) val = 0.6;
    for (int i = 0; i < 2; i++) {
        float c0 = i == 0 ? 0.22 : 0.68, c1 = i == 0 ? 0.32 : 0.78;
        if (coach && u > c0 && u < c1 && v < 0.0 && v > -0.07) {
            cover = true;
            if (v < -0.07 + py * 1.2 || abs(u - c0) < px * 1.5 || abs(u - c1) < px * 1.5) val = 0.6;
        }
    }
    bool zig = abs(abs((u - 0.4) * 6.0) - (v + 0.075) / 0.075 * 0.6) < px * 8.0;
    if (engine && u > 0.3 && u < 0.5 && v < 0.0 && v > -0.075 && zig) { cover = true; val = 0.6; }
    float slot = u * 9.0;
    float wAt = floor(slot), wIn = slot - wAt;
    bool glass = coach && v > 0.2 && v < 0.36 && wIn > 0.12 && wIn < 0.88 && u > 0.12 && u < 0.88;
    if (glass) val = 0.78;
    float hv = tab(hoff + int(mod(car * 9.0 + wAt, 64.0)));
    float hx = (wIn - (0.35 + 0.3 * hv)) * (dc / 9.0) / max(1.0, H * 0.06);
    float hy = (v - 0.315) / 0.06;
    if (glass && hv > 0.45 && (hx * hx + hy * hy * 0.8 < 1.0 || (v > 0.33 && abs(hx) < 1.8))) val = 0.0;
    bool cab = engine && v > roof + 0.05 && v < 0.36 && u > 0.04 && u < 0.2 && v > 0.4 - u * 2.6;
    if (cab) val = 0.82;
    if (cab && abs(u - 0.15) < px * 1.5) val = 0.0;
    if (engine && v > 0.16 && v < 0.8 && (abs(u - 0.21) < px * 1.2 || abs(u - 0.25) < px * 1.2)) val = 0.5;
    for (int i = 0; i < 3; i++) {
        float g0 = i == 0 ? 0.3 : (i == 1 ? 0.52 : 0.74);
        if (engine && u > g0 && u < g0 + 0.16 && v > 0.18 && v < 0.38) {
            bool rim = abs(u - g0) < px * 1.2 || abs(u - g0 - 0.16) < px * 1.2 || abs(v - 0.18) < py * 0.7
                || abs(v - 0.38) < py * 0.7;
            if (rim || mod(floor((u - g0) / (px * 4.0)), 2.0) == 0.0) val = 0.5;
        }
    }
    if (engine && u > 0.47 && u < 0.51 && v > 0.25 && v < 0.31) val = 0.85;
    for (int i = 0; i < 2; i++) {
        float d0 = i == 0 ? 0.06 : 0.88, d1 = d0 + 0.05;
        if (coach && u > d0 && u < d1 && v > 0.18 && v < 0.8) {
            if (abs(u - d0) < px * 1.2 || abs(u - d1) < px * 1.2 || v < 0.18 + py * 1.2) val = 0.45;
            if (v > 0.24 && v < 0.36 && u > d0 + 0.012 && u < d1 - 0.012) val = 0.7;
        }
    }
    if (body && abs(v - 0.44) < py * 0.6) val = 0.6;
    if (body && abs(v - 0.47) < py * 0.6) val = 0.45;
    if (body && abs(v - 0.8) < py * 0.6) val = 0.6;
    for (int i = 0; i < 2; i++) {
        float bc = i == 0 ? 0.12 : 0.88;
        for (int j = 0; j < 2; j++) {
            float wo = j == 0 ? -0.03 : 0.03;
            float dx = (u - bc - wo) / H * dc / 0.06, dy = (v - 0.9) / 0.06;
            float r = sqrt(dx * dx + dy * dy);
            if (body && (abs(r - 1.0) < 0.3 || r < 0.25)) val = 0.5;
        }
        if (body && abs(u - bc) < 0.055 && abs(v - 0.83) < py * 0.7) val = 0.5;
    }
    if (engine && u < 0.03 && v > 0.58 && v < 0.68) val = 1.0;
    if (car == 2.0 && u > 0.975 && v > 0.58 && v < 0.66 && body) val = 0.95;
    if (gap && coach && v > 0.15 && v < 0.85) {
        cover = true;
        val = mod(floor(rr / 2.0), 2.0) == 0.0 ? 0.3 : 0.0;
    }
    return vec2(val, cover ? 1.0 : 0.0);
}
float topOf(int off, int n, float base, float k, float x) {
    // The terminal steps the scroll and the ridge to whole dots (int()); half a dot back, on average.
    return base - loopAt(off, n, x + P(4) * k - 0.5) - 0.5;
}
float layer(float heat, float Ys, float X, int off, int n, float base, float k, float floorRow, float edge,
            out float top) {
    top = topOf(off, n, base, k, X);
    float lo = min(top, min(topOf(off, n, base, k, X - 1.0), topOf(off, n, base, k, X + 1.0)));
    if (Ys >= top - hw && Ys < floorRow) heat = 0.0;
    if (Ys >= lo - hw && Ys <= top + hw && Ys < floorRow) heat = edge;
    return heat;
}
float scene(float X, float Ys) {
    float dc = P(0), dr = P(1), sh = P(2), asp = P(3), pos = P(4), speed = P(5), g = P(6), pp = P(8);
    float yf = P(9), yh = P(10), yg = P(11);
    int nf = int(P(18)), nh = int(P(19)), nt = int(P(20)), nhouse = int(P(21));
    float rr = floor(Ys + 0.5);
    float heat = 0.0;
    // Sky: the horizon's glow, the stars, the moon and its two seas.
    if (Ys < yh) heat = exp(-max(yh - Ys, 0.0) / (sh * 0.08)) * g;
    float s = max(1.0, P(22));
    if (Ys < dr * 0.5 - sh * 0.12 && Ys >= 0.0 && X >= 0.0) {
        uvec2 b = uvec2(floor(vec2(X, Ys) / s + 0.5));
        if (h01(b, 7u) < 0.0016) heat = 0.5;
    }
    float mxm = P(15), mym = P(16), mr = P(17);
    float d = sqrt((X - mxm) * (X - mxm) + (Ys - mym) * asp * (Ys - mym) * asp);
    float moon = clamp(mr + 0.5 - d, 0.0, 1.0) * 0.95 + (d > mr ? exp(-max(d - mr, 0.0) / (mr * 0.9)) * 0.16 : 0.0);
    float s1 = length(vec2(X - mxm + 0.3 * mr, (Ys - mym) * asp + 0.2 * mr));
    float s2 = length(vec2(X - mxm - 0.25 * mr, (Ys - mym) * asp - 0.3 * mr));
    if ((s1 < 0.35 * mr || s2 < 0.28 * mr) && d < mr) moon = 0.6;
    heat = max(heat, moon);
    // Mountains, crawling; their ridge and faces moonlit in stipple; snow on the high ground.
    int boff = nf + nh + nt, hoff = boff + 4096;
    float Xi = floor(X + 0.5);
    float top;
    heat = layer(heat, Ys, X, 0, nf, yf, 0.025, yg, 0.6, top);
    float fcol = mod(Xi + floor(pos * 0.025), float(nf));   // world columns, round the loop
    float face = clamp(0.45 + 0.35 * (topOf(0, nf, yf, 0.025, X + 3.0) - topOf(0, nf, yf, 0.025, X - 3.0)), 0.1, 1.0);
    heat = moonlit(heat, rr, rr - top, face, blue(boff, s, rr, fcol), 0.11, 0.06, sh, yg, 0.6);
    float deep = max(2.0, floor(sh * 0.022));
    float under = rr - top;
    if (tab(int(fcol)) > P(23) && under > 0.0 && rr < yg
        && under < deep * (0.6 + 0.4 * blue(boff, s, 7.0, fcol)) && blue(boff, s, rr, fcol) < 0.5) heat = 0.65;
    // Hills, moonlit the same way, and the village on them.
    heat = layer(heat, Ys, X, nf, nh, yh, 0.1, yg, 0.55, top);
    float hface = clamp(0.45 + 0.35 * (topOf(nf, nh, yh, 0.1, X + 3.0) - topOf(nf, nh, yh, 0.1, X - 3.0)), 0.1, 1.0);
    heat = moonlit(heat, rr, rr - top, hface, blue(boff, s, rr, mod(Xi + floor(pos * 0.1), float(nh))), 0.2, 0.07, sh, yg, 0.62);
    for (int k = 0; k < 24; k++) {
        if (k >= nhouse) break;
        int i = 32 + 6 * k;
        float cx = P(i), w = P(i + 1), base = P(i + 2), wall = P(i + 3), roof = P(i + 4), light = P(i + 5);
        float a = cx - w * 0.5 - 0.5, b = cx + w * 0.5 + 0.5;
        if (X < a - 0.5 || X >= b - 0.5) continue;
        float topW = base - wall;
        if (rr >= topW && rr < base) heat = 0.0;
        if (line(Ys, topW)) heat = 0.35;
        float u = abs((X - (a + b) * 0.5) / max(1.0, (b - a) * 0.5));
        float ry = topW - roof * (1.0 - u) - 0.5;      // int() of it, on average
        if (Ys >= ry && rr < topW) heat = 0.0;
        if (line(Ys, ry)) heat = 0.5;
        if (light > 0.0) {
            float ww = max(1.0, floor((b - a) / 5.0));
            float wy = topW + max(1.0, floor(wall / 3.0));
            float wh = max(1.0, floor(wall / 3.0));
            float mid = floor((a + b) * 0.5);
            bool inWin = (X >= mid - ww * 2.0 - 0.5 && X < mid - ww - 0.5) || (X >= mid + ww - 0.5 && X < mid + 2.0 * ww - 0.5);
            if (inWin && rr >= wy && rr < wy + wh) heat = light;
        }
    }
    // The wood, faster.
    heat = layer(heat, Ys, X, nf + nh, nt, yg, 0.4, yg, 0.5, top);
    // The ground, and the gravel streaming past, drawn out more the nearer it is.
    if (line(Ys, yg)) heat = 0.5;
    if (rr >= yg + 2.0 && rr < dr) {
        float near = (rr - yg) / max(1.0, dr - yg);
        float rate = 1.8 * (0.7 + 0.8 * near);
        float smear = clamp(speed * rate * 0.03 * 4.0, 1.0, 3.0 * s);
        float wx = floor((Xi + pos * rate) / smear);
        if (blue(boff, s, rr, wx * s) < 0.07 * (1.2 - 0.6 * near)) heat = 0.5;
    }
    // The poles: dark, lit on the moon's side; the arm, the insulators; the wires between.
    float gap = 0.6 * dc;
    float kk = floor((X + pos - dc * 0.5) / gap + 0.5);
    float xc = kk * gap - pos + dc * 0.5;
    float ptop = floor(yg - sh * 0.62);
    float arm = floor(yg - sh * 0.62 + sh * 0.05);
    float pw = max(1.0, sh * 0.011);
    float pa = xc - pw - 0.5, pb = xc + pw + 0.5;
    if (X >= pa - 0.5 && X < pb - 0.5 && rr >= ptop && rr < yg) {
        heat = 0.0;
        if (X >= pb - 0.5 - 2.0 * hw) heat = 0.75;
        if (X < pa - 0.5 + 2.0 * hw) heat = 0.4;
        if (line(Ys, ptop)) heat = 0.6;
    }
    float aw = floor(sh * 0.07);
    if (abs(X - xc) <= aw + 0.5 && rr >= arm && rr < arm + max(1.0, floor(sh * 0.006))) heat = 0.55;
    if ((abs(X - xc + aw * 0.8) <= 1.5 || abs(X - xc - aw * 0.8) <= 1.5) && rr >= arm - 2.0 && rr < arm) heat = 0.85;
    float xa = floor((X + pos - dc * 0.5) / gap) * gap - pos + dc * 0.5;
    float v = (X - xa) / gap;
    float sag = sh * 0.06;
    if (line(Ys, arm - 2.0 + sag * 4.0 * v * (1.0 - v) - 0.5)) heat = 0.6;
    if (line(Ys, arm + sh * 0.03 + sag * 1.25 * 4.0 * v * (1.0 - v) - 0.5)) heat = 0.6;
    // The train the other way, a carriage a screen wide.
    if (pp >= 0.0) {
        float front = dc * (1.0 - pp * 4.2);
        float H = sh * 0.4;
        float topY = floor(yg - H);
        float ua = (X - front) / dc;
        if (ua >= 0.0 && ua < 3.0 && X >= -0.5 && X < dc - 0.5 && rr >= max(0.0, floor(topY - sh * 0.035))) {
            vec2 c = carriage(X, rr, front, topY, H, dc, hoff);
            if (c.y > 0.5) heat = c.x;
        }
    }
    return Ys < 0.0 ? 0.0 : heat;
}
void main() {
    float dc = P(0), dr = P(1);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    hw = min(0.5, 1.5 * dr / uOut.y);
    float e = 2.0 * hw;
    float heat = 0.0;
    if (inside(X, Y)) {
        bool rim = !(inside(X - e, Y) && inside(X + e, Y) && inside(X, Y - e) && inside(X, Y + e));
        heat = rim ? 0.7 : scene(X, Y - P(7));
    }
    bool lit = h01(uvec2(p), 3u) < heat * 1.7;
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? P(176 + q) / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        const val ACCEL_ID = 40
        /** Floats in an Accelerando frame (spektr_audio.modes.accelerando.GPU_FLOATS). */
        const val ACCEL_FLOATS = 49

        /** Accelerando, one fragment a dot, at the screen's own detail: the sky's glow, the sun
         *  and moon on their path with their streaks, the pillar and its lit edge, the dial (rim,
         *  hour marks, hatching) and the shadow fan, the furrows, and the stars turning round the
         *  pole with their trails, from spektr_audio.modes.accelerando's formulas. The stars come
         *  once per size in uTown, sorted by distance from the pole with an index per whole
         *  column of distance, so a fragment looks only at its own ring. uP: see accelerando_gpu.
         *  tests/test_accelerando_gpu.py runs a numpy copy of this shader. */
        private const val ACCELERANDO_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[49];
uniform vec2 uOut;
uniform sampler2D uTown;
out vec4 o;
const float TAU = 6.2831853;
float hw;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) { return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0; }
float tab(int i) { return texelFetch(uTown, ivec2(i % 1024, i / 1024), 0).r; }
bool inStretch(float phi, float lo, float hi) { return hi - lo >= TAU || mod(phi - lo, TAU) <= hi - lo; }
float body(float X, float Y, float head, float radius, float light) {
    float asp = uP[3], yh = uP[4], cx = uP[5], a = uP[6], b = uP[7], span = uP[10], slow = uP[25], rs = uP[8];
    if (Y >= yh) return 0.0;
    float x = X - cx, y = (yh - Y) * asp;
    float phi = atan(y / b, -x / a);
    float rho = sqrt((x / a) * (x / a) + (y / b) * (y / b));
    float speed = sqrt(a * sin(phi) * a * sin(phi) + b * cos(phi) * b * cos(phi));
    float off = (rho - 1.0) * a * b / max(speed, 1e-6);
    float outv = 0.0;
    float thin = radius * 0.35;
    if (span * slow > 0.5 && abs(off) < rs * 0.35 + 2.0 && inStretch(phi, head - span - thin / slow, head)) {
        float behind = mod(head - phi, TAU);
        float along = behind <= span ? 0.0 : min(behind - span, TAU - behind) * speed;
        outv = clamp(thin + 0.5 - sqrt(off * off + along * along), 0.0, 1.0) * 0.7 * light;
    }
    float margin = 2.6 * radius / slow;
    if (abs(off) < rs * 2.2 + 2.0 && inStretch(phi, head - margin, head + margin)) {
        float d = length(vec2(x + a * cos(head), y - b * sin(head)));
        float core = clamp(radius + 0.5 - d, 0.0, 1.0) * 0.95;
        float halo = d > radius ? exp(-max(d - radius, 0.0) / (radius * 0.6)) * 0.12 : 0.0;
        outv = max(outv, max(core, halo) * light);
    }
    return outv;
}
float shadow(float X, float Y, float head, float span) {
    float dc = uP[0], dr = uP[1], asp = uP[3], yh = uP[4], cx = uP[5], yb = uP[14], wb = uP[15], rx = uP[18], ry = uP[19];
    bool inbox = Y >= max(yh, floor(yb - 1.0)) - 0.5 && Y < min(dr, floor(yb + ry + 2.0)) - 0.5
        && X >= max(0.0, floor(cx - rx - 2.0)) - 0.5 && X < min(dc, floor(cx + rx + 3.0)) - 0.5;
    if (!inbox) return 1.0;
    int n = span < 0.15 ? 1 : min(6, int(ceil(span / 0.15)));
    float box = 0.0;
    for (int i = 0; i < 6; i++) {
        if (i >= n) break;
        float p = n > 1 ? head - span * float(i) / float(n - 1) : head;
        float alt = sin(p);
        if (alt < 0.06) continue;
        float reach = min(1.0, 0.35 + 0.65 * (1.0 - alt));
        float sx = rx * reach * cos(p), sy = ry * reach * alt;
        float ln2 = sx * sx + sy * sy;
        if (ln2 < 1.0) continue;
        float u = clamp(((X - cx) * sx + (Y - yb) * sy) / ln2, 0.0, 1.0);
        float width = wb * (0.9 - 0.4 * u);
        float ex = X - cx - u * sx, ey = (Y - yb - u * sy) * asp;
        if (ex * ex + ey * ey < width * width) box += 1.0;
    }
    return clamp(1.0 - (0.95 / float(n)) * box, 0.0, 1.0);
}
float stars(float X, float Y) {
    float yh = uP[4], px = uP[20], py = uP[21], s = uP[22], turn = uP[23], night = uP[24], span = uP[10], asp = uP[3];
    if (Y >= yh - 2.0 || X < 0.0 || night <= 0.02) return 0.0;
    int nb = int(uP[27]);
    float dx = X - px, dy = (Y - py) * asp;
    float r = sqrt(dx * dx + dy * dy);
    float th = atan(dy, dx);
    float outv = 0.0;
    float wide = max(hw * s, 0.5 * s);
    int b0 = int(floor(r - wide)), b1 = int(floor(r + wide));
    for (int b = b0; b <= b1; b++) {
        if (b < 0 || b >= nb) continue;
        int i0 = int(tab(b) + 0.5), i1 = int(tab(b + 1) + 0.5);
        for (int i = i0; i < i1 && i < i0 + 16; i++) {
            float sr = tab(nb + 1 + 2 * i), sa = tab(nb + 2 + 2 * i);
            if (abs(r - sr) > wide) continue;
            float d = mod(th - (sa + turn), TAU);
            float arc = min(d, TAU - d) * sr;
            if (arc <= 0.5 * s) outv = max(outv, 0.6 * night);
            else if (d <= span) outv = max(outv, 0.45 * night);
        }
    }
    return outv;
}
void main() {
    float dc = uP[0], dr = uP[1], sh = uP[2], asp = uP[3], yh = uP[4], cx = uP[5];
    float rs = uP[8], head = uP[9], span = uP[10], dl = uP[11], ml = uP[12], gw = uP[13];
    float yb = uP[14], wb = uP[15], top = uP[16], cap = uP[17], rx = uP[18], ry = uP[19], g0 = uP[28];
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    hw = min(0.5, 1.5 * dr / uOut.y);
    float rr = floor(Y + 0.5);
    // The pillar: a tapered shaft, a pointed cap.
    float tall = yb - top;
    float climb = clamp((yb - Y) / max(1.0, tall), 0.0, 1.0);
    float half_ = Y < top + cap ? 0.62 * wb * clamp((Y - top) / cap, 0.0, 1.0) : wb * (1.0 - 0.38 * climb);
    float adx = abs(X - cx);
    bool pillar = Y >= top && Y < yb && adx <= half_;
    float heat = (Y < yh && Y >= g0 - 0.5 && !pillar) ? exp(-max(yh - Y, 0.0) / (sh * 0.045)) * gw : 0.0;
    heat = max(heat, body(X, Y, head + 3.14159265, rs * 0.75, 0.8));
    heat = max(heat, body(X, Y, head, rs, 1.0));
    if (pillar) {
        heat = 0.0;
        if (adx > half_ - 2.0 * hw) {
            float litEdge = 0.35 + 0.55 * dl;
            bool sunLeft = cos(head) > 0.0;
            heat = (X < cx) == sunLeft ? litEdge : 0.3;
        }
    }
    if (abs(Y - yh) < hw) heat = max(heat, 0.25 + 0.2 * dl);
    // The ground: the dial's rim and hour marks, the furrows, the hatched plate in daylight.
    float e = sqrt(((X - cx) / rx) * ((X - cx) / rx) + ((Y - yb) / ry) * ((Y - yb) / ry));
    float m = min(rx, ry * asp);
    bool rim = abs(e - 1.0) * m < 1.4 * hw;
    float ang = atan((Y - yb) / ry, (X - cx) / rx);
    bool marks = e > 0.82 && e < 1.0 && abs(mod(ang / (TAU / 12.0) + 0.5, 1.0) - 0.5) * (TAU / 12.0) * e * m < 1.2 * hw;
    bool furrow = false;
    for (int j = 1; j <= 4; j++) {
        float ystar = yh - 0.5 + (dr - yh) * 0.9 / float(j);
        if (abs(Y - (ystar - 0.5)) < hw) furrow = true;
    }
    furrow = furrow && e > 1.08 && rr >= yh + 1.0 && rr < dr - 1.0;
    float val = ((rim || marks) && !pillar) ? 1.6 : ((furrow && !pillar) ? 0.8 : 0.0);
    if (rr <= yh) val = 0.0;
    if (val > 0.0) heat = val * (0.14 + 0.4 * dl + 0.06 * ml);
    if (dl > 0.0) {
        if (e < 1.0 && abs(Y - 2.0 * floor(Y / 2.0 + 0.5)) < hw && !pillar && val == 0.0 && Y > yh) heat = 0.62 * dl;
        heat *= shadow(X, Y, head, span);
    }
    float glim = pillar ? 0.0 : stars(X, Y);
    heat = max(heat, glim);
    bool lit = h01(uvec2(p), 3u) < heat * 1.7;
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? uP[32 + q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Lanterns, one fragment a dot, at the screen's own detail. The scene's formulas are
         *  spektr_audio.modes.lanterns' (_scenery, _heat), asked at fractional design dots, so a
         *  ridge, the moon and a lantern are as fine as the screen; tests/test_lanterns_gpu.py runs a
         *  numpy copy of this shader's maths against the Python picture. uP: see lanterns_gpu. Out:
         *  a lit dot's palette index over 255, or 1.0 (FIELD_EMPTY) where no dot is lit. */
        private const val LANTERNS_FS = """#version 300 es
precision highp float;
precision highp int;
uniform float uP[97];
uniform vec2 uOut;
out vec4 o;
// A ridge line's half width in design dots: a dot, or 2.5 screen dots where a design dot is bigger
// (on the tablet a design dot is 11 px and the ridges were 22 px bands; the user: a little thick).
float hw = 1.0;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) {
    // PCG, nested per coordinate: a one-round hash of a linear mix showed waves in the dither.
    return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0;
}
float sky(float X, float Y) {
    float dc = uP[0], dr = uP[1], yh = uP[2], t = uP[3], asp = uP[7];
    float u = X / max(1.0, dc - 1.0);
    float sh = min(dr, dc / (asp * 1.5));
    float far = yh - sh * (0.13 + 0.07 * sin(u * 7.1 + 1.3) + 0.04 * sin(u * 17.0 + 0.4) + 0.02 * sin(u * 41.0));
    float near = yh - sh * max(0.11 * sin(u * 4.3 - 0.9) + 0.03 * sin(u * 23.0) - 0.02, 0.0);
    bool up = floor(Y + 0.5) < yh;
    bool bf = Y >= far;
    bool bn = Y >= near;
    bool land = (bf || bn) && up;
    float mx = uP[9], my = uP[10], mr = uP[11];
    float dy = (Y - my) * asp;
    float d = sqrt((X - mx) * (X - mx) + dy * dy);
    float moon = clamp(mr + 0.5 - d, 0.0, 1.0) * 0.95 + (d > mr ? exp(-max(d - mr, 0.0) / (mr * 1.6)) * 0.22 : 0.0);
    // The night (moon, moonlit range, stars) fades with silence (uP[12]); the ridges stay.
    float night = land ? 0.0 : moon;
    if (bf && !bn && up) night = 0.015;
    float still = 0.0;
    if (abs(Y - far) < hw && !bn && up) still = 0.85;
    if (abs(Y - near) < hw && near < yh - 1.0 && up) still = 0.55;
    float glow = (up && !land) ? exp(-max(yh - Y, 0.0) / (sh * 0.09)) : 0.0;
    float heat = max(glow * uP[4], max(still, night * uP[12]));
    vec2 cell = floor(vec2(X, Y) + 0.5);
    if (up && Y < far - 2.0 && cell.x >= 0.0 && cell.y >= 0.0) {
        uvec2 c = uvec2(cell);
        if (h01(c, 7u) < 0.0035) heat = max(heat, (0.22 + 0.12 * sin(h01(c, 11u) * 6.2832 + t * 1.7)) * uP[12]);
    }
    if (up) {
        int n = int(uP[8]);
        for (int k = 0; k < 16; k++) {
            if (k >= n) break;
            float cx = uP[16 + 4 * k], cy = uP[17 + 4 * k], r = uP[18 + 4 * k], g = uP[19 + 4 * k];
            float reach = floor(r * 4.0) + 2.0;
            float gx = X - cx;
            if (abs(gx) > reach + 1.0 || abs(Y - cy) > reach + 1.0) continue;
            float gy = (Y - cy) * asp * 0.62;
            float dd = sqrt(gx * gx * 1.35 + gy * gy);
            float l = (clamp(r + 0.5 - dd, 0.0, 1.0) + (dd > r ? exp(-dd / (r * 0.9)) * 0.22 : 0.0)) * g;
            heat = max(heat, l);
        }
    }
    return heat;
}
float water(float X, float Y) {
    float dc = uP[0], dr = uP[1], yh = uP[2], t = uP[3], sw = uP[6];
    float row = floor(Y + 0.5);
    float depth = (row - yh) / max(1.0, dr - yh);
    float src = clamp(2.0 * yh - Y - 1.0, 0.0, yh - 1.0);
    float amp = (0.4 + 2.5 * depth) * (1.0 + 2.5 * sw);
    float sh = trunc(sin(row * 0.9 + t * 1.3) * amp + sin(row * 0.37 - t * 0.8) * amp * 0.6);
    float m = sky(mod(X + sh, dc), src);
    if (m <= 0.3) m = 0.0;
    float ph = t * 0.6;
    float a = X * 0.21 + row * 1.9;
    float streak = (sin(a) * 0.45 * cos(ph) + cos(a) * 0.45 * sin(ph) + 0.55) * 0.5 * (1.0 - 0.6 * depth);
    float hh = m * streak;
    if (row == yh) hh = max(hh, uP[5]);
    return hh;
}
void main() {
    float dc = uP[0], dr = uP[1], yh = uP[2];
    hw = min(1.0, 2.5 * dr / uOut.y);
    vec2 p = floor(gl_FragCoord.xy);
    float X = (p.x + 0.5) / uOut.x * dc - 0.5;
    float Y = (p.y + 0.5) / uOut.y * dr - 0.5;
    float heat = floor(Y + 0.5) < yh ? sky(X, Y) : water(X, Y);
    bool lit = h01(uvec2(p), 3u) < heat * 1.7;
    int q = int(floor(clamp(heat, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(lit ? uP[80 + q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Crosscurrent, one fragment a dot. */
        private const val XC_FS = """#version 300 es
precision highp float;
uniform float uP[56];
out vec4 o;
const float PI = 3.14159265;
const float TAU = 6.28318531;
float sq(float x) { return x * x; }
float flashAt(int k) { return uP[24 + k]; }
float bandAt(int i) { return uP[40 + i]; }
float octOf(float rel) {
    float sector = TAU / 8.0;
    return cos(fract(rel * 8.0) * sector - sector * 0.5) / cos(sector * 0.5);
}
float energy(float turn) {
    int n = max(1, int(uP[19]));
    float pos = fract(turn + uP[10]) * float(n);
    int i = int(floor(pos)) % n;
    float tm = (1.0 - cos(fract(pos) * PI)) * 0.5;
    return bandAt(i) * (1.0 - tm) + bandAt((i + 1) % n) * tm;
}
float spokeEnd(int k, float s, float cx, float cy, float dc, float dr) {
    // How far spoke k runs, in dots, before it leaves the grid.
    float th = (uP[9] + float(k) / 16.0) * TAU;
    float ux = cos(th) / s, uy = sin(th);
    float tx = ux > 1e-5 ? (dc - 1.0 - cx) / ux : (ux < -1e-5 ? cx / -ux : 1e9);
    float ty = uy > 1e-5 ? (dr - 1.0 - cy) / uy : (uy < -1e-5 ? cy / -uy : 1e9);
    return min(tx, ty) * sqrt(ux * ux + uy * uy);
}
void main() {
    float dc = uP[0], dr = uP[1], s = uP[2], maxR = uP[3], hole = uP[4], cut = uP[5];
    float depthCut = uP[6], corner = uP[7], cornerI = uP[8], spin = uP[9];
    float shiftO = uP[11], shiftI = uP[12], kick = uP[13], lo = uP[16];
    float fine = max(1.0, uP[20]);
    float c = floor(gl_FragCoord.x), r = floor(gl_FragCoord.y);
    float cy = dr * 0.5, cx = dc * 0.5;
    float xx = c - cx, yy = r - cy;
    float X = xx * s;
    float dist = sqrt(X * X + yy * yy);
    float turn = atan(yy, X) / TAU;
    if (turn < 0.0) turn += 1.0;
    float dots = sqrt(xx * xx + yy * yy);
    float near = clamp(dist / maxR, 0.0, 1.0);
    float safe = max(dist, 0.5);
    float per = 0.55 * maxR * (sqrt(s * s * X * X + yy * yy) / safe) / (safe * safe);
    float depth055 = maxR / max(dist, 0.9) * 0.55;

    float rel = mod(floor(turn * 4096.0) - spin * 4096.0, 4096.0) / 4096.0;
    float kf = floor(rel * 16.0 + 0.5);
    int k = int(kf) % 16;
    float th = (spin + float(k) / 16.0) * TAU;
    float norm = sqrt(sq(cos(th) / s) + sq(sin(th)));
    float toSpoke = abs(sin(TAU * (kf / 16.0 - rel))) / (s * norm);
    float face = (spin + (floor(rel * 8.0) + 0.5) / 8.0) * TAU;
    float phi = (spin + rel) * TAU;
    float octRate = (sqrt(sq(s * cos(face)) + sq(sin(face))) / cos(PI / 8.0))
                  / sqrt(sq(s * cos(phi)) + sq(sin(phi)));
    float oc = octOf(rel);
    float nrg = energy(turn);
    float halfW = 0.45 + 0.2 * near + 0.4 * nrg + 0.25 * kick;
    const float cap = 0.11;

    // The outer spokes, cut into dashes by the strobe while their sector flashes.
    float pulse = flashAt(k);
    bool outer = dist > hole && dist * toSpoke <= 0.55 + 0.45 * near;
    if (outer && uP[14] > 0.5 && pulse > 0.2) {
        float lead = dots - dots * hole / max(dist, 1e-3);
        float dl = 14.0 * fine;
        float dash = fract(dots / dl + uP[15]);
        float piece = min(0.64 * dl, spokeEnd(k, s, cx, cy, dc, dr) - (dots - dash * dl));
        outer = lead < dl || (dash < 0.64 && piece >= 6.0 * fine);
    }
    // The inner spokes, thinning into the hole.
    float step = TAU / 16.0;
    float reach = fine * ((k % 4 == 0) ? 2.5 / (4.0 * step) : ((k % 2 == 0) ? 2.5 / (2.0 * step) : 2.5 / step));
    bool inner = dist <= hole && dist * toSpoke <= 0.5 && dots >= reach;
    float edge = dots * hole / max(dist, 1e-3);
    float fadeIn = pow(clamp((dots - reach) / max(edge - reach, 1e-3), 0.0, 1.0), 1.5);

    // The rings rushing out.
    float fo = depth055 + shiftO;
    float co = floor(fo + 0.5);
    fo = abs(fo - co);
    co -= shiftO;
    bool okO = co <= depthCut && co >= corner;
    bool ringO = okO && fo <= min(per * halfW, cap);
    // The octagons drawn in, wider beside the outgoing rings; a flare where the two cross.
    float fi = 0.55 * maxR / max(dist * oc, 0.9) - shiftI;
    float ci = floor(fi + 0.5);
    fi = abs(fi - ci);
    ci += shiftI;
    bool okI = ci <= depthCut && ci >= cornerI;
    float beside = clamp(fo / max(per, 1e-6) / 3.0, 0.0, 1.0);
    float perI = per * octRate / (oc * oc);
    bool ringI = okI && fi <= cap && fi <= min(perI * (0.5 + (halfW - 0.5) * beside), cap);
    bool flare = ringO && okI && fi <= perI * (halfW + 1.5);

    float rv = clamp((dist - cut) / cut, 0.0, 1.0) * (0.3 + 0.7 * near);
    float shade = 0.0;
    if (ringO || ringI) shade = (0.35 + 0.35 * nrg + 0.2 * kick) * rv;
    if (flare) shade = max(shade, 0.35 + 0.65 * rv);
    if (outer) {
        float rest = (0.25 + 0.35 * clamp((dist - hole) / (0.8 * maxR), 0.0, 1.0)) * 0.55;
        shade = max(shade, rest + (1.0 - rest) * pulse);
    }
    bool lit = ringO || ringI || outer || inner;
    if (lit) shade = lo + shade * (1.0 - lo);
    if (inner) shade = max(shade, fadeIn * (lo + (1.0 - lo) * 0.25));
    o = vec4(lit ? 1.0 : 0.0, lit ? shade : 0.0, 0.0, 1.0);
}"""

        /** A dot texture drawn as the braille cells the terminal would show: each dot a disc where GridRenderer's braille glyphs put theirs, the cell coloured by its brightest dot through the contrast walk (uRamp: its two ends on the palette). */
        private const val DOTS_FS = """#version 300 es
precision highp float;
uniform sampler2D uDots;
uniform sampler2D uPal;
uniform vec2 uView;
uniform vec2 uGrid;
uniform vec2 uCellPx;
uniform vec2 uRamp;
uniform vec3 uBg;
uniform float uDim;
uniform int uTurn;
in vec2 vUv;
out vec4 o;
void main() {
    vec2 px = vec2(vUv.x, 1.0 - vUv.y) * uView;
    vec2 cf = px / uCellPx;
    vec2 cell = floor(cf);
    if (cell.x >= uGrid.x || cell.y >= uGrid.y) { o = vec4(uBg * uDim, 1.0); return; }
    ivec2 base = ivec2(cell) * ivec2(2, 4);
    float v = 0.0;
    for (int j = 0; j < 2; j++)
        for (int i = 0; i < 4; i++) v = max(v, texelFetch(uDots, base + ivec2(j, i), 0).g);
    vec2 sub = fract(cf);
    ivec2 d = ivec2(sub.x < 0.5 ? 0 : 1, min(3, int(sub.y * 4.0)));
    float lit = texelFetch(uDots, base + d, 0).r;
    vec2 off = (sub - (vec2(d) + 0.5) / vec2(2.0, 4.0)) * uCellPx;
    float rad = min(uCellPx.x / 2.0, uCellPx.y / 4.0) * 0.36;
    float a = lit * clamp(rad + 0.5 - length(off), 0.0, 1.0);
    int idx = int(floor(uRamp.x + (uRamp.y - uRamp.x) * clamp(v, 0.0, 1.0) + 0.5));
    if (uTurn > 0) idx = (idx + int(floor(cell.x / uGrid.x * 64.0 + 0.5)) + uTurn - 1) & 63;
    vec3 fg = texelFetch(uPal, ivec2(idx, 0), 0).rgb;
    o = vec4(mix(uBg, fg, a) * uDim, 1.0);
}"""

        private const val FIELD_FS = """#version 300 es
precision highp float;
uniform sampler2D uField;
uniform sampler2D uPal;
uniform vec2 uView;
uniform vec2 uSize;
uniform vec3 uBg;
uniform float uDim;
uniform int uTurn;
in vec2 vUv;
out vec4 o;
vec3 col(ivec2 p) {
    p = clamp(p, ivec2(0), ivec2(uSize) - 1);
    int k = int(texelFetch(uField, p, 0).r * 255.0 + 0.5);
    // An animated theme: its loop turned, one full turn across the width (the bridge's _rainbow).
    // Divide before multiplying: this GPU may work in 16 bits, where x * 64 overflows at x = 1024.
    if (uTurn > 0 && k != 255) k = (k + int(floor(float(p.x) / uSize.x * 64.0 + 0.5)) + uTurn - 1) & 63;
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
