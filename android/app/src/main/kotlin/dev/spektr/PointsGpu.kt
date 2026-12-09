package dev.spektr

import android.opengl.GLES30
import android.util.Log
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.FloatBuffer
import kotlin.math.max
import kotlin.math.min

/**
 * The points path: scenes of many particles (Snow, Rain, Ember, Spider Lily's flowers) at the screen's own detail.
 *
 * A frame (spektr_audio.modes._points): floats say the sizes, counts, threshold, background id,
 * the background's 32 numbers and the colours; bytes carry every point (column, row, light,
 * kind), every line (two ends, each column, row, light) and the background's numbers.
 *
 * Passes, into a brightness picture (R8): the scene's background (BG_FS[id], full screen, from its
 * numbers and a one-row texture), then the lines and the points, each keeping the brighter value
 * (GL_MAX); then the brightness into palette indices in the field texture (OUT_FS). A point's
 * shape comes from gl_PointCoord by its kind, sized in design dots, so it is a crisp shape at any
 * detail.
 */
class PointsGpu {
    private val tex = IntArray(2)
    private val fbo = IntArray(1)
    private val vbo = IntArray(2)
    private var w = 0
    private var h = 0
    private var pointProg = 0

    /** Built: false when this GPU refused a shader, and the points scenes go back to cells. */
    val ok get() = pointProg != 0
    private var lineProg = 0
    private var outProg = 0
    private val bgProgs = HashMap<Int, Int>()
    private var maxPoint = 64f
    private var lineRange = floatArrayOf(1f, 1f)

    fun init() {
        bgProgs.clear()
        try {
            pointProg = link(POINT_VS, POINT_FS)
            lineProg = link(LINE_VS, LINE_FS)
            outProg = link(GridRenderer.VS, OUT_FS)
            for ((id, fs) in BG_FS) bgProgs[id] = link(GridRenderer.VS, fs)
            GLES30.glGenTextures(2, tex, 0)
            GLES30.glGenFramebuffers(1, fbo, 0)
            GLES30.glGenBuffers(2, vbo, 0)
            val r = FloatArray(2)
            GLES30.glGetFloatv(GLES30.GL_ALIASED_POINT_SIZE_RANGE, r, 0)
            maxPoint = max(1f, r[1])
            GLES30.glGetFloatv(GLES30.GL_ALIASED_LINE_WIDTH_RANGE, lineRange, 0)
            w = 0
            h = 0
        } catch (t: Throwable) {
            Log.e("spektr", "points path failed to build", t)
            pointProg = 0
        }
    }

    /** One frame into [fieldTex] (fw x fh palette indices) through [outFbo]. */
    fun run(f: FrameBuf, fw: Int, fh: Int, fieldTex: Int, outFbo: Int) {
        val v = f.fvals ?: return
        if (pointProg == 0 || v.size < POINTS_FLOATS) return
        if (fw != w || fh != h) resize(fw, fh)
        val dc = v[0]
        val dr = v[1]
        val nPoints = v[2].toInt()
        val nLines = v[3].toInt()
        val nBg = v[4].toInt()
        val b = f.bytes ?: ByteArray(0)
        val need = (nPoints * 4 + nLines * 6 + nBg) * 4
        val all = if (b.size >= need) ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer() else null
        val dotPx = w / max(1f, dc)
        val tints = if (v[7] > 0.5f) 1f else 0f

        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[0])
        GLES30.glViewport(0, 0, w, h)
        GLES30.glDisable(GLES30.GL_BLEND)

        // The background, or black.
        val bg = bgProgs[v[6].toInt()]
        if (bg != null && all != null) {
            GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex[1])
            if (nBg > 0) {
                val row = slice(all, nPoints * 4 + nLines * 6, nBg)
                GLES30.glPixelStorei(GLES30.GL_UNPACK_ALIGNMENT, 4)
                GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R32F, nBg, 1, 0,
                    GLES30.GL_RED, GLES30.GL_FLOAT, row)
            }
            GLES30.glUseProgram(bg)
            GLES30.glUniform1i(loc(bg, "uBg"), 0)
            GLES30.glUniform1i(loc(bg, "uBgN"), nBg)
            GLES30.glUniform4f(loc(bg, "uSize"), dc, dr, w.toFloat(), h.toFloat())
            GLES30.glUniform1fv(loc(bg, "uB"), 32, v, 16)
            GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)
        } else {
            GLES30.glClearColor(0f, 0f, 0f, 0f)
            GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT)
        }

        if (all != null && (nPoints > 0 || nLines > 0)) {
            GLES30.glEnable(GLES30.GL_BLEND)
            GLES30.glBlendEquation(GLES30.GL_MAX)
            GLES30.glBlendFunc(GLES30.GL_ONE, GLES30.GL_ONE)
            if (nLines > 0) {
                GLES30.glUseProgram(lineProg)
                GLES30.glUniform2f(loc(lineProg, "uDesign"), dc, dr)
                GLES30.glUniform1f(loc(lineProg, "uTints"), tints)
                GLES30.glLineWidth(dotPx.coerceIn(lineRange[0], lineRange[1]))
                draw(slice(all, nPoints * 4, nLines * 6), vbo[1], GLES30.GL_LINES, nLines * 2, 3)
                GLES30.glLineWidth(1f)
            }
            if (nPoints > 0) {
                GLES30.glUseProgram(pointProg)
                GLES30.glUniform2f(loc(pointProg, "uDesign"), dc, dr)
                GLES30.glUniform2f(loc(pointProg, "uDotPx"), dotPx, maxPoint)
                GLES30.glUniform1f(loc(pointProg, "uTints"), tints)
                draw(slice(all, 0, nPoints * 4), vbo[0], GLES30.GL_POINTS, nPoints, 4)
            }
            GLES30.glBlendEquation(GLES30.GL_FUNC_ADD)
            GLES30.glDisable(GLES30.GL_BLEND)
        }

        // Brightness into palette indices.
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, outFbo)
        GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
            GLES30.GL_TEXTURE_2D, fieldTex, 0)
        GLES30.glUseProgram(outProg)
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex[0])
        GLES30.glUniform1i(loc(outProg, "uV"), 0)
        GLES30.glUniform1f(loc(outProg, "uLit"), v[5])
        GLES30.glUniform1fv(loc(outProg, "uLut"), 17, v, 48)
        GLES30.glUniform1f(loc(outProg, "uTints"), tints)
        GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)
    }

    private fun slice(all: FloatBuffer, from: Int, n: Int): FloatBuffer {
        val out = ByteBuffer.allocateDirect(max(1, n) * 4).order(ByteOrder.nativeOrder()).asFloatBuffer()
        val tmp = FloatArray(n)
        all.position(from)
        all.get(tmp)
        out.put(tmp).position(0)
        return out
    }

    /** Streams [data] (vertices of [size] floats) into [buf] and draws them as [mode]. */
    private fun draw(data: FloatBuffer, buf: Int, mode: Int, count: Int, size: Int) {
        GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, buf)
        GLES30.glBufferData(GLES30.GL_ARRAY_BUFFER, count * size * 4, data, GLES30.GL_STREAM_DRAW)
        GLES30.glEnableVertexAttribArray(0)
        GLES30.glVertexAttribPointer(0, size, GLES30.GL_FLOAT, false, size * 4, 0)
        GLES30.glDrawArrays(mode, 0, count)
        GLES30.glDisableVertexAttribArray(0)
        GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, 0)
    }

    private fun resize(fw: Int, fh: Int) {
        w = max(1, fw)
        h = max(1, fh)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex[0])
        GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_R8, w, h, 0,
            GLES30.GL_RED, GLES30.GL_UNSIGNED_BYTE, null)
        for (t in tex) {
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, t)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_NEAREST)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_NEAREST)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, GLES30.GL_CLAMP_TO_EDGE)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, GLES30.GL_CLAMP_TO_EDGE)
        }
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[0])
        GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
            GLES30.GL_TEXTURE_2D, tex[0], 0)
    }

    private fun loc(prog: Int, name: String) = GLES30.glGetUniformLocation(prog, name)

    private fun link(vs: String, fs: String): Int {
        fun compile(type: Int, src: String): Int {
            val sh = GLES30.glCreateShader(type)
            GLES30.glShaderSource(sh, src)
            GLES30.glCompileShader(sh)
            val good = IntArray(1)
            GLES30.glGetShaderiv(sh, GLES30.GL_COMPILE_STATUS, good, 0)
            if (good[0] == 0) error("points shader: " + GLES30.glGetShaderInfoLog(sh))
            return sh
        }
        val prog = GLES30.glCreateProgram()
        val a = compile(GLES30.GL_VERTEX_SHADER, vs)
        val b = compile(GLES30.GL_FRAGMENT_SHADER, fs)
        GLES30.glAttachShader(prog, a)
        GLES30.glAttachShader(prog, b)
        GLES30.glBindAttribLocation(prog, 0, "aV")
        GLES30.glLinkProgram(prog)
        val good = IntArray(1)
        GLES30.glGetProgramiv(prog, GLES30.GL_LINK_STATUS, good, 0)
        if (good[0] == 0) error("points link: " + GLES30.glGetProgramInfoLog(prog))
        GLES30.glDeleteShader(a)
        GLES30.glDeleteShader(b)
        return prog
    }

    companion object {
        /** Floats in a points frame (spektr_audio.modes._points.POINTS_FLOATS). */
        const val POINTS_FLOATS = 65

        /** A point's reach in design dots, by kind: dot, soft flake, crystal, splash, spark. A kind
         *  of 10 and up carries its own reach (Christmas Tree): 10 + r a glow, 100 + r a solid disc,
         *  200 + r a ball lit from the upper left, r in design dots. */
        const val POINT_VS = """#version 300 es
precision highp float;
layout(location = 0) in vec4 aV;
uniform vec2 uDesign;
uniform vec2 uDotPx;
uniform float uTints;
flat out float vLight;
flat out int vKind;
flat out float vReach;
flat out float vTint;
void main() {
    gl_Position = vec4((aV.x + 0.5) / uDesign.x * 2.0 - 1.0, (aV.y + 0.5) / uDesign.y * 2.0 - 1.0, 0.0, 1.0);
    int kind = int(aV.w + 0.5);
    float reach = kind == 0 ? 0.6 : kind == 1 ? 1.0 : kind == 2 ? 1.6 : kind == 3 ? 0.6 : 1.2;
    if (aV.w > 9.5) {
        float base = aV.w > 199.5 ? 200.0 : aV.w > 99.5 ? 100.0 : 10.0;
        reach = max(0.5, aV.w - base);
        kind = base > 150.0 ? 7 : base > 50.0 ? 6 : 5;
    }
    gl_PointSize = min(uDotPx.y, max(1.0, ceil(2.0 * reach * uDotPx.x) + 1.0));
    vTint = uTints > 0.5 ? floor(aV.z / 4.0) : -1.0;
    vLight = uTints > 0.5 ? aV.z - vTint * 4.0 : aV.z;
    vKind = kind;
    vReach = reach;
}"""

        /** The shape of each kind, in design dots from the point's centre. A six-armed crystal for
         *  the near snow: thin arms with a twig each, a bright core. A glow is dithered by a hash,
         *  thinning out to its rim, as the terminal dithers one: a smooth glow would floor at the
         *  colour table's first colour and show as a disc. */
        const val POINT_FS = """#version 300 es
precision highp float;
precision highp int;
flat in float vLight;
flat in int vKind;
flat in float vReach;
flat in float vTint;
out vec4 o;
float arm(vec2 q, float ang, float len, float width) {
    vec2 d = vec2(cos(ang), sin(ang));
    float along = dot(q, d);
    float across = abs(q.x * d.y - q.y * d.x);
    return (along > 0.0 && along < len && across < width) ? 1.0 - 0.5 * along / len : 0.0;
}
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
void main() {
    vec2 q = (gl_PointCoord - 0.5) * 2.0 * vReach;
    float r = length(q);
    float s = 0.0;
    if (vKind == 0 || vKind == 3) {
        s = r <= 0.45 ? 1.0 : 0.0;
    } else if (vKind == 1) {
        s = r <= 0.5 ? 1.0 : r <= 1.0 ? 0.45 * (1.0 - (r - 0.5) / 0.5) : 0.0;
    } else if (vKind == 2) {
        s = r <= 0.38 ? 1.0 : 0.0;
        for (int k = 0; k < 6; k++) {
            float a = float(k) * 1.0471976 + 0.5235988;
            s = max(s, arm(q, a, 1.5, 0.13));
            vec2 tip = vec2(cos(a), sin(a)) * 0.85;
            s = max(s, 0.7 * arm(q - tip, a + 0.785, 0.45, 0.1));
            s = max(s, 0.7 * arm(q - tip, a - 0.785, 0.45, 0.1));
        }
    } else if (vKind == 5) {
        float x = r / vReach;
        float f = x < 1.0 ? (1.0 - x) * (1.0 - x) : 0.0;
        uvec2 p = uvec2(gl_FragCoord.xy);
        float n = float(pcg(p.x + pcg(p.y + 31u)) & 0xFFFFu) / 65536.0;
        s = n < f * 0.9 ? 0.35 + 0.65 * f : 0.0;
    } else if (vKind == 6) {
        s = r <= vReach ? 1.0 : 0.0;
    } else if (vKind == 7) {
        vec2 n2 = q / vReach;
        float d = dot(n2, n2);
        s = d <= 1.0 ? 0.18 + 0.62 * max(0.0, dot(vec3(n2, sqrt(max(0.0, 1.0 - d))), vec3(-0.5, 0.6, 0.65))) : 0.0;
    } else {
        s = r <= 0.4 ? 1.0 : r <= 1.2 ? 0.5 * (1.0 - (r - 0.4) / 0.8) : 0.0;
    }
    if (s <= 0.0) discard;
    float l = vLight * s;
    if (vTint >= 0.0) l = (floor(clamp(l, 0.0, 1.0) * 16.0 + 0.5) * 10.0 + vTint) / 255.0;
    o = vec4(l, 0.0, 0.0, 1.0);
}"""

        const val LINE_VS = """#version 300 es
precision highp float;
layout(location = 0) in vec3 aV;
uniform vec2 uDesign;
uniform float uTints;
out float vLight;
flat out float vTint;
void main() {
    gl_Position = vec4((aV.x + 0.5) / uDesign.x * 2.0 - 1.0, (aV.y + 0.5) / uDesign.y * 2.0 - 1.0, 0.0, 1.0);
    vTint = uTints > 0.5 ? floor(aV.z / 4.0) : -1.0;
    vLight = uTints > 0.5 ? aV.z - vTint * 4.0 : aV.z;
}"""

        const val LINE_FS = """#version 300 es
precision highp float;
in float vLight;
flat in float vTint;
out vec4 o;
void main() {
    float l = vLight;
    if (vTint >= 0.0) l = (floor(clamp(l, 0.0, 1.0) * 16.0 + 0.5) * 10.0 + vTint) / 255.0;
    o = vec4(l, 0.0, 0.0, 1.0);
}"""

        /** Brightness into palette indices. A soft glow over 17 colours shows rings, so each pixel
         *  rounds up or down by a fine noise: the steps blend into a gradient. With uTints (Christmas
         *  Tree's own colours, the frame's float 7) the picture holds level * 10 + tint, written by
         *  the point and line shaders (their light came as tint * 4 + light), so the brightest step
         *  of a pixel wins with its tint; the index is tint * 17 + level, into the tree's table. */
        const val OUT_FS = """#version 300 es
precision highp float;
precision highp int;
uniform sampler2D uV;
uniform float uLit;
uniform float uLut[17];
uniform float uTints;
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
void main() {
    uvec2 p = uvec2(gl_FragCoord.xy);
    float a = texelFetch(uV, ivec2(p), 0).r;
    if (uTints > 0.5) {
        int k = int(a * 255.0 + 0.5);
        o = vec4(k > 0 ? float((k % 10) * 17 + k / 10) / 255.0 : 1.0, 0.0, 0.0, 1.0);
        return;
    }
    float n = float(pcg(p.x + pcg(p.y + 77u)) & 0xFFFFu) / 65536.0;
    int q = clamp(int(floor(clamp(a, 0.0, 1.0) * 16.0 + n)), 0, 16);
    o = vec4(a > uLit ? uLut[q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""

        /** Snow's drifts: one depth a column, read between columns, so the snow lies smooth. */
        const val SNOW_BG_FS = """#version 300 es
precision highp float;
uniform sampler2D uBg;
uniform int uBgN;
uniform vec4 uSize;
uniform float uB[32];
out vec4 o;
void main() {
    vec2 p = gl_FragCoord.xy;
    float X = p.x / uSize.z * uSize.x - 0.5;
    float Y = p.y / uSize.w * uSize.y - 0.5;
    float c = clamp(X, 0.0, float(uBgN - 1));
    int i = int(floor(c));
    float f = c - float(i);
    float d0 = texelFetch(uBg, ivec2(i, 0), 0).r;
    float d1 = texelFetch(uBg, ivec2(min(i + 1, uBgN - 1), 0), 0).r;
    float depth = mix(d0, d1, f);
    float v = (depth > 0.02 && Y >= uSize.y - depth) ? 0.22 + 0.5 * clamp(depth / 5.0, 0.0, 1.0) : 0.0;
    o = vec4(v, 0.0, 0.0, 1.0);
}"""

        /** Rain's glows behind the glass: six soft blobs (column, row, radius, light), each a
         *  Gaussian out to twice its radius, the brighter kept. */
        const val RAIN_BG_FS = """#version 300 es
precision highp float;
uniform sampler2D uBg;
uniform int uBgN;
uniform vec4 uSize;
uniform float uB[32];
out vec4 o;
void main() {
    vec2 p = gl_FragCoord.xy;
    float X = p.x / uSize.z * uSize.x - 0.5;
    float Y = p.y / uSize.w * uSize.y - 0.5;
    float v = 0.0;
    for (int k = 0; k < 6; k++) {
        float cx = uB[4 * k], cy = uB[4 * k + 1], r = uB[4 * k + 2], a = uB[4 * k + 3];
        if (abs(X - cx) <= 2.0 * r && abs(Y - cy) <= 2.0 * r) {
            float d2 = ((X - cx) * (X - cx) + (Y - cy) * (Y - cy)) / max(r * r, 1e-6);
            v = max(v, exp(-d2) * a);
        }
    }
    o = vec4(v, 0.0, 0.0, 1.0);
}"""

        /** Ember's coal bed and the haze over it: one heat a column, read between columns; the bed
         *  brighter with depth, the haze a grain lit by how high its column's heat reaches. */
        const val EMBER_BG_FS = """#version 300 es
precision highp float;
precision highp int;
uniform sampler2D uBg;
uniform int uBgN;
uniform vec4 uSize;
uniform float uB[32];
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
void main() {
    vec2 p = gl_FragCoord.xy;
    float X = p.x / uSize.z * uSize.x - 0.5;
    float Y = p.y / uSize.w * uSize.y - 0.5;
    float c = clamp(X, 0.0, float(uBgN - 1));
    int i = int(floor(c));
    float lv = mix(texelFetch(uBg, ivec2(i, 0), 0).r, texelFetch(uBg, ivec2(min(i + 1, uBgN - 1), 0), 0).r, c - float(i));
    float top = uB[0], bedH = uB[1];
    float v = 0.0;
    if (Y >= top - 0.5) {
        float depth = clamp((Y - top) / max(bedH - 1.0, 1.0), 0.0, 1.0);
        v = (0.18 + 0.8 * lv) * (0.55 + 0.45 * depth);
    } else {
        float haze = clamp(1.0 - (top - Y) / max(lv * uSize.y * 0.55, 1.0), 0.0, 1.0) * lv;
        uvec2 q = uvec2(p);
        float grain = float(pcg(q.x + pcg(q.y + 7u)) & 0xFFFFFFu) / 16777216.0;
        if (grain < haze * 0.7) v = 0.14 + 0.5 * haze;
    }
    o = vec4(v, 0.0, 0.0, 1.0);
}"""

        /** Spider Lily's riverbank behind its flowers (spektr_audio.modes.higanbana._background):
         *  the far bank's glow, stars by a hash, the moon with its seas and halo, the far hills,
         *  the river's moonlit slices and current, the near bank's edge; dithered by a hash as the
         *  terminal dithers by its grain. Lines are min(half a design dot, 1.5 screen dots) thick.
         *  uB: scene height, dot aspect, far and near bank rows, moon x, y, radius, glow and halo
         *  weights, time, the current's run, speck size. tests/test_spider_lily_gpu.py runs a
         *  numpy copy of it. */
        const val LILY_BG_FS = """#version 300 es
precision highp float;
precision highp int;
uniform sampler2D uBg;
uniform int uBgN;
uniform vec4 uSize;
uniform float uB[32];
out vec4 o;
uint pcg(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
float h01(uvec2 p, uint s) { return float(pcg(p.x + pcg(p.y + pcg(s))) & 0xFFFFFFu) / 16777216.0; }
float hill(float x) {
    float u = x / uSize.x;
    return uB[2] - uB[0] * (0.035 + 0.025 * sin(u * 5.1 + 1.0) + 0.015 * sin(u * 13.0 + 2.0)) - 0.5;
}
void main() {
    vec2 p = gl_FragCoord.xy;
    float dc = uSize.x, dr = uSize.y;
    float X = (floor(p.x) + 0.5) / uSize.z * dc - 0.5;
    float Y = (floor(p.y) + 0.5) / uSize.w * dr - 0.5;
    float hw = min(0.5, 1.5 * dr / uSize.w);
    float sh = uB[0], asp = uB[1], yf = uB[2], yn = uB[3], mx = uB[4], my = uB[5], mr = uB[6];
    float gw = uB[7], haw = uB[8], t = uB[9], flow = uB[10], s = max(1.0, uB[11]);
    float rr = floor(Y + 0.5);
    float heat = rr < yf ? exp(-max(yf - Y, 0.0) / (sh * 0.045)) * gw : 0.0;
    if (Y < yf - sh * 0.1 && Y >= 0.0 && X >= 0.0) {
        if (h01(uvec2(floor(vec2(X, Y) / s + 0.5)), 7u) < 0.0018) heat = 0.5;
    }
    float gx = X - mx, gy = (Y - my) * asp;
    if (abs(gx) <= 3.0 * mr && abs(gy) <= 3.0 * mr) {
        float d = sqrt(gx * gx + gy * gy);
        float disc = clamp(mr + 0.5 - d, 0.0, 1.0) * 0.95;
        if (d < mr - 1.0 && (length(vec2(gx + 0.3 * mr, gy + 0.25 * mr)) < 0.32 * mr
            || length(vec2(gx - 0.28 * mr, gy - 0.2 * mr)) < 0.25 * mr
            || length(vec2(gx + 0.1 * mr, gy - 0.4 * mr)) < 0.18 * mr)) disc = 0.62;
        float halo = d > mr ? exp(-max(d - mr, 0.0) / (mr * 0.32)) : 0.0;
        heat = max(heat, max(disc, halo * haw));
    }
    if (rr <= yf) {
        float top = hill(X);
        float lo = min(top, min(hill(X - 1.0), hill(X + 1.0)));
        if (Y >= top - hw) heat = 0.0;
        if (Y >= lo - hw && Y <= top + hw) heat = 0.55;
    }
    if (rr >= yf + 1.0 && rr < yn) {
        float depth = (rr - yf) / max(1.0, yn - yf);
        float cx = mx + sin(rr * 0.6 + t * 1.4) * mr * 0.12 + sin(rr * 0.21 - t * 0.7) * mr * 0.08;
        float half_ = mr * (0.55 + 0.9 * depth);
        float c0 = floor(max(0.0, mx - mr * 1.8)), c1 = floor(min(dc, mx + mr * 1.8 + 1.0));
        if (mod(floor(rr * 0.5), 2.0) == 0.0 && X >= c0 - 0.5 && X < c1 - 0.5 && abs(X - cx) < half_
            && cos((X - cx) * 0.35 / (1.0 + depth) + rr * 1.3 + t * 1.8) > -0.35) heat = max(heat, 0.75);
        if (mod(rr * 7.0, 11.0) == 0.0 && abs(Y - rr) < hw
            && fract((X - flow * (0.6 + 0.8 * depth)) * (0.03 / (0.4 + depth)) + rr * 0.37) < 0.22) heat = max(heat, 0.6);
    }
    if (abs(Y - yn) < hw) heat = 0.55;
    float v = h01(uvec2(p), 3u) < heat * 1.7 ? heat : 0.0;
    o = vec4(v, 0.0, 0.0, 1.0);
}"""

        /** Every scene's background by the id its frames carry. */
        val BG_FS: Map<Int, String> = mapOf(1 to SNOW_BG_FS, 2 to RAIN_BG_FS, 3 to EMBER_BG_FS, 4 to LILY_BG_FS)
    }
}
