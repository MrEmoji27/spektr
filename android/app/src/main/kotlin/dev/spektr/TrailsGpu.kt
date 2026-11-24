package dev.spektr

import android.opengl.GLES30
import android.util.Log
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.max
import kotlin.math.min

/**
 * Star Trails on the GPU: a real long exposure at the screen's own detail.
 *
 * The exposure is a float picture the GPU keeps (two, read one write the other). Each frame:
 * fade and blur it (FADE_FS); draw every star's newest stretch of arc into it as a line from
 * where it was to where it is, keeping the brighter value (GL_MAX); then turn it into palette
 * indices in the field texture (OUT_FS), which the field program draws as any field.
 *
 * Python sends the stars once (radius, angle before any turn, magnitude, band) and then about
 * forty numbers a frame (spektr_audio.modes.cosmos.star_trails_gpu). Needs a float picture the GPU
 * can draw into (ES 3.2, or EXT_color_buffer_float / _half_float); without one [ok] stays false
 * and the engine draws the mode itself.
 */
class TrailsGpu {
    private val acc = IntArray(2)
    private val fbo = IntArray(2)
    private var cur = 0
    private var w = 0
    private var h = 0
    private var fadeProg = 0
    private var starProg = 0
    private var outProg = 0
    private val vbo = IntArray(1)
    private var stars = 0

    /** Builds the programs; false when this GPU cannot keep a float exposure. */
    fun init(): Boolean {
        ok = false
        val version = GLES30.glGetString(GLES30.GL_VERSION).orEmpty()
        val ext = GLES30.glGetString(GLES30.GL_EXTENSIONS).orEmpty()
        val floats = "OpenGL ES 3.2" in version || "GL_EXT_color_buffer_float" in ext ||
            "GL_EXT_color_buffer_half_float" in ext
        if (!floats) return false
        return try {
            fadeProg = link(GridRenderer.VS, FADE_FS)
            starProg = link(STAR_VS, STAR_FS)
            outProg = link(GridRenderer.VS, OUT_FS)
            GLES30.glGenTextures(2, acc, 0)
            GLES30.glGenFramebuffers(2, fbo, 0)
            GLES30.glGenBuffers(1, vbo, 0)
            w = 0
            h = 0
            stars = 0
            ok = true
            true
        } catch (t: Throwable) {
            Log.e("spektr", "star trails on the GPU failed to build", t)
            false
        }
    }

    /** One frame into [fieldTex] (w x h palette indices) through [outFbo]. */
    fun run(f: FrameBuf, fw: Int, fh: Int, fieldTex: Int, outFbo: Int) {
        val v = f.fvals ?: return
        f.bytes?.let { upload(it, v[11].toInt()) }
        if (fw != w || fh != h) resize(fw, fh)
        if (stars == 0) return
        GLES30.glViewport(0, 0, w, h)

        // Fade and blur the exposure, from one picture into the other.
        val next = 1 - cur
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[next])
        GLES30.glDisable(GLES30.GL_BLEND)
        GLES30.glUseProgram(fadeProg)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, acc[cur])
        GLES30.glUniform1i(loc(fadeProg, "uAcc"), 0)
        GLES30.glUniform1f(loc(fadeProg, "uBlur"), v[6])
        GLES30.glUniform1f(loc(fadeProg, "uKeep"), kotlin.math.exp(-v[8] / max(v[7], 1e-3f)))
        GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)

        // Every star's newest stretch of arc, the brighter value kept.
        GLES30.glEnable(GLES30.GL_BLEND)
        GLES30.glBlendEquation(GLES30.GL_MAX)
        GLES30.glBlendFunc(GLES30.GL_ONE, GLES30.GL_ONE)
        GLES30.glUseProgram(starProg)
        GLES30.glUniform4f(loc(starProg, "uSize"), v[0], v[1], v[2], v[3])
        GLES30.glUniform4f(loc(starProg, "uTurn"), v[4], v[5], v[9], v[10])
        GLES30.glUniform1fv(loc(starProg, "uLevel"), 12, v, 16)
        GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, vbo[0])
        GLES30.glEnableVertexAttribArray(0)
        GLES30.glVertexAttribPointer(0, 4, GLES30.GL_FLOAT, false, 20, 0)
        GLES30.glEnableVertexAttribArray(1)
        GLES30.glVertexAttribPointer(1, 1, GLES30.GL_FLOAT, false, 20, 16)
        GLES30.glDrawArrays(GLES30.GL_LINES, 0, stars * 2)
        GLES30.glDrawArrays(GLES30.GL_POINTS, 0, stars * 2)
        GLES30.glDisableVertexAttribArray(0)
        GLES30.glDisableVertexAttribArray(1)
        GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, 0)
        GLES30.glBlendEquation(GLES30.GL_FUNC_ADD)
        GLES30.glDisable(GLES30.GL_BLEND)
        cur = next

        // The exposure into palette indices, the pole a fixed light.
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, outFbo)
        GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
            GLES30.GL_TEXTURE_2D, fieldTex, 0)
        GLES30.glUseProgram(outProg)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, acc[cur])
        GLES30.glUniform1i(loc(outProg, "uAcc"), 0)
        GLES30.glUniform4f(loc(outProg, "uPole"), v[0], v[1], v[2], v[3])
        GLES30.glUniform1f(loc(outProg, "uPoleV"), 0.75f + 0.25f * v[9])
        GLES30.glUniform1fv(loc(outProg, "uLut"), 17, v, 32)
        GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)
    }

    /** The stars, when they come: two vertices each (where it was, where it is). */
    private fun upload(b: ByteArray, n: Int) {
        if (n <= 0 || b.size < n * 16) return
        val src = ByteBuffer.wrap(b, 0, n * 16).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        val out = ByteBuffer.allocateDirect(n * 2 * 20).order(ByteOrder.nativeOrder()).asFloatBuffer()
        val star = FloatArray(4)
        for (i in 0 until n) {
            src.get(star)
            for (end in 0..1) {
                out.put(star)
                out.put(end.toFloat())
            }
        }
        out.position(0)
        GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, vbo[0])
        GLES30.glBufferData(GLES30.GL_ARRAY_BUFFER, n * 2 * 20, out, GLES30.GL_STATIC_DRAW)
        GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, 0)
        stars = n
        clear()
    }

    private fun resize(fw: Int, fh: Int) {
        w = max(1, fw)
        h = max(1, fh)
        for (k in 0..1) {
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, acc[k])
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R16F, w, h, 0,
                GLES30.GL_RED, GLES30.GL_HALF_FLOAT, null)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_NEAREST)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_NEAREST)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, GLES30.GL_CLAMP_TO_EDGE)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, GLES30.GL_CLAMP_TO_EDGE)
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[k])
            GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
                GLES30.GL_TEXTURE_2D, acc[k], 0)
        }
        clear()
    }

    /** A new exposure: both pictures black. */
    private fun clear() {
        if (w == 0) return
        GLES30.glClearColor(0f, 0f, 0f, 0f)
        for (k in 0..1) {
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[k])
            GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT)
        }
    }

    private fun loc(prog: Int, name: String) = GLES30.glGetUniformLocation(prog, name)

    private fun link(vs: String, fs: String): Int {
        fun compile(type: Int, src: String): Int {
            val sh = GLES30.glCreateShader(type)
            GLES30.glShaderSource(sh, src)
            GLES30.glCompileShader(sh)
            val good = IntArray(1)
            GLES30.glGetShaderiv(sh, GLES30.GL_COMPILE_STATUS, good, 0)
            if (good[0] == 0) error("trails shader: " + GLES30.glGetShaderInfoLog(sh))
            return sh
        }
        val prog = GLES30.glCreateProgram()
        val a = compile(GLES30.GL_VERTEX_SHADER, vs)
        val b = compile(GLES30.GL_FRAGMENT_SHADER, fs)
        GLES30.glAttachShader(prog, a)
        GLES30.glAttachShader(prog, b)
        GLES30.glBindAttribLocation(prog, 0, "aStar")
        GLES30.glBindAttribLocation(prog, 1, "aEnd")
        GLES30.glLinkProgram(prog)
        val good = IntArray(1)
        GLES30.glGetProgramiv(prog, GLES30.GL_LINK_STATUS, good, 0)
        if (good[0] == 0) error("trails link: " + GLES30.glGetProgramInfoLog(prog))
        GLES30.glDeleteShader(a)
        GLES30.glDeleteShader(b)
        return prog
    }

    companion object {
        /** Whether this GPU keeps Star Trails' exposure (set when the surface is made). */
        @Volatile var ok = false

        /** The exposure, blurred toward its four neighbours (as cosmos._blur_merge: a missing
         *  neighbour adds nothing) and faded. */
        const val FADE_FS = """#version 300 es
precision highp float;
uniform sampler2D uAcc;
uniform float uBlur;
uniform float uKeep;
out vec4 o;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    ivec2 n = textureSize(uAcc, 0);
    float c = texelFetch(uAcc, p, 0).r;
    float s = c;
    if (uBlur > 0.0) {
        float side = 0.0;
        if (p.x > 0) side += texelFetch(uAcc, p - ivec2(1, 0), 0).r;
        if (p.x < n.x - 1) side += texelFetch(uAcc, p + ivec2(1, 0), 0).r;
        if (p.y > 0) side += texelFetch(uAcc, p - ivec2(0, 1), 0).r;
        if (p.y < n.y - 1) side += texelFetch(uAcc, p + ivec2(0, 1), 0).r;
        s = c * (1.0 - uBlur) + 0.25 * uBlur * side;
    }
    o = vec4(clamp(s * uKeep, 0.0, 1.0), 0.0, 0.0, 1.0);
}"""

        /** A star at the start (aEnd 0: where it was a frame ago) or end (1: where it is) of this
         *  frame's arc, in design dots about the pole, with its light. */
        const val STAR_VS = """#version 300 es
precision highp float;
layout(location = 0) in vec4 aStar;
layout(location = 1) in float aEnd;
uniform vec4 uSize;
uniform vec4 uTurn;
uniform float uLevel[12];
flat out float vLight;
void main() {
    float th = aStar.y - uTurn.x + (aEnd < 0.5 ? uTurn.y : 0.0);
    vec2 d = vec2(uSize.z + aStar.x * cos(th), uSize.w + aStar.x * sin(th));
    gl_Position = vec4((d.x + 0.5) / uSize.x * 2.0 - 1.0, (d.y + 0.5) / uSize.y * 2.0 - 1.0, 0.0, 1.0);
    gl_PointSize = 1.0;
    float level = uLevel[int(aStar.w)];
    float mag = aStar.z;
    vLight = clamp(mag * (0.45 * (0.6 + 0.4 * uTurn.z) + 0.55 * (0.35 + 0.65 * level)) + 0.35 * uTurn.w * mag, 0.0, 1.0);
}"""

        const val STAR_FS = """#version 300 es
precision highp float;
flat in float vLight;
out vec4 o;
void main() { o = vec4(vLight, 0.0, 0.0, 1.0); }"""

        /** The exposure into palette indices: lit over 0.07, the pole a round dot of fixed light. */
        const val OUT_FS = """#version 300 es
precision highp float;
uniform sampler2D uAcc;
uniform vec4 uPole;
uniform float uPoleV;
uniform float uLut[17];
out vec4 o;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec2 n = vec2(textureSize(uAcc, 0));
    float a = texelFetch(uAcc, p, 0).r;
    vec2 d = (vec2(p) + 0.5) / n * uPole.xy - 0.5;
    bool pole = length(d - floor(uPole.zw)) <= 0.5;
    if (pole) a = max(a, uPoleV);
    int q = int(floor(clamp(a, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(a > 0.07 || pole ? uLut[q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""
    }
}
