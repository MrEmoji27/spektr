package dev.spektr

import android.opengl.GLES30
import android.util.Log
import kotlin.math.max
import kotlin.math.min

/**
 * Maelstrom on the GPU: the fluid lives in float pictures and every step of
 * spektr_audio/modes/maelstrom.py is a pass over them, on the same 96 x 54 grid, in the same
 * order: the music's forces, advection, vorticity, diffusion (3 sweeps, the dye 2), the pressure
 * solve (16 sweeps), its gradient taken off, decay. Python sends only the music
 * (`maelstrom_gpu`): 8 numbers, 17 palette indexes, 96 bands.
 *
 * The state is vy, vx, dye in a texture's r, g, b; the pressure solve keeps pressure and
 * divergence in r, g of its own. Row 0 is the top, as in Python. Needs a float picture the GPU can
 * draw into; without one [ok] stays false and the engine draws the mode itself.
 */
class MaelstromGpu {
    private val state = IntArray(3)
    private val press = IntArray(2)
    private val tex = IntArray(5)
    private val fbo = IntArray(5)
    private val progs = HashMap<String, Int>()
    private var cur = 0

    fun init(): Boolean {
        ok = false
        val version = GLES30.glGetString(GLES30.GL_VERSION).orEmpty()
        val ext = GLES30.glGetString(GLES30.GL_EXTENSIONS).orEmpty()
        val floats = "OpenGL ES 3.2" in version || "GL_EXT_color_buffer_float" in ext ||
            "GL_EXT_color_buffer_half_float" in ext
        if (!floats) return false
        return try {
            progs.clear()
            for ((name, src) in listOf("force" to FORCE_FS, "advect" to ADVECT_FS, "vort" to VORT_FS,
                "diff" to DIFF_FS, "div" to DIV_FS, "press" to PRESS_FS, "sub" to SUB_FS, "out" to OUT_FS)) {
                progs[name] = link(name, src)
            }
            GLES30.glGenTextures(5, tex, 0)
            GLES30.glGenFramebuffers(5, fbo, 0)
            for (k in 0 until 5) {
                GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex[k])
                GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RGBA16F, SIM_W, SIM_H, 0,
                    GLES30.GL_RGBA, GLES30.GL_HALF_FLOAT, null)
                GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_NEAREST)
                GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_NEAREST)
                GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[k])
                GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
                    GLES30.GL_TEXTURE_2D, tex[k], 0)
            }
            for (k in 0..2) state[k] = k
            press[0] = 3
            press[1] = 4
            clear()
            ok = true
            true
        } catch (t: Throwable) {
            Log.e("spektr", "maelstrom on the GPU failed to build", t)
            false
        }
    }

    /** One step of the fluid, then its dye into [fieldTex] ([fw] x [fh] palette indices). */
    fun run(f: FrameBuf, fw: Int, fh: Int, fieldTex: Int, outFbo: Int) {
        val v = f.fvals ?: return
        if (v.size < HEAD + LUT + SIM_W) return
        if (v[7] > 0.5f) clear()
        val dt = v[0]
        GLES30.glDisable(GLES30.GL_BLEND)
        GLES30.glViewport(0, 0, SIM_W, SIM_H)
        val a = state[cur]
        val b = state[(cur + 1) % 3]
        val c = state[(cur + 2) % 3]

        // The music into the fluid: a -> b.
        var p = use("force", b, a)
        GLES30.glUniform4f(loc(p, "uForce"), dt * 60f, v[1], v[3], 0f)
        GLES30.glUniform4f(loc(p, "uBurst"), v[4], v[5], v[6], 0f)
        GLES30.glUniform1fv(loc(p, "uBands"), SIM_W, v, HEAD + LUT)
        draw()
        // Carried along itself: b -> a.
        p = use("advect", a, b)
        GLES30.glUniform1f(loc(p, "uDt"), dt)
        draw()
        // The small swirls put back: a -> b, which the diffusion then reads throughout.
        p = use("vort", b, a)
        GLES30.glUniform1f(loc(p, "uDt"), dt)
        GLES30.glUniform1f(loc(p, "uStrength"), 0.6f + v[2] * 2.6f)
        draw()
        // Diffusion, three sweeps from b: b -> a -> c -> a. The dye stops after two.
        var from = b
        for (k in 0 until 3) {
            val to = if (k == 1) c else a
            p = use("diff", to, from)
            bind(1, b)
            GLES30.glUniform1i(loc(p, "uSrc"), 1)
            GLES30.glUniform1f(loc(p, "uDt"), dt)
            GLES30.glUniform1f(loc(p, "uDye"), if (k < 2) 1f else 0f)
            draw()
            from = to
        }
        // The pressure that takes the divergence out: from nothing, 16 sweeps.
        use("div", press[0], a)
        draw()
        for (k in 0 until 16) {
            use("press", press[(k + 1) % 2], press[k % 2])
            draw()
        }
        // Its gradient off the velocity, then the decay: a -> b.
        p = use("sub", b, a)
        bind(1, press[0])
        GLES30.glUniform1i(loc(p, "uPress"), 1)
        GLES30.glUniform1f(loc(p, "uEmit"), dt * 60f)
        draw()
        cur = (cur + 1) % 3

        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, outFbo)
        GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
            GLES30.GL_TEXTURE_2D, fieldTex, 0)
        GLES30.glViewport(0, 0, max(1, fw), max(1, fh))
        val out = progs.getValue("out")
        GLES30.glUseProgram(out)
        bind(0, b)
        GLES30.glUniform1i(loc(out, "uState"), 0)
        GLES30.glUniform2f(loc(out, "uOut"), fw.toFloat(), fh.toFloat())
        GLES30.glUniform1fv(loc(out, "uLut"), LUT, v, HEAD)
        draw()
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
    }

    /** Program [name] drawing into picture [to], reading picture [from] as `uState`. */
    private fun use(name: String, to: Int, from: Int): Int {
        val p = progs.getValue(name)
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[to])
        GLES30.glUseProgram(p)
        bind(0, from)
        GLES30.glUniform1i(loc(p, "uState"), 0)
        return p
    }

    private fun bind(unit: Int, k: Int) {
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0 + unit)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex[k])
    }

    private fun draw() = GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3)

    /** A still fluid. */
    private fun clear() {
        GLES30.glClearColor(0f, 0f, 0f, 0f)
        for (k in 0 until 5) {
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[k])
            GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT)
        }
    }

    private fun loc(prog: Int, name: String) = GLES30.glGetUniformLocation(prog, name)

    private fun link(name: String, fs: String): Int {
        fun compile(type: Int, src: String): Int {
            val sh = GLES30.glCreateShader(type)
            GLES30.glShaderSource(sh, src)
            GLES30.glCompileShader(sh)
            val good = IntArray(1)
            GLES30.glGetShaderiv(sh, GLES30.GL_COMPILE_STATUS, good, 0)
            if (good[0] == 0) error("maelstrom $name: " + GLES30.glGetShaderInfoLog(sh))
            return sh
        }
        val prog = GLES30.glCreateProgram()
        val a = compile(GLES30.GL_VERTEX_SHADER, GridRenderer.VS)
        val b = compile(GLES30.GL_FRAGMENT_SHADER, fs)
        GLES30.glAttachShader(prog, a)
        GLES30.glAttachShader(prog, b)
        GLES30.glLinkProgram(prog)
        val good = IntArray(1)
        GLES30.glGetProgramiv(prog, GLES30.GL_LINK_STATUS, good, 0)
        if (good[0] == 0) error("maelstrom $name link: " + GLES30.glGetProgramInfoLog(prog))
        GLES30.glDeleteShader(a)
        GLES30.glDeleteShader(b)
        return prog
    }

    companion object {
        /** The id its frames carry (spektr_android.GPU_FIELD_NAMES). */
        const val ID = 43
        const val SIM_W = 96
        const val SIM_H = 54
        const val HEAD = 8
        const val LUT = 17

        /** Whether this GPU keeps the fluid (set when the surface is made). */
        @Volatile var ok = false

        /** The jet at the middle of the floor, the bands shoving the row above it sideways, and a
         *  burst on a hit. uForce: dt x 60, bass, burst or not. uBurst: its row, column, angle. */
        const val FORCE_FS = """#version 300 es
precision highp float;
uniform highp sampler2D uState;
uniform vec4 uForce;
uniform vec4 uBurst;
uniform float uBands[96];
out vec4 o;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec3 s = texelFetch(uState, p, 0).rgb;
    float emit = uForce.x, bass = uForce.y;
    if (p.y >= 49 && p.y < 53 && p.x >= 45 && p.x < 51) {
        s.x -= (2.0 + bass * 14.0) * emit;
        s.z = clamp(s.z + bass * 0.9 * emit, 0.0, 1.0);
    }
    if (p.y == 52) {
        float mean = 0.0;
        for (int i = 0; i < 96; i++) mean += uBands[i];
        mean /= 96.0;
        s.y += (uBands[p.x] - mean) * 6.0 * emit;
        s.z = clamp(s.z + uBands[p.x] * 0.55 * emit, 0.0, 1.0);
    }
    if (uForce.z > 0.5) {
        vec2 d = vec2(float(p.y) - uBurst.x, float(p.x) - uBurst.y);
        float burst = exp(-dot(d, d) / 18.0);
        s.x += sin(uBurst.z) * burst * 40.0;
        s.y += cos(uBurst.z) * burst * 40.0;
        s.z = clamp(s.z + burst * 0.8, 0.0, 1.0);
    }
    o = vec4(s, 1.0);
}"""

        /** Semi-Lagrangian: each cell traced back through the flow and read there. */
        const val ADVECT_FS = """#version 300 es
precision highp float;
uniform highp sampler2D uState;
uniform float uDt;
out vec4 o;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec3 s = texelFetch(uState, p, 0).rgb;
    float y = clamp(float(p.y) - s.x * uDt, 0.0, 54.0 - 1.001);
    float x = clamp(float(p.x) - s.y * uDt, 0.0, 96.0 - 1.001);
    ivec2 i = ivec2(int(floor(x)), int(floor(y)));
    float fx = x - float(i.x), fy = y - float(i.y);
    vec3 top = mix(texelFetch(uState, i, 0).rgb, texelFetch(uState, i + ivec2(1, 0), 0).rgb, fx);
    vec3 low = mix(texelFetch(uState, i + ivec2(0, 1), 0).rgb, texelFetch(uState, i + ivec2(1, 1), 0).rgb, fx);
    o = vec4(mix(top, low, fy), 1.0);
}"""

        /** Each cell pushed along the gradient of |curl|, by the curl: the walls clamp. */
        const val VORT_FS = """#version 300 es
precision highp float;
uniform highp sampler2D uState;
uniform float uDt;
uniform float uStrength;
out vec4 o;
vec3 at(ivec2 p) { return texelFetch(uState, clamp(p, ivec2(0), ivec2(95, 53)), 0).rgb; }
float curl(ivec2 p) {
    p = clamp(p, ivec2(0), ivec2(95, 53));
    return (at(p + ivec2(1, 0)).x - at(p - ivec2(1, 0)).x) * 0.5
         - (at(p + ivec2(0, 1)).y - at(p - ivec2(0, 1)).y) * 0.5;
}
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec3 s = at(p);
    float w = curl(p);
    float gx = (abs(curl(p + ivec2(1, 0))) - abs(curl(p - ivec2(1, 0)))) * 0.5;
    float gy = (abs(curl(p + ivec2(0, 1))) - abs(curl(p - ivec2(0, 1)))) * 0.5;
    float norm = sqrt(gx * gx + gy * gy) + 1e-5;
    float nx = gx / norm, ny = gy / norm;
    o = vec4(s.x + uStrength * (-nx * w) * uDt, s.y + uStrength * (ny * w) * uDt, s.z, 1.0);
}"""

        /** One Jacobi sweep of diffusion: uSrc what is being diffused, uState the sweep before.
         *  uDye 0: the dye keeps the sweep before (it takes two, the velocity three). */
        const val DIFF_FS = """#version 300 es
precision highp float;
uniform highp sampler2D uState;
uniform highp sampler2D uSrc;
uniform float uDt;
uniform float uDye;
out vec4 o;
vec3 at(ivec2 p) { return texelFetch(uState, clamp(p, ivec2(0), ivec2(95, 53)), 0).rgb; }
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec3 src = texelFetch(uSrc, p, 0).rgb;
    vec3 sum = at(p - ivec2(0, 1)) + at(p + ivec2(0, 1)) + at(p - ivec2(1, 0)) + at(p + ivec2(1, 0));
    vec3 alpha = vec3(0.02, 0.02, 0.05) * uDt;
    vec3 x = (src + alpha * sum) / (1.0 + 4.0 * alpha);
    if (uDye < 0.5) x.z = at(p).z;
    o = vec4(x, 1.0);
}"""

        /** The divergence into g, with the pressure's first guess (nothing) in r. */
        const val DIV_FS = """#version 300 es
precision highp float;
uniform highp sampler2D uState;
out vec4 o;
vec3 at(ivec2 p) { return texelFetch(uState, clamp(p, ivec2(0), ivec2(95, 53)), 0).rgb; }
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    float div = (at(p + ivec2(1, 0)).y - at(p - ivec2(1, 0)).y) * 0.5
              + (at(p + ivec2(0, 1)).x - at(p - ivec2(0, 1)).x) * 0.5;
    o = vec4(0.0, div, 0.0, 1.0);
}"""

        const val PRESS_FS = """#version 300 es
precision highp float;
uniform highp sampler2D uState;
out vec4 o;
float at(ivec2 p) { return texelFetch(uState, clamp(p, ivec2(0), ivec2(95, 53)), 0).r; }
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    float div = texelFetch(uState, p, 0).g;
    float sum = at(p - ivec2(0, 1)) + at(p + ivec2(0, 1)) + at(p - ivec2(1, 0)) + at(p + ivec2(1, 0));
    o = vec4((sum - div) * 0.25, div, 0.0, 1.0);
}"""

        const val SUB_FS = """#version 300 es
precision highp float;
uniform highp sampler2D uState;
uniform highp sampler2D uPress;
uniform float uEmit;
out vec4 o;
float pr(ivec2 p) { return texelFetch(uPress, clamp(p, ivec2(0), ivec2(95, 53)), 0).r; }
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec3 s = texelFetch(uState, p, 0).rgb;
    float gy = (pr(p + ivec2(0, 1)) - pr(p - ivec2(0, 1))) * 0.5;
    float gx = (pr(p + ivec2(1, 0)) - pr(p - ivec2(1, 0))) * 0.5;
    float slow = pow(0.995, uEmit);
    o = vec4((s.x - gy) * slow, (s.y - gx) * slow, clamp(s.z * pow(0.997, uEmit), 0.0, 1.0), 1.0);
}"""

        /** The dye at the screen's own detail, smooth between the sim's cells: the ramp's index,
         *  nothing under 0.06, as the terminal's dots. */
        const val OUT_FS = """#version 300 es
precision highp float;
uniform highp sampler2D uState;
uniform vec2 uOut;
uniform float uLut[17];
out vec4 o;
float dye(ivec2 p) { return texelFetch(uState, clamp(p, ivec2(0), ivec2(95, 53)), 0).b; }
void main() {
    vec2 s = gl_FragCoord.xy / uOut * vec2(96.0, 54.0) - 0.5;
    ivec2 i = ivec2(floor(s));
    vec2 f = s - vec2(i);
    float v = mix(mix(dye(i), dye(i + ivec2(1, 0)), f.x),
                  mix(dye(i + ivec2(0, 1)), dye(i + ivec2(1, 1)), f.x), f.y);
    int q = int(floor(clamp(v, 0.0, 1.0) * 16.0 + 0.5));
    o = vec4(v > 0.06 ? uLut[q] / 255.0 : 1.0, 0.0, 0.0, 1.0);
}"""
    }
}
