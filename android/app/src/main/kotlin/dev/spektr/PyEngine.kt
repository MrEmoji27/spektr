package dev.spektr

import androidx.core.graphics.ColorUtils
import android.content.Context
import android.graphics.Color
import android.util.Log
import com.chaquo.python.PyObject
import com.chaquo.python.Python

/** The colours of one theme, as Android ints. */
data class Palette(val ramp: IntArray, val bg: Int, val fg: Int) {
    // IntArray gives identity equals/hashCode, which would make every recomposition see a "new" palette.
    override fun equals(other: Any?): Boolean =
        this === other || (other is Palette && ramp.contentEquals(other.ramp) && bg == other.bg && fg == other.fg)

    override fun hashCode(): Int = 31 * (31 * ramp.contentHashCode() + bg) + fg

    /** The least share of [fg] small text needs to read on a card (the background, a shade lifted): 4.5 to 1.
     *  About half on black, most of it on a light theme. */
    val softFloor: Float by lazy {
        val ink = fg or OPAQUE
        val paper = ColorUtils.blendARGB(bg or OPAQUE, ink, 0.06f)
        (30..100).firstOrNull { ColorUtils.calculateContrast(ColorUtils.blendARGB(paper, ink, it / 100f), paper) >= 4.5 }
            ?.let { it / 100f } ?: 1f
    }

    /** The accent, as quiet as it can be and still read on the background (4.5 to 1): a message on the stage. */
    val quietAccent: Int by lazy {
        val hot = (ramp.lastOrNull() ?: fg) or OPAQUE
        val paper = bg or OPAQUE
        (60..100).map { ColorUtils.blendARGB(paper, hot, it / 100f) }
            .firstOrNull { ColorUtils.calculateContrast(it, paper) >= 4.5 } ?: hot
    }

    private companion object { const val OPAQUE = 0xFF000000.toInt() }
}

/** A theme as the picker draws it: its name, its chrome, and a few ramp colours. */
data class ThemeSwatch(val name: String, val bg: Int, val fg: Int, val colors: IntArray) {
    override fun equals(other: Any?): Boolean =
        this === other || (other is ThemeSwatch && name == other.name && colors.contentEquals(other.colors))

    override fun hashCode(): Int = 31 * name.hashCode() + colors.contentHashCode()
}

/** The Kotlin side of the one boundary that matters in this port: a Chaquopy `spektr_android.Engine` plus everything Kotlin reads out of Python. */
class PyEngine private constructor(
    private val engine: PyObject,
    /** Every mode the picker may offer. Hidden octant variants are not among them. */
    val modes: List<String>,
    val themes: List<String>,
    /** Which of [modes] are scenes rather than modes — the entries Python answers with parameters instead of a picture, for the GLES view. */
    val scenes: Set<String>,
    /** The family each mode belongs to, for the picker's sections. */
    val groups: Map<String, String>,
) {
    /** Interleaved float32 little-endian stereo PCM — `AudioRecord`'s ENCODING_PCM_FLOAT. */
    fun push(pcm: ByteArray) {
        engine.callAttr("push", pcm)
    }

    /** One frame of [mode] at this grid size. */
    fun render(mode: String, w: Int, h: Int): FrameBuf? {
        val buf = engine.callAttr("render", mode, w, h)
        return FrameBuf.parse(buf.toJava(ByteArray::class.java))
    }

    /** Every theme's colours, for painting the picker. */
    fun swatches(): List<ThemeSwatch> =
        engine.callAttr("theme_swatches").asList().map { row ->
            val cells = row.asList().map { it.toString() }
            ThemeSwatch(
                name = cells[0],
                bg = hexToArgb(cells[1]),
                fg = hexToArgb(cells[2]),
                colors = IntArray(cells.size - 3) { hexToArgb(cells[it + 3]) },
            )
        }

    /** `[fps, dt ms, energy, onsets/s, peak band, peak sample]` since the last call. */
    fun stats(): DoubleArray {
        val row = engine.callAttr("stats").asList()
        return DoubleArray(row.size) { row[it].toDouble() }
    }

    /** Switches theme and returns its colours, or null if there is no such theme. */
    fun useTheme(name: String, oled: Boolean): Palette? {
        val hexes = engine.callAttr("use_theme", name, oled)?.asList() ?: return null
        return toPalette(hexes, "theme '$name'")
    }

    /** The current theme's six colours: [low, mid, high, accent, bg, fg]. */
    fun themeSpec(): List<String> =
        engine.callAttr("theme_spec").asList().map { it.toString() }

    /** Draw with these six colours (bg and fg "" to derive them), unsaved; returns the palette. */
    fun previewTheme(c: List<String>): Palette? =
        toPalette(engine.callAttr("preview_theme", *c.toTypedArray()).asList(), "preview")

    /** The theme these colours look like on screen, or "" when they are their own. */
    fun lookAlike(c: List<String>): String =
        engine.callAttr("look_alike", *c.toTypedArray()).toString()

    /** Save as a user theme; returns the name it was saved under. */
    fun saveTheme(name: String, c: List<String>): String =
        engine.callAttr("save_theme", name, *c.toTypedArray()).toString()

    fun deleteTheme(name: String): Boolean =
        engine.callAttr("delete_theme", name).toBoolean()

    /** Every theme the picker offers, built-in and the user's. */
    fun themeNames(): List<String> =
        engine.callAttr("theme_names").asList().map { it.toString() }

    fun userThemes(): List<String> =
        engine.callAttr("user_theme_names").asList().map { it.toString() }

    /** Toggles true black and returns the colours that follow from it. */
    /** Christmas Tree in its own colours (the "christmas" theme, that mode's only) or the theme's. */
    fun setTreeColours(on: Boolean): Boolean = engine.callAttr("set_tree_colours", on).toBoolean()

    /** The tree's own colours, in the order its tinted frames index them (bridge `tree_hexes`). */
    fun treePalette(): Palette = Palette(
        ramp = engine.callAttr("tree_hexes").asList().map { hexToArgb(it.toString()) }.toIntArray(),
        bg = hexToArgb("#000000"),
        fg = hexToArgb("#ffe9a8"),
    )

    fun setOled(on: Boolean): Palette? =
        toPalette(engine.callAttr("set_oled", on).asList(), "oled")

    /** What the tablet is playing, for the lyric modes. `age`: seconds since the position was read. */
    fun setTrack(title: String, artist: String, duration: Double, position: Double, playing: Boolean, age: Double) {
        engine.callAttr("set_track", title, artist, duration, position, playing, age)
    }

    /** Raise the calling (render) thread to display priority. */
    fun boostThisThread() {
        engine.callAttr("boost_me")
    }

    fun setListening(on: Boolean) {
        engine.callAttr("set_listening", on)
    }

    /** The GPU's textures are new: the next frame of a scene with textures sends them again. */
    fun resendGpuStatic() {
        engine.callAttr("resend_gpu_static")
    }

    /** GPU scene ids this GPU cannot draw; the engine draws those itself. */
    fun setGpuOff(ids: Collection<Int>) {
        engine.callAttr("set_gpu_off", ids.toIntArray())
    }

    fun setGpuDots(on: Boolean) {
        engine.callAttr("set_gpu_dots", on)
    }

    fun uclampState(): String = engine.callAttr("uclamp_state").toString()

    fun analyserTid(): Int = engine.callAttr("analyser_tid").toInt()

    fun profile(hops: Int) {
        engine.callAttr("profile", hops)
    }

    /** Debug builds: play a wav into the analyser at real speed. */
    fun replay(path: String): Boolean = engine.callAttr("replay", path).toBoolean()

    /** Fonts a lyric mode may be drawn in. */
    fun lyricFonts(mode: String = "", w: Int = 0, h: Int = 0): List<String> =
        engine.callAttr("lyric_fonts", mode, w, h).asList().map { it.toString() }

    /** Draw [mode]'s words in [key]; "" puts back the mode's own font. Returns what Python took. */
    fun setModeFont(mode: String, key: String): String = engine.callAttr("set_mode_font", mode, key).toString()

    /** `waiting`, `searching`, `ready` or `none`. */
    fun lyricsState(): String = engine.callAttr("lyrics_state").toString()

    /** The doctor's engine rows: [area, name, value, status, advice]. Takes about two seconds. */
    fun doctor(w: Int, h: Int, mode: String, fps: Int): List<List<String>> =
        engine.callAttr("doctor", w, h, mode, fps).asList().map { row -> row.asList().map { it.toString() } }

    /** Draw the field rather than glyphs — see [EngineManager.smooth]. */
    fun setFieldMode(on: Boolean) {
        engine.callAttr("set_field_mode", on)
    }

    /** Manual trim on the analyser, clamped by Python; returns what it settled on. */
    fun setSensitivity(value: Float): Float =
        engine.callAttr("set_sensitivity", value).toDouble().toFloat()

    /** How many bars the meter modes draw; 0 fits the grid. */
    fun setBands(count: Int): Int =
        engine.callAttr("set_bands", count).toInt()

    /** The motion profile — desktop's settings-panel `motion` row. */
    fun setMotion(name: String): String =
        engine.callAttr("set_motion", name).toString()

    /** "original" (Indian scripts in Latin letters) or "native" (their own letters, see [LyricOverlay]). */
    fun setLyricScript(name: String): String =
        engine.callAttr("set_lyric_script", name).toString()

    /** "off" or "convert": romanised words in their own script, native script only. */
    fun setNativeLetters(name: String): String =
        engine.callAttr("set_native_letters", name).toString()

    /** The old name, kept working for callers that still use it. */
    fun setHindiLetters(name: String): String = setNativeLetters(name)

    /** "left", "centre" or "right": where the Lyrics mode puts its lines. */
    fun setLyricAlign(name: String): String =
        engine.callAttr("set_lyric_align", name).toString()

    /** How far the words run behind the player, in ms; returns what the engine kept. */
    fun setLyricDelay(ms: Int): Int =
        engine.callAttr("set_lyric_delay", ms).toInt()

    /** The last frame's native-script lines, encoded (spektr_android.Engine.overlay). */
    fun overlay(): String =
        engine.callAttr("overlay").toString()

    /** "real" (Lyrics and Lyric Line drawn by [LyricStage]) or "grid" (the engine draws them). */
    /** Stop, the glide way: the music turned down to silence over [seconds] (Engine.wind_down). */
    fun windDown(seconds: Double) {
        engine.callAttr("wind_down", seconds)
    }

    /** The music at full volume again (Engine.wind_clear). */
    fun windClear() {
        engine.callAttr("wind_clear")
    }

    /** Stop, the morph way: the picture dissolves out over [seconds] (spektr_android.Engine.stop_morph). */
    fun stopMorph(seconds: Double) {
        engine.callAttr("stop_morph", seconds)
    }

    /** The mode morphs back in from nothing (after a stop). */
    fun homeEntrance() {
        engine.callAttr("home_entrance")
    }

    /** The playing song's language by its letters, "" for Latin (spektr_android.Engine.song_language). */
    fun songLanguage(): String =
        engine.callAttr("song_language").toString()

    /** The reading in Latin letters under each native line (spektr_android.Engine.set_second_line). */
    fun setSecondLine(on: Boolean): Boolean =
        engine.callAttr("set_second_line", on).toBoolean()

    fun setLyricText(name: String): String =
        engine.callAttr("set_lyric_text", name).toString()

    /** How the sweep lights a line (Engine.set_lyric_sweep): "smooth", "word" or "line". */
    fun setLyricSweep(name: String): String =
        engine.callAttr("set_lyric_sweep", name).toString()

    /** [key]'s rendering of [text] for a font tile (spektr_android.Engine.font_preview). */
    fun fontPreview(key: String, text: String): String =
        engine.callAttr("font_preview", key, text).toString()

    /** The last frame's words for [LyricStage], encoded (spektr_android.Engine.lyric_stage); the lines only when their id is not [known]. */
    fun lyricStage(known: String): String =
        engine.callAttr("lyric_stage", known).toString()

    private fun toPalette(hexes: List<PyObject>, what: String): Palette? {
        if (hexes.size < 3) {
            Log.w(TAG, "$what gave ${hexes.size} colours, expected bg + fg + ramp")
            return null
        }
        return Palette(
            ramp = IntArray(hexes.size - 2) { hexToArgb(hexes[it + 2].toString()) },
            bg = hexToArgb(hexes[0].toString()),
            fg = hexToArgb(hexes[1].toString()),
        )
    }

    companion object {
        private const val TAG = "spektr"

        fun create(context: Context): PyEngine {
            val py = Python.getInstance()
            val engine = py.getModule("spektr_android").callAttr("Engine")

            val modes = engine.callAttr("mode_names").asList().map { it.toString() }
            val themes = engine.callAttr("theme_names").asList().map { it.toString() }
            val scenes = engine.callAttr("scene_names").asList().map { it.toString() }.toSet()
            val families = engine.callAttr("mode_groups").asList().map { it.toString() }
            val groups = modes.zip(families).toMap()
            require(modes.isNotEmpty()) { "the engine offers no modes" }
            require(themes.isNotEmpty()) { "the engine offers no themes" }

            Log.i(
                TAG,
                "engine up: ${modes.size} modes (${scenes.size} scenes), ${themes.size} themes; " +
                    py.getModule("spektr_android").get("FAST_FFT").toString(),
            )
            return PyEngine(engine, modes, themes, scenes, groups)
        }

        fun hexToArgb(hex: String): Int {
            val s = hex.trim().removePrefix("#")
            val r = s.substring(0, 2).toInt(16)
            val g = s.substring(2, 4).toInt(16)
            val b = s.substring(4, 6).toInt(16)
            return Color.rgb(r, g, b)
        }
    }
}
