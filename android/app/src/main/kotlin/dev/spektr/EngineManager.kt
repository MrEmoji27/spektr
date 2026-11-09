package dev.spektr

import android.content.Context
import android.content.SharedPreferences
import android.content.pm.ApplicationInfo
import android.os.Build
import android.os.PerformanceHintManager
import android.os.Process
import android.util.Log
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.newSingleThreadContext
import kotlinx.coroutines.withContext
import kotlin.math.min

/**
 * App-scoped owner of the Python engine and the frame pipeline.
 *
 * One thread ("spektr-py") carries every Python call: construction, pushes
 * from the capture thread, the theme switch and one render per frame tick.
 * That serialises the engine's only shared mutable state (its ring buffer,
 * palette and mode scratch) without locks, and it keeps the JNI crossing off
 * the main thread.
 *
 * The render loop is paced at ~30 fps — the design's target rate, half the
 * desktop's, because every frame costs a JNI crossing and the panel is
 * watched from across a room. Frames are produced even while the user has not
 * consented yet, so the first post-consent picture is not a blank grid.
 */
object EngineManager {

    /** What a fresh install starts on. Kaleidoscope is a half-block mode, so it exercises the background plane on day one. */
    const val DEFAULT_MODE = "Kaleidoscope"
    const val DEFAULT_THEME = "gruvbox"
    private const val DEFAULT_BANDS = 16
    private const val DEFAULT_MOTION = "snappy"

    private const val PREFS = "spektr"
    private const val KEY_MODE = "mode"
    private const val KEY_THEME = "theme"
    private const val KEY_OLED = "oled"
    private const val KEY_SENSITIVITY = "sensitivity"
    private const val KEY_SMOOTH_MODES = "smooth_modes"
    private const val KEY_FPS = "fps"
    private const val KEY_GLOW = "glow"
    private const val KEY_FULL_SCREEN = "full_screen"
    private const val KEY_INTRO_RAMP = "intro_ramp"
    private const val KEY_INTRO_BG = "intro_bg"

    /** Frame rates the loop may aim for. The tablet's panel runs at 120 Hz; 30 was the old fixed rate. */
    val FPS_CHOICES = listOf(30, 60, 90, 120)
    private const val DEFAULT_FPS = 60

    /** How strong the GPU glow over the picture is. */
    val GLOW_CHOICES = listOf("off", "soft", "strong")
    private const val DEFAULT_GLOW = "soft"

    /**
     * Modes that look right smooth out of the box: the ones that compute a continuous field
     * (a plate, a plasma, a dither) where more resolution is only a finer picture. Modes that
     * lay out digits, meters or text for the grid (VFD, Bars, Readout) stay as cells. The
     * user can flip any mode either way; the choice is kept per mode.
     */
    val DEFAULT_SMOOTH = setOf(
        "Chladni", "Chladni Flow", "Chladni Extreme", "Plasma", "Kaleidoscope",
        "Dither", "Dither Storm", "Dither Storm Extreme", "Valentine", "Locket",
        "Locket Beat", "Maelstrom", "Swell",
    )
    // "rows2", not "rows": auto came in as the new default (2026-11-08), so a row count saved
    // before it is not carried over; a count picked since is.
    private const val KEY_ROWS = "rows2"
    private const val KEY_LYRIC_SCRIPT = "lyric_script"
    private const val KEY_NATIVE_LETTERS = "native_letters"
    private const val KEY_HINDI_LETTERS = "hindi_letters"
    private const val KEY_LYRIC_DELAY = "lyric_delay_ms"
    private const val KEY_LYRIC_ALIGN = "lyric_align"
    private const val KEY_LYRIC_TEXT = "lyric_text"
    private const val KEY_CLASSIC_LYRICS = "classic_lyrics"
    private const val KEY_BANDS = "bands"
    private const val KEY_MOTION = "motion"
    private const val KEY_SHUFFLE = "shuffle"
    private const val KEY_SHUFFLE_SCOPE = "shuffle_scope"
    private const val KEY_SHUFFLE_SECONDS = "shuffle_seconds"

    val SHUFFLE_SCOPES = listOf("modes", "themes", "both")
    val SHUFFLE_SECONDS = listOf(8, 15, 30, 60)
    /** With "both", the theme changes every third step, as on the desktop. */
    private const val SHUFFLE_THEME_EVERY = 3

    private val pyContext = newSingleThreadContext("spektr-py")
    private val scope = CoroutineScope(pyContext + SupervisorJob())

    var engine: PyEngine? by mutableStateOf(null)
        private set
    var error: String? by mutableStateOf(null)
        private set

    /** The newest parsed frame, drawn by [GridView]. */
    var lastFrame: FrameBuf? by mutableStateOf(null)
        private set

    /**
     * Set by the GPU grid view: takes a frame straight from the render thread, true if it took it.
     *
     * Through [lastFrame] every frame was a Compose state write, a recomposition on the UI thread
     * and only then a requestRender: 37% of a core spent on bookkeeping. On a tablet capping its
     * power budget that came out of the Python threads' clock. [lastFrame] still changes when the
     * kind of frame does (grid or scene), which is what picks the view.
     */
    @Volatile var frameSink: ((FrameBuf) -> Boolean)? = null

    /**
     * Set by the GPU grid view: runs a job on its GL thread, false if it cannot.
     *
     * MediaTek's FPSGO sets the CPU clock from the work of the thread that hands frames to the
     * screen. With Python rendering on its own thread the GL thread did a quarter millisecond a
     * frame, so FPSGO held the big cores at 700 MHz of 2.6 GHz and Python ran four times slow.
     * Rendering on the GL thread puts the real work where FPSGO looks.
     */
    @Volatile var glRunner: ((Runnable) -> Boolean)? = null

    /** Modes the GPU grid view draws from numbers; the bridge's GPU_DOT_NAMES. */
    private val GPU_DOT_MODES = setOf("Crosscurrent")
    private var gpuDotsOn = false
    private var listeningOn = true

    private fun renderOn(run: ((Runnable) -> Boolean)?, job: () -> FrameBuf?): FrameBuf? {
        if (run == null) return job()
        val done = java.util.concurrent.CountDownLatch(1)
        var out: FrameBuf? = null
        var err: Throwable? = null
        val posted = run(Runnable {
            try { out = job() } catch (t: Throwable) { err = t } finally { done.countDown() }
        })
        if (!posted) return job()
        // A paused GL thread runs no events: skip the frame rather than hang the loop.
        if (!done.await(500, java.util.concurrent.TimeUnit.MILLISECONDS)) return null
        err?.let { throw it }
        return out
    }

    /** One grid cell in pixels, as the grid view measured it: where [LyricOverlay] puts each line. */
    @Volatile var cellW = 0f
    @Volatile var cellH = 0f

        /** The native-script lines being drawn now, read by [LyricOverlay] on the UI thread. */
    @Volatile var overlayText: String = ""
        private set

    /** Set by [LyricOverlay]: redraw it (called from the render thread). */
    @Volatile var overlayInvalidate: (() -> Unit)? = null

    private fun publishOverlay(text: String?) {
        val t = text ?: ""
        if (t == overlayText) return
        overlayText = t
        overlayInvalidate?.invoke()
    }

    /** The words [LyricStage] draws now, parsed on the render thread; null when the grid has them. */
    @Volatile var stage: StageSheet? = null
        private set

    /** Set by [LyricStage]: redraw it (called from the render thread). */
    @Volatile var stageInvalidate: (() -> Unit)? = null

    private fun publishStage(text: String?) {
        val next = if (text.isNullOrEmpty()) null else StageSheet.parse(text, stage)
        if (next == null && stage == null) return
        stage = next
        stageInvalidate?.invoke()
    }

        private fun deliver(f: FrameBuf) {
        val last = lastFrame
        val sink = frameSink
        if (sink != null && last != null && last.isScene == f.isScene && sink(f)) return
        lastFrame = f
    }

    /**
     * The selected mode. Read by the render loop every tick and by the chrome,
     * so it is Compose state rather than a plain field.
     *
     * Switching is a pure assignment: Python takes the mode name per render
     * call and drops the previous mode's scratch itself. Nothing has to be
     * torn down, so a switch cannot half-apply and cannot race a frame.
     */
    var mode by mutableStateOf(DEFAULT_MODE)
        private set

    var theme by mutableStateOf(DEFAULT_THEME)
        private set

    /** Colours of the current theme; null until the engine has loaded one. */
    var palette: Palette? by mutableStateOf(null)
        private set

    /**
     * True black. An OLED pixel showing #000000 is off, so this is the
     * difference between a dark theme and a dark *screen* — and on this panel
     * it is most of the picture.
     */
    var oled by mutableStateOf(false)
        private set

    /** Manual trim on the analyser, 0.15..8. Desktop's `[` and `]`. */
    var sensitivity by mutableStateOf(1.0f)
        private set

    /**
     * How many spectrum bars the meter modes draw - desktop's band-count
     * setting, with 0 meaning "fit the grid". The engine re-resolves its
     * springs and drops mode scratch on a change, so applying one is a single
     * frame of new geometry and nothing else.
     */
    val BAND_CHOICES = listOf(0, 12, 16, 24, 32, 48, 64)
    var bands by mutableStateOf(DEFAULT_BANDS)
        private set

    /**
     * The motion profile — desktop's `motion` row.
     *
     * The names are Python's (`spektr_audio.motion.PROFILES`); this list only
     * decides what the settings screen offers, and Python re-validates
     * whatever it is handed, so a name that drifts out of sync degrades to
     * "the engine kept the old one" rather than a crash.
     */
    val MOTION_CHOICES = listOf("snappy", "glide")
    var motion by mutableStateOf(DEFAULT_MOTION)
        private set

    /**
     * Draw the picture rather than the glyphs.
     *
     * A cell is not a pixel: Chladni computes a smooth nodal field and then
     * picks one half-block to stand for each cell, which on this screen means
     * a 118x34 mosaic of a thing that had far more detail in it. With this on
     * the mode is run at a higher grid and the field it computed is sent
     * whole, to be blitted and filtered — smooth curves instead of stairs.
     */
    /** Per mode: which modes draw their field as pixels rather than as glyphs. */
    var smoothModes: Set<String> by mutableStateOf(DEFAULT_SMOOTH)
        private set

    /** Whether the mode on screen is drawn smooth. Scenes are never cells, so never "smooth". */
    val smooth: Boolean get() = mode in smoothModes && mode !in scenes

    var fps by mutableStateOf(DEFAULT_FPS)
        private set

    var glow by mutableStateOf(DEFAULT_GLOW)
        private set

    /** Hide the status and gesture bars. On by default: the picture is the point. */
    var fullScreen by mutableStateOf(true)
        private set

    fun useFullScreen(on: Boolean) {
        fullScreen = on
        prefs?.edit()?.putBoolean(KEY_FULL_SCREEN, on)?.apply()
    }

    /** What Python was last told, so the loop only calls across when it changes. */
    private var fieldOn = false

    /**
     * The scene family: entries the picker offers that are not modes at all.
     *
     * Python names them, rather than this list being written twice — the
     * engine is the authority on what it can render, and a hardcoded copy
     * here is a thing to forget when one is added. Empty until the engine is
     * up, which is fine: nothing can be selected before then.
     *
     * Selecting one costs nothing to set up. A scene needs no grid, no field
     * scale and no smooth toggle; Python answers with forty floats and the GL
     * surface draws the frame itself.
     */
    var scenes: Set<String> by mutableStateOf(emptySet())
        private set

    /**
     * How many rows of cells to fit on the screen — the app's resolution.
     *
     * This is the single number that decides how coarse everything looks. At
     * 40 rows the tablet gets a 118x34 grid, and the modes that draw at cell
     * resolution rather than into braille dots — Needle's dial and pointer,
     * VU's meters — are working with 21x42 pixel pixels. Needle's shaft is
     * about two cells wide whatever the grid, so at 40 rows it is a 42-pixel
     * bar, and it reads as a broken mode rather than a coarse one.
     *
     * More rows means smaller glyphs and a finer picture, at the cost of more
     * cells to compute and draw. Which trade is right depends on the screen
     * and on how far away it is, so it is a setting rather than a constant.
     */
    val ROW_CHOICES = listOf(24, 32, 40, 56, 72)

    /** [targetRows] value for "auto": rows from the screen's height and orientation ([autoRowsFor]). */
    const val AUTO_ROWS = 0

    var targetRows by mutableStateOf(AUTO_ROWS)
        private set

    /** What auto came to on this screen as it is held now; shown in settings. */
    var autoRows by mutableStateOf(40)
        private set

    /**
     * One row's height in dp, by orientation, taken from the tablet the app is tuned on (Lenovo
     * TB132FU, 2x density): landscape 768 dp / 40 rows, portrait 1280 dp / 72 rows. Any other
     * screen gets as many rows of that height as its own height holds, so a phone in portrait gets
     * fewer, a bigger tablet more, and each looks as fine-grained as the tablet does.
     */
    private const val ROW_DP_LANDSCAPE = 768f / 40f
    private const val ROW_DP_PORTRAIT = 1280f / 72f

    /** The auto row count for a view [wPx] x [hPx] at [density] pixels per dp. */
    fun autoRowsFor(wPx: Int, hPx: Int, density: Float): Int {
        if (wPx <= 0 || hPx <= 0 || density <= 0f) return 40
        val hDp = hPx / density
        val row = if (hPx > wPx) ROW_DP_PORTRAIT else ROW_DP_LANDSCAPE
        return Math.round(hDp / row).coerceIn(16, 120)
    }

    /** The grid's own report of what auto came to; a change is a new shape for the render loop. */
    fun noteAutoRows(rows: Int) {
        if (rows == autoRows) return
        autoRows = rows
        if (targetRows == AUTO_ROWS) {
            fieldScale = 2
            renderEma = 0.0
        }
    }

    /**
     * Cells the field path may ask a mode for, whatever the screen. A ceiling
     * against an enormous display, not the working limit — [fieldScale] is
     * what actually decides, and it decides by timing the renders.
     */
    private const val FIELD_CELL_BUDGET = 160_000

    /**
     * The field multiplier adapts, because the right one is per mode.
     *
     * Measured at 4x the tablet's grid: Chladni costs 1.4 ms a frame, Tunnel
     * In 11.5. Same cell count — the difference is that Chladni's half-blocks
     * carry two picture rows per cell where braille carries eight, so the
     * braille modes are filling four times the pixels and doing more work per
     * pixel to do it. A fixed multiplier is therefore either wasted detail on
     * one or a dropped frame on the other.
     *
     * So it is a control loop on the measured render time instead: climb while
     * frames are cheap, back off when they are not. The gap between the two
     * thresholds is hysteresis — without it the scale oscillates every frame
     * around whatever value happens to sit on the boundary.
     */
    // Shares of one frame at the chosen rate: 14 and 6 ms were these at the old 30 fps.
    private const val FIELD_SHARE_HIGH = 0.42
    private const val FIELD_SHARE_LOW = 0.18
    private const val FIELD_SCALE_MAX = 6
    private var fieldScale = 2
    private var renderEma = 0.0

    /** Every theme's colours, for the picker. Empty until [loadSwatches]. */
    var swatches: List<ThemeSwatch> by mutableStateOf(emptyList())
        private set

    /**
     * Fetches the picker's colours, once, on the Python thread.
     *
     * Called when the theme picker opens rather than at startup: it is 70 ms
     * of ramp interpolation that most sessions never need, and 70 ms added to
     * a launch is 70 ms of black screen.
     */
    fun loadSwatches() {
        if (swatches.isNotEmpty()) return
        val e = engine ?: return
        scope.launch {
            try {
                swatches = e.swatches()
            } catch (t: Throwable) {
                // The picker falls back to plain names; it is not worth an
                // error screen over, and the names still select correctly.
                Log.w("spektr", "could not read theme swatches", t)
            }
        }
    }

    /** Grid dimensions in cells, written by the view, read by the render loop. */
    var gridW by mutableStateOf(0)
        private set
    var gridH by mutableStateOf(0)
        private set

    private var prefs: SharedPreferences? = null
    private var renderJob: kotlinx.coroutines.Job? = null

    /** Read from the manifest flag rather than BuildConfig, which this module does not generate. */
    private var debuggable = false

    /** Builds the engine once per process. Interpreter + numpy import is ~0.5 s, so the UI shows a loading state meanwhile. */
    /** The colours last on screen (a picked or a shuffled theme), kept so the start screen can wear
     *  them before Python is up. */
    var introRamp: IntArray by mutableStateOf(IntArray(0))
        private set
    var introBg: Int by mutableStateOf(0xFF000000.toInt())
        private set

    private fun rememberIntro(p: Palette) {
        // In memory too: reopening the app often reuses the running process, where start() does not
        // read the stored colours again, and the intro wore the theme of the process's first launch.
        introRamp = p.ramp.copyOf()
        introBg = p.bg
        prefs?.edit()
            ?.putString(KEY_INTRO_RAMP, p.ramp.joinToString(","))
            ?.putInt(KEY_INTRO_BG, p.bg)
            ?.apply()
    }

    fun start(context: Context) {
        if (engine != null || error != null) return
        val store = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        prefs = store
        introRamp = store.getString(KEY_INTRO_RAMP, null)?.split(",")
            ?.mapNotNull { it.toIntOrNull() }?.toIntArray() ?: IntArray(0)
        introBg = store.getInt(KEY_INTRO_BG, 0xFF000000.toInt())
        debuggable = (context.applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0
        scope.launch {
            engine = try {
                val e = PyEngine.create(context)
                // The render runs on this thread; give it display priority, as the UI thread has.
                runCatching { e.boostThisThread() }
                // Nice and pinning choose the core; the hint session sets its clock. Without it
                // schedutil read two half-busy threads as light load, and the analyser's cost
                // doubled for seconds at a time on a big core at a third of its top clock.
                if (Build.VERSION.SDK_INT >= 31) runCatching {
                    val tids = listOf(Process.myTid(), e.analyserTid()).filter { it > 0 }.toIntArray()
                    hint = context.getSystemService(PerformanceHintManager::class.java)
                        ?.createHintSession(tids, hintBudget(steady))
                    hintTarget = steady
                    if (debuggable) Log.i("spektr", "hint session: ${hint != null} for ${tids.toList()}, uclamp ${e.uclampState()}")
                }

                // A saved name is not trusted to still exist: modes get
                // renamed and themes get dropped, and a build that starts on a
                // name the engine no longer has would fail on the first render
                // with nothing on screen to explain it.
                scenes = e.scenes
                themeNames = e.themes
                userThemes = e.userThemes()
                mode = store.getString(KEY_MODE, null)?.takeIf { it in e.modes } ?: DEFAULT_MODE
                oled = store.getBoolean(KEY_OLED, false)
                sensitivity = e.setSensitivity(store.getFloat(KEY_SENSITIVITY, 1.0f))
                bands = e.setBands(store.getInt(KEY_BANDS, DEFAULT_BANDS))
                motion =
                    e.setMotion(store.getString(KEY_MOTION, null) ?: DEFAULT_MOTION)
                lyricScript = e.setLyricScript(store.getString(KEY_LYRIC_SCRIPT, null) ?: "original")
                val savedNativeLetters = store.getString(KEY_NATIVE_LETTERS, null)
                    ?: store.getString(KEY_HINDI_LETTERS, null) ?: "off"
                nativeLetters = e.setNativeLetters(savedNativeLetters)
                if (savedNativeLetters != "off" || store.getString(KEY_HINDI_LETTERS, null) != null) {
                    store.edit().putString(KEY_NATIVE_LETTERS, nativeLetters)
                        .remove(KEY_HINDI_LETTERS).apply()
                }
                lyricDelayMs = e.setLyricDelay(store.getInt(KEY_LYRIC_DELAY, 0))
                lyricAlign = e.setLyricAlign(store.getString(KEY_LYRIC_ALIGN, null) ?: "left")
                classicLyrics = store.getBoolean(KEY_CLASSIC_LYRICS, false)
                // Grid lyrics are hidden until unlocked: locked, it is always real text.
                lyricText = e.setLyricText(
                    if (classicLyrics) store.getString(KEY_LYRIC_TEXT, null) ?: "real" else "real")
                smoothModes = store.getStringSet(KEY_SMOOTH_MODES, null)?.toSet() ?: DEFAULT_SMOOTH
                fps = store.getInt(KEY_FPS, DEFAULT_FPS).takeIf { it in FPS_CHOICES } ?: DEFAULT_FPS
                glow = store.getString(KEY_GLOW, null)?.takeIf { it in GLOW_CHOICES } ?: DEFAULT_GLOW
                fullScreen = store.getBoolean(KEY_FULL_SCREEN, true)
                targetRows = store.getInt(KEY_ROWS, AUTO_ROWS).let { r ->
                    if (r in ROW_CHOICES) r else AUTO_ROWS
                }
                shuffleScope = store.getString(KEY_SHUFFLE_SCOPE, null)?.takeIf { it in SHUFFLE_SCOPES } ?: "modes"
                shuffleSeconds = store.getInt(KEY_SHUFFLE_SECONDS, 15).takeIf { it in SHUFFLE_SECONDS } ?: 15
                shuffle = store.getBoolean(KEY_SHUFFLE, false)
                val wanted = store.getString(KEY_THEME, null)?.takeIf { it in e.themes } ?: DEFAULT_THEME
                val loaded = e.useTheme(wanted, oled)
                if (loaded != null) {
                    theme = wanted
                    palette = loaded
                    rememberIntro(loaded)
                } else {
                    theme = DEFAULT_THEME
                    palette = e.useTheme(DEFAULT_THEME, oled)
                        ?: throw IllegalStateException("no theme named '$DEFAULT_THEME'")
                }
                lyricFonts = runCatching { e.lyricFonts() }.getOrDefault(emptyList())
                val picked = HashMap<String, String>()
                for (m in FONT_MODES) {
                    val want = store.getString(KEY_FONT_PREFIX + m, "").orEmpty()
                    if (want.isNotEmpty()) {
                        val took = runCatching { e.setModeFont(m, want) }.getOrDefault("")
                        if (took.isNotEmpty()) picked[m] = took
                    }
                }
                modeFonts = picked
                stopStyle = store.getString(KEY_STOP_STYLE, null)?.takeIf { it in STOP_STYLES } ?: "glide"
                secondLine = runCatching { e.setSecondLine(store.getBoolean(KEY_SECOND_LINE, false)) }.getOrDefault(false)
                wordPop = store.getString(KEY_WORD_POP, null)?.takeIf { it in WORD_POPS } ?: "jump"
                deck = store.getString(KEY_DECK, null)?.takeIf { it in DECKS } ?: "flat"
                lyricSize = store.getString(KEY_LYRIC_SIZE, null)?.takeIf { it in LYRIC_SIZES } ?: "normal"
                lyricSweep = store.getString(KEY_SWEEP, null)?.takeIf { it in SWEEPS } ?: "smooth"
                runCatching { e.setLyricSweep(lyricSweep) }
                stageFonts = (STAGE_MODES + "Bootleg").associateWith { store.getString(KEY_STAGE_FONT_PREFIX + it, "").orEmpty() }
                    .filterValues { v -> v in STAGE_FONT_CHOICES || SCRIPT_FONTS.any { it.key == v } }
                ui.launch { restartShuffle() }
                e
            } catch (t: Throwable) {
                Log.e("spektr", "engine failed to start", t)
                CrashReports.write("engine", "the engine failed to start:\n" + t.stackTraceToString())
                // The class name and the first frame inside our own code, not
                // bare `t.message` — which is null for a NullPointerException,
                // so the screen read "java.lang.NullPointerException" and said
                // nothing whatever about where. With no device on adb, this
                // string is the entire diagnosis, so it has to carry its own
                // location.
                val here = t.stackTrace.firstOrNull { it.className.startsWith("dev.spektr") }
                error = buildString {
                    append(t::class.java.name)
                    t.message?.let { append(": ").append(it) }
                    here?.let {
                        append("\n  at ").append(it.methodName)
                        append(" (").append(it.fileName).append(":").append(it.lineNumber).append(")")
                    }
                    t.cause?.let {
                        append("\n  caused by ").append(it::class.java.simpleName)
                        it.message?.let { m -> append(": ").append(m) }
                    }
                }
                null
            }
        }
    }

    /** RECORD_AUDIO refused: say so on screen rather than drawing silence. */
    fun reportNoAudioPermission() {
        error = "Microphone permission refused.\n" +
            "AudioPlaybackCapture needs RECORD_AUDIO as well as the screen-capture " +
            "consent — without it there is nothing to draw."
    }

    fun setGrid(w: Int, h: Int) {
        gridW = w
        gridH = h
    }

    // `selectMode`/`selectTheme`, not `setMode`/`setTheme`: `var mode` already
    // compiles to a JVM `setMode(String)`, and a function of the same name is
    // a platform declaration clash rather than an overload.
    fun selectMode(name: String) {
        switchMode(name, save = true)
        if (shuffle) restartShuffle()
    }

    private fun switchMode(name: String, save: Boolean) {
        val e = engine ?: return
        if (name == mode || name !in e.modes) return
        mode = name
        // Back to a scale the next mode is certain to afford. Climbing again
        // takes a few frames; inheriting a cheap mode's 6x into an expensive
        // one costs a visible stall on the very first frame of the switch.
        fieldScale = 2
        renderEma = 0.0
        paceEma = 0.0
        paceWarm = PACE_WARMUP - fps   // and a second more, for the governor to clock up to it
        steady = fps
        if (save) prefs?.edit()?.putString(KEY_MODE, name)?.apply()
    }

    /**
     * Switches theme on the Python thread and adopts its colours.
     *
     * [theme] is set optimistically so the chrome names the theme the moment
     * it is tapped, but [palette] only changes when Python has actually
     * switched — a tap that fails leaves the old colours and reverts the name
     * rather than showing a theme the grid is not drawn in.
     */
    /** Every theme the picker offers; the user's own included, so it changes when one is saved. */
    var themeNames: List<String> by mutableStateOf(emptyList())
        private set
    var userThemes: List<String> by mutableStateOf(emptyList())
        private set

    private fun refreshThemes(e: PyEngine) {
        themeNames = e.themeNames()
        userThemes = e.userThemes()
        swatches = emptyList()
        loadSwatches()
    }

    /** The current theme's six colours, for the editor (on the Python thread). */
    suspend fun themeSpec(): List<String> {
        val e = engine ?: return emptyList()
        return kotlinx.coroutines.withContext(pyContext) { e.themeSpec() }
    }

    suspend fun previewTheme(c: List<String>) {
        val e = engine ?: return
        val p = kotlinx.coroutines.withContext(pyContext) { e.previewTheme(c) }
        if (p != null) palette = p
    }

    suspend fun lookAlike(c: List<String>): String {
        val e = engine ?: return ""
        return kotlinx.coroutines.withContext(pyContext) { e.lookAlike(c) }
    }

    fun saveTheme(name: String, c: List<String>, done: () -> Unit) {
        val e = engine ?: return
        scope.launch {
            val saved = e.saveTheme(name, c)
            refreshThemes(e)
            theme = ""                       // so switchTheme takes it even if the name came back the same
            switchTheme(saved, save = true)
            kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Main) { done() }
        }
    }

    /** Back to the theme that was on before the editor opened. */
    fun cancelThemeEdit() {
        val e = engine ?: return
        val name = theme
        scope.launch {
            e.useTheme(name, oled)?.let { palette = it }
        }
    }

    fun deleteTheme(name: String) {
        val e = engine ?: return
        scope.launch {
            if (e.deleteTheme(name)) {
                refreshThemes(e)
                theme = ""
                switchTheme(DEFAULT_THEME, save = true)
            }
        }
    }

    fun selectTheme(name: String) {
        switchTheme(name, save = true)
        if (shuffle) restartShuffle()
    }

    private fun switchTheme(name: String, save: Boolean) {
        val e = engine ?: return
        if (name == theme || name !in themeNames) return
        val previous = theme
        theme = name
        scope.launch {
            val p = e.useTheme(name, oled)
            if (p == null) {
                Log.w("spektr", "theme '$name' was refused by the engine")
                theme = previous
            } else {
                palette = p
                if (save) prefs?.edit()?.putString(KEY_THEME, name)?.apply()
                // The start screen wears whatever was on screen last, a shuffled theme too.
                rememberIntro(p)
            }
        }
    }

    // `useOled`/`useSensitivity` for the same reason as `selectMode`: the
    // properties already compile to JVM setters of those names.
    fun useOled(on: Boolean) {
        val e = engine ?: return
        if (on == oled) return
        oled = on
        scope.launch {
            e.setOled(on)?.let { palette = it; rememberIntro(it) }
            prefs?.edit()?.putBoolean(KEY_OLED, on)?.apply()
            // The picker's swatches follow true black: read again if they were read already.
            if (swatches.isNotEmpty()) runCatching { e.swatches() }.onSuccess { swatches = it }
        }
    }

    /** Clamps a wanted multiplier to something this grid can afford at all. */
    private fun capScale(want: Int, w: Int, h: Int): Int {
        if (w <= 0 || h <= 0) return 1
        var s = want.coerceIn(1, FIELD_SCALE_MAX)
        while (s > 1 && w.toLong() * h * s * s > FIELD_CELL_BUDGET) s--
        return s
    }

    /**
     * One step of the control loop described on [fieldScale].
     *
     * Driven by a running average rather than the last frame. Individual
     * renders scatter — Chladni at 4x measured 5.7 ms one frame and 10.7 the
     * next — so a per-frame rule steps up and down constantly, and every step
     * changes the field's shape and reallocates the bitmap. The average is
     * cleared after a change because the frames either side of it are
     * measurements of different things.
     */
    private fun adaptScale(renderMs: Double, w: Int, h: Int) {
        renderEma = if (renderEma <= 0.0) renderMs else renderEma * 0.9 + renderMs * 0.1
        val frameMs = 1000.0 / fps
        if (renderEma > FIELD_SHARE_HIGH * frameMs && fieldScale > 1) {
            fieldScale--
            renderEma = 0.0
        } else if (renderEma < FIELD_SHARE_LOW * frameMs && fieldScale < FIELD_SCALE_MAX) {
            // Only climb if the next step is actually available on this grid,
            // or a capped scale reads as "still cheap" forever and the counter
            // runs away from what is being drawn.
            if (capScale(fieldScale + 1, w, h) > fieldScale) {
                fieldScale++
                renderEma = 0.0
            }
        }
    }

    fun useRows(rows: Int) {
        if (rows == targetRows || (rows != AUTO_ROWS && rows !in ROW_CHOICES)) return
        targetRows = rows
        // The grid is about to change shape, so whatever the control loop had
        // learned about render cost at the old one is no longer about this.
        fieldScale = 2
        renderEma = 0.0
        prefs?.edit()?.putInt(KEY_ROWS, rows)?.apply()
    }

    /** Smooth on or off for the mode on screen only; kept per mode. */
    fun useSmooth(on: Boolean) {
        if (mode in scenes) return
        smoothModes = if (on) smoothModes + mode else smoothModes - mode
        prefs?.edit()?.putStringSet(KEY_SMOOTH_MODES, smoothModes)?.apply()
    }

    fun useFps(value: Int) {
        if (value !in FPS_CHOICES) return
        fps = value
        prefs?.edit()?.putInt(KEY_FPS, value)?.apply()
    }

    fun useGlow(value: String) {
        if (value !in GLOW_CHOICES) return
        glow = value
        prefs?.edit()?.putString(KEY_GLOW, value)?.apply()
    }

    fun useSensitivity(value: Float) {
        val e = engine ?: return
        scope.launch {
            val settled = e.setSensitivity(value)
            sensitivity = settled
            prefs?.edit()?.putFloat(KEY_SENSITIVITY, settled)?.apply()
        }
    }

    /** Sets the bar count and keeps the clamped result, exactly as sensitivity does. */
    fun useBands(count: Int) {
        val e = engine ?: return
        scope.launch {
            bands = e.setBands(count)
            prefs?.edit()?.putInt(KEY_BANDS, bands)?.apply()
        }
    }

    /** Sets the motion profile and keeps what the engine settled on. */
    /** "original" or "native": see [PyEngine.setLyricScript]. */
    var lyricScript by mutableStateOf("original")
        private set

    /** Words this many ms behind the player (a Bluetooth headset is about 150-250). */
    var lyricDelayMs by mutableStateOf(0)
        private set

    var lyricAlign by mutableStateOf("left")
        private set

    val LYRIC_ALIGNS = listOf("left", "centre", "right")

    fun useLyricAlign(name: String) {
        val e = engine ?: return
        if (name !in LYRIC_ALIGNS) return
        scope.launch {
            lyricAlign = e.setLyricAlign(name)
            prefs?.edit()?.putString(KEY_LYRIC_ALIGN, lyricAlign)?.apply()
        }
    }

    /**
     * The easter egg: the playing song's language by its letters ("" for Latin), and whether the
     * name shows in it. When a song in another language is found, and again on stop, "spektr"
     * comes up in the song's language; a tap on the name
     * (home's big one, or the small one at the top left while capturing) swaps it back and forth.
     */
    var songLanguage by mutableStateOf("")
        private set
    var heroLocal by mutableStateOf(false)
    private var langTick = 0

    /** Called as capture ends: the name speaks the song's language, if it has one. */
    fun heroOnStop() {
        heroLocal = songLanguage.isNotEmpty()
    }

    /** "real": Lyrics and Lyric Line drawn as real text by [LyricStage]; "grid": by the engine. */
    var lyricText by mutableStateOf("real")
        private set

    val LYRIC_TEXTS = listOf("real", "grid")

    /** The hidden "classic lyrics" row: grid-drawn Lyrics and Lyric Line, as on the desktop.
     *  Unlocked by tapping "made by zemo" on the home screen [CLASSIC_TAPS] times. */
    var classicLyrics by mutableStateOf(false)
        private set

    const val CLASSIC_TAPS = 7

    fun unlockClassicLyrics() {
        classicLyrics = true
        prefs?.edit()?.putBoolean(KEY_CLASSIC_LYRICS, true)?.apply()
    }

    /** The modes [LyricStage] can draw (spektr_android.STAGE_MODES). */
    val STAGE_MODES = setOf("Lyrics", "Lyric Line", "TTY")

    fun useLyricText(name: String) {
        val e = engine ?: return
        if (name !in LYRIC_TEXTS) return
        scope.launch {
            lyricText = e.setLyricText(name)
            if (lyricText != "real") publishStage(null)
            prefs?.edit()?.putString(KEY_LYRIC_TEXT, lyricText)?.apply()
        }
    }

    val LYRIC_SCRIPTS = listOf("original", "native")
    const val LYRIC_DELAY_STEP_MS = 50

    /** "off" or "convert": romanised words in their own script (native script only). */
    var nativeLetters by mutableStateOf("off")
        private set

    /** The old name, kept working for callers that still use it. */
    var hindiLetters: String
        get() = nativeLetters
        set(value) {
            nativeLetters = value
        }

    val NATIVE_LETTERS = listOf("off", "convert")
    val HINDI_LETTERS = listOf("off", "convert")

    fun useNativeLetters(name: String) {
        val e = engine ?: return
        if (name !in NATIVE_LETTERS) return
        scope.launch {
            nativeLetters = e.setNativeLetters(name)
            prefs?.edit()?.putString(KEY_NATIVE_LETTERS, nativeLetters)?.apply()
        }
    }

    fun useHindiLetters(name: String) = useNativeLetters(name)

    fun useLyricScript(name: String) {
        val e = engine ?: return
        if (name !in LYRIC_SCRIPTS) return
        scope.launch {
            lyricScript = e.setLyricScript(name)
            if (lyricScript != "native") publishOverlay(null)
            prefs?.edit()?.putString(KEY_LYRIC_SCRIPT, lyricScript)?.apply()
        }
    }

    fun useLyricDelay(ms: Int) {
        val e = engine ?: return
        scope.launch {
            lyricDelayMs = e.setLyricDelay(ms)
            prefs?.edit()?.putInt(KEY_LYRIC_DELAY, lyricDelayMs)?.apply()
        }
    }

        fun useMotion(name: String) {
        val e = engine ?: return
        if (name !in MOTION_CHOICES) return
        scope.launch {
            motion = e.setMotion(name)
            prefs?.edit()?.putString(KEY_MOTION, motion)?.apply()
        }
    }

    var shuffle by mutableStateOf(false)
        private set
    var shuffleScope by mutableStateOf("modes")
        private set
    var shuffleSeconds by mutableStateOf(15)
        private set
    private var shuffleJob: kotlinx.coroutines.Job? = null
    private var shuffleCount = 0
    private val ui = CoroutineScope(kotlinx.coroutines.Dispatchers.Main + SupervisorJob())

    fun useShuffle(on: Boolean) {
        shuffle = on
        prefs?.edit()?.putBoolean(KEY_SHUFFLE, on)?.apply()
        restartShuffle()
    }

    fun useShuffleScope(value: String) {
        if (value !in SHUFFLE_SCOPES) return
        shuffleScope = value
        prefs?.edit()?.putString(KEY_SHUFFLE_SCOPE, value)?.apply()
        restartShuffle()
    }

    fun useShuffleSeconds(value: Int) {
        if (value !in SHUFFLE_SECONDS) return
        shuffleSeconds = value
        prefs?.edit()?.putInt(KEY_SHUFFLE_SECONDS, value)?.apply()
        restartShuffle()
    }

    /** A picked mode or theme restarts the clock, so shuffle never undoes a choice a second later. */
    private fun restartShuffle() {
        shuffleJob?.cancel()
        shuffleJob = null
        if (!shuffle) return
        shuffleJob = ui.launch {
            while (isActive) {
                delay(shuffleSeconds * 1000L)
                shuffleStep()
            }
        }
    }

    private fun shuffleStep() {
        val e = engine ?: return
        shuffleCount++
        if (shuffleScope != "themes") {
            e.modes.filter { it != mode }.randomOrNull()?.let { switchMode(it, save = false) }
        }
        val themeDue = shuffleScope == "themes" ||
            (shuffleScope == "both" && shuffleCount % SHUFFLE_THEME_EVERY == 0)
        if (themeDue) {
            e.themes.filter { it != theme }.randomOrNull()?.let { switchTheme(it, save = false) }
        }
    }

    /**
     * The rate the loop actually runs: the chosen [fps], or the highest steady step under it that
     * this mode can hold. Every step is a whole number of the 120 Hz panel's refreshes, so a mode
     * that cannot make 60 runs an even 40 rather than lurching between 25 and 60.
     */
    @Volatile var steady = DEFAULT_FPS
        private set

    /** One line of the doctor: what was checked, what it found, and what to do about it. */
    data class DoctorRow(val area: String, val name: String, val value: String, val status: String, val advice: String)

    /** The last doctor run, or null before the first. */
    var doctorRows: List<DoctorRow>? by mutableStateOf(null)
        private set

    var doctorBusy by mutableStateOf(false)
        private set

    /**
     * The desktop's `spektr --doctor`, here: the device's own rows, then the engine's (speed at
     * this grid, analysis cost, the cores, the audio). The engine half runs off the main thread
     * and off the render thread; it times modes, so the picture stutters for about two seconds.
     */
    fun runDoctor(context: Context) {
        val e = engine ?: return
        if (doctorBusy) return
        doctorBusy = true
        val device = deviceRows(context)
        val w = gridW
        val h = gridH
        val m = mode
        val f = fps
        scope.launch(Dispatchers.Default) {
            val rows = try {
                e.doctor(w, h, m, f).map { DoctorRow(it[0], it[1], it[2], it[3], it[4]) }
            } catch (t: Throwable) {
                listOf(DoctorRow("engine", "doctor", "failed: ${t.message}", "bad",
                    "The engine's checks crashed. Fix: copy this report and send it with the bug."))
            }
            withContext(Dispatchers.Main) {
                // One heading each: the device's audio rows and the engine's sit together.
                val all = device + rows
                val order = all.map { it.area }.distinct()
                doctorRows = all.sortedBy { order.indexOf(it.area) }
                doctorBusy = false
            }
        }
    }

    private fun deviceRows(context: Context): List<DoctorRow> {
        val out = mutableListOf<DoctorRow>()
        val soc = if (Build.VERSION.SDK_INT >= 31) " (${Build.SOC_MANUFACTURER} ${Build.SOC_MODEL})" else ""
        out += DoctorRow("device", "device", "${Build.MANUFACTURER} ${Build.MODEL}$soc", "info", "")
        out += DoctorRow("device", "android", "Android ${Build.VERSION.RELEASE}, API ${Build.VERSION.SDK_INT}", "info", "")
        val display = if (Build.VERSION.SDK_INT >= 30) context.display else null
        if (display != null) {
            val now = display.refreshRate
            val top = display.supportedModes.maxOfOrNull { it.refreshRate } ?: now
            val slow = fps > now + 1f
            out += DoctorRow("device", "display", "%.0f Hz now, up to %.0f Hz".format(now, top),
                if (slow) "info" else "ok",
                if (slow) "The panel shows %.0f frames a second right now, fewer than the %d asked for. ".format(now, fps) +
                    "Android picks the panel rate; battery saver often holds it at 60." else "")
        }
        out += DoctorRow("device", "graphics", GridRenderer.glInfo.ifEmpty { "not started yet" }, "info", "")
        val now = steady
        val holds = heldRate(mode) ?: now
        val behind = holds < fps * 3 / 4
        val note = if (now != holds) " (right now $now: opening settings slows it for a moment)" else ""
        out += DoctorRow("picture", "frame rate", "held $holds of $fps a second in $mode, over the last minute$note",
            if (behind) "warn" else "ok",
            if (behind) "$mode is too heavy for $fps here, so spektr runs an even $holds instead of a " +
                "ragged $fps. Fix: pick 60 in settings, or a lighter mode." else "")
        out += DoctorRow("picture", "glow", glow, "info", "")
        out += DoctorRow("picture", "clock hint", if (hint != null) "on" else "not offered by this device", "info", "")
        val capturing = CaptureController.state == CaptureController.State.Capturing
        out += DoctorRow("audio", "capture", if (capturing) "on" else "off", if (capturing) "ok" else "info",
            if (capturing) "" else "Start capture to check the sound too.")
        out += DoctorRow("audio", "notification access", if (NowPlaying.granted) "allowed" else "not allowed",
            if (NowPlaying.granted) "ok" else "info",
            if (NowPlaying.granted) "" else "Song titles and the lyric modes need it. Settings, song titles, allow.")
        return out
    }

    /** The rate held, once a second, for the last minute: (mode, steady). */
    private val held = ArrayDeque<Pair<String, Int>>()

    private fun noteHeld(m: String, rate: Int) {
        synchronized(held) {
            held.addLast(m to rate)
            while (held.size > 60) held.removeFirst()
        }
    }

    /**
     * What [m] held over the last minute: the median of the once-a-second readings, or null with
     * fewer than five. The doctor used to read the rate at the moment it was asked, and asking
     * means opening settings and scrolling, which slows frames for a few seconds: a mode that had
     * held 60 all along came out as "40 of 60".
     */
    private fun heldRate(m: String): Int? = synchronized(held) {
        val mine = held.filter { it.first == m }.map { it.second }.sorted()
        if (mine.size < 5) null else mine[mine.size / 2]
    }

    /** The report as plain text, for the clipboard. */
    fun doctorText(): String {
        val rows = doctorRows ?: return ""
        val mark = mapOf("ok" to "[ok]", "warn" to "[!!]", "bad" to "[xx]", "info" to "[--]")
        val nl = '\n'
        val sb = StringBuilder("spektr doctor (Android)").append(nl)
        var area = ""
        for (r in rows) {
            if (r.area != area) {
                sb.append(nl).append(r.area).append(nl)
                area = r.area
            }
            sb.append("  ").append(mark[r.status] ?: "[--]").append(" ").append(r.name.padEnd(20))
                .append(" ").append(r.value).append(nl)
            if (r.advice.isNotEmpty()) sb.append("       ").append(r.advice).append(nl)
        }
        return sb.toString()
    }

    /** Android's performance hint session for the render and analyser threads (API 31+). */
    private var hint: Any? = null
    private var hintTarget = 0

    /** Half the frame: the render has to leave the analyser room on the same Python, under one lock. */
    private fun hintBudget(fps: Int): Long = 500_000_000L / fps

    private fun reportWork(ns: Long) {
        if (Build.VERSION.SDK_INT < 31) return
        val h = hint as? PerformanceHintManager.Session ?: return
        runCatching {
            if (hintTarget != steady) {
                hintTarget = steady
                h.updateTargetWorkDuration(hintBudget(steady))
            }
            if (ns > 0) h.reportActualWorkDuration(ns)
        }
    }

    private val STEADY_STEPS = intArrayOf(120, 90, 60, 40, 30, 24, 20)
    private var paceEma = 0.0
    private var paceSince = 0L
    private var paceWarm = -90   // a cold start: 30 frames plus a second and a half

    /** Frames a new mode gets before pacing listens: its first renders build caches and fonts. */
    private val PACE_WARMUP = 30

    /** How long a stepped-down rate holds before it tries the next step up again. */
    private val PACE_PROBE_NS = 5_000_000_000L

    private fun pace(renderMs: Double) {
        if (paceWarm < PACE_WARMUP) {
            paceWarm++
            return
        }
        // A slow frame counts as one full slot, no more. Only a run of them can step the rate down:
        // a stray 27 ms frame (a collection, the analyser holding the lock) costs one frame at 60,
        // but counted at its size a few of them held a 10 ms mode at an even 40.
        val sample = min(renderMs, 1000.0 / steady)
        paceEma = if (paceEma <= 0.0) sample else paceEma * 0.92 + sample * 0.08
        val now = System.nanoTime()
        val allowed = STEADY_STEPS.filter { it <= fps }
        if (steady > fps || steady !in allowed) {
            steady = allowed.firstOrNull() ?: fps
            paceSince = now
            return
        }
        val i = allowed.indexOf(steady)
        // Down at once when frames take most of their slot; up only after two calm seconds.
        if (paceEma > 0.8 * 1000.0 / steady && i < allowed.size - 1) {
            steady = allowed[i + 1]
            paceSince = now
        } else if (i > 0 && paceEma < 0.55 * 1000.0 / allowed[i - 1] && now - paceSince > 2_000_000_000L) {
            steady = allowed[i - 1]
            paceSince = now
        } else if (i > 0 && now - paceSince > PACE_PROBE_NS) {
            // Try the next step up anyway. The governor clocks for the rate it sees, so at 40 the
            // cores slow to fit 40 and the frames never look fast enough for 60. Asked for 60, they
            // speed up; if that is still not enough, the rule above steps back down at once.
            steady = allowed[i - 1]
            paceSince = now
            paceEma = 0.0
            paceWarm = PACE_WARMUP - steady   // a second for the governor to raise the clock
        }
    }

    /** Debug builds: feed a wav file into the engine instead of capture, for measuring. */
    fun replay(path: String) {
        val e = engine ?: return
        scope.launch { Log.i("spektr", "replay $path: " + runCatching { e.replay(path) }.getOrDefault(false)) }
    }

    /** Debug builds: profile the analyser for [hops] steps; the table lands in logcat. */
    fun profile(hops: Int) {
        val e = engine ?: return
        scope.launch {
            // Let the replay settle into the music first.
            delay(4000)
            runCatching { e.profile(hops) }
        }
    }

    /** The lyric modes whose words can be drawn in a font the user picks. */
    val FONT_MODES = setOf("Lyric Line", "Bootleg", "TTY")
    private const val KEY_FONT_PREFIX = "font:"

    /** Fonts the engine offers for them; empty until the engine is up. */
    var lyricFonts: List<String> by mutableStateOf(emptyList())
        private set

    /** Per mode: the font picked, or absent for the mode's own. */
    var modeFonts: Map<String, String> by mutableStateOf(emptyMap())
        private set

    /** Font tile previews, by font key: the font's rows of characters, "" when it cannot draw. */
    var fontPreviews: Map<String, String> by mutableStateOf(emptyMap())
        private set

    /** Renders the previews still missing for [keys], off the main thread, a batch at a time. */
    fun loadFontPreviews(keys: List<String>) {
        val e = engine ?: return
        val want = keys.filter { it.isNotEmpty() && it !in fontPreviews }
        if (want.isEmpty()) return
        scope.launch {
            val got = want.associateWith { runCatching { e.fontPreview(it, "words") }.getOrDefault("") }
            fontPreviews = fontPreviews + got
        }
    }

    /** Asks which fonts fit the mode on screen at this grid; the picker shows only those. */
    fun loadFontsFor() {
        val e = engine ?: return
        val m = mode
        val w = gridW
        val h = gridH
        scope.launch {
            runCatching { e.lyricFonts(m, w, h) }.onSuccess { lyricFonts = it }
        }
    }

    /**
     * Real-text fonts for Lyrics and Lyric Line ([LyricStage]): the system's own families, which
     * carry Noto fallbacks for every script. "" is the stage's default (sans, medium for the list,
     * black for the big line). Per mode, remembered.
     */
    val STAGE_FONT_CHOICES = listOf(
        "sans-serif", "sans-serif-light", "sans-serif-medium", "sans-serif-black",
        "sans-serif-condensed", "sans-serif-smallcaps", "serif", "monospace", "serif-monospace",
        "casual", "cursive",
    )
    /**
     * Fonts for the songs' own scripts, shipped in assets/fonts/script (SIL Open Font License,
     * LICENSES-OFL.txt beside them), offered for the real-text lyrics next to the system's faces.
     * Keyed "asset:<file>". Each has a sample word in its script for the picker.
     */
    class ScriptFont(val file: String, val name: String, val script: String, val sample: String) {
        val key: String get() = "asset:$file"
    }

    val SCRIPT_FONTS = listOf(
        ScriptFont("ZenMaruGothic-Bold.ttf", "Zen Maru Gothic", "Japanese", "歌のことば"),
        ScriptFont("DelaGothicOne-Regular.ttf", "Dela Gothic One", "Japanese", "歌のことば"),
        ScriptFont("KaiseiDecol-Regular.ttf", "Kaisei Decol", "Japanese", "歌のことば"),
        ScriptFont("YuseiMagic-Regular.ttf", "Yusei Magic", "Japanese", "歌のことば"),
        ScriptFont("BlackHanSans-Regular.ttf", "Black Han Sans", "Korean", "노랫말"),
        ScriptFont("Jua-Regular.ttf", "Jua", "Korean", "노랫말"),
        ScriptFont("MaShanZheng-Regular.ttf", "Ma Shan Zheng", "Chinese", "歌声与光"),
        ScriptFont("ZCOOLKuaiLe-Regular.ttf", "ZCOOL KuaiLe", "Chinese", "歌声与光"),
        ScriptFont("Mukta-Bold.ttf", "Mukta", "Hindi", "गीत के बोल"),
        ScriptFont("Kalam-Bold.ttf", "Kalam", "Hindi", "गीत के बोल"),
        ScriptFont("RozhaOne-Regular.ttf", "Rozha One", "Hindi", "गीत के बोल"),
        ScriptFont("YatraOne-Regular.ttf", "Yatra One", "Hindi", "गीत के बोल"),
        ScriptFont("TiroDevanagariHindi-Regular.ttf", "Tiro Devanagari Hindi", "Hindi", "गीत के बोल"),
        ScriptFont("HindSiliguri-Bold.ttf", "Hind Siliguri", "Bengali", "গানের কথা"),
        ScriptFont("BalooDa2-Regular.ttf", "Baloo Da 2", "Bengali", "গানের কথা"),
        ScriptFont("MuktaMahee-Bold.ttf", "Mukta Mahee", "Punjabi", "ਗੀਤ ਦੇ ਬੋਲ"),
        ScriptFont("BalooPaaji2-Regular.ttf", "Baloo Paaji 2", "Punjabi", "ਗੀਤ ਦੇ ਬੋਲ"),
        ScriptFont("HindVadodara-Bold.ttf", "Hind Vadodara", "Gujarati", "ગીતના શબ્દો"),
        ScriptFont("BalooBhai2-Regular.ttf", "Baloo Bhai 2", "Gujarati", "ગીતના શબ્દો"),
        ScriptFont("BalooTamma2-Regular.ttf", "Baloo Tamma 2", "Kannada", "ಹಾಡಿನ ಮಾತುಗಳು"),
        ScriptFont("NotoSerifKannada-Regular.ttf", "Noto Serif Kannada", "Kannada", "ಹಾಡಿನ ಮಾತುಗಳು"),
        ScriptFont("BalooBhaina2-Regular.ttf", "Baloo Bhaina 2", "Odia", "ଗୀତର କଥା"),
        ScriptFont("NotoSerifOriya-Regular.ttf", "Noto Serif Oriya", "Odia", "ଗୀତର କଥା"),
        ScriptFont("AbhayaLibre-ExtraBold.ttf", "Abhaya Libre", "Sinhala", "ගීතයේ වචන"),
        ScriptFont("NotoSansSinhala-Regular.ttf", "Noto Sans Sinhala", "Sinhala", "ගීතයේ වචන"),
        ScriptFont("MuktaMalar-Bold.ttf", "Mukta Malar", "Tamil", "பாடல் வரிகள்"),
        ScriptFont("Pavanam-Regular.ttf", "Pavanam", "Tamil", "பாடல் வரிகள்"),
        ScriptFont("NotoSerifTamil-Regular.ttf", "Noto Serif Tamil", "Tamil", "பாடல் வரிகள்"),
        ScriptFont("Ramabhadra-Regular.ttf", "Ramabhadra", "Telugu", "పాట మాటలు"),
        ScriptFont("Mallanna-Regular.ttf", "Mallanna", "Telugu", "పాట మాటలు"),
        ScriptFont("BalooTammudu2-Regular.ttf", "Baloo Tammudu 2", "Telugu", "పాట మాటలు"),
        ScriptFont("Manjari-Bold.ttf", "Manjari", "Malayalam", "പാട്ടിന്റെ വരികൾ"),
        ScriptFont("Gayathri-Bold.ttf", "Gayathri", "Malayalam", "പാട്ടിന്റെ വരികൾ"),
        ScriptFont("NotoSerifMalayalam-Regular.ttf", "Noto Serif Malayalam", "Malayalam", "പാട്ടിന്റെ വരികൾ"),
        ScriptFont("Cairo-Regular.ttf", "Cairo", "Arabic", "كلمات الأغنية"),
        ScriptFont("NotoNastaliqUrdu-Regular.ttf", "Noto Nastaliq Urdu", "Arabic", "كلمات الأغنية"),
        ScriptFont("Prompt-Bold.ttf", "Prompt", "Thai", "เนื้อเพลง"),
        ScriptFont("Sriracha-Regular.ttf", "Sriracha", "Thai", "เนื้อเพลง"),
        ScriptFont("RussoOne-Regular.ttf", "Russo One", "Cyrillic", "слова песни"),
        ScriptFont("Caveat-Regular.ttf", "Caveat", "Cyrillic", "слова песни"),
        ScriptFont("Comfortaa-Regular.ttf", "Comfortaa", "Greek", "λόγια τραγουδιού"),
        ScriptFont("DidactGothic-Regular.ttf", "Didact Gothic", "Greek", "λόγια τραγουδιού"),
        ScriptFont("BebasNeue-Regular.ttf", "Bebas Neue", "Latin", "Sing it loud"),
        ScriptFont("Anton-Regular.ttf", "Anton", "Latin", "Sing it loud"),
        ScriptFont("Righteous-Regular.ttf", "Righteous", "Latin", "Sing it loud"),
        ScriptFont("Monoton-Regular.ttf", "Monoton", "Latin", "Sing it loud"),
        ScriptFont("PressStart2P-Regular.ttf", "Press Start 2P", "Latin", "Sing it loud"),
        ScriptFont("Pacifico-Regular.ttf", "Pacifico", "Latin", "Sing it loud"),
        ScriptFont("AbrilFatface-Regular.ttf", "Abril Fatface", "Latin", "Sing it loud"),
        ScriptFont("Bungee-Regular.ttf", "Bungee", "Latin", "Sing it loud"),
        ScriptFont("Orbitron-Regular.ttf", "Orbitron", "Latin", "Sing it loud"),
        ScriptFont("PatrickHand-Regular.ttf", "Patrick Hand", "Latin", "Sing it loud"),
    )

    private val faces = HashMap<String, android.graphics.Typeface>()

    /** The typeface for a stage font key: a system family, or a script font from the assets. */
    fun typefaceFor(context: android.content.Context, key: String, style: Int): android.graphics.Typeface =
        if (key.startsWith("asset:")) {
            synchronized(faces) {
                faces.getOrPut(key) {
                    runCatching {
                        android.graphics.Typeface.createFromAsset(context.assets, "fonts/script/" + key.removePrefix("asset:"))
                    }.getOrDefault(android.graphics.Typeface.DEFAULT)
                }
            }
        } else {
            android.graphics.Typeface.create(key, style)
        }

    /**
     * Drop every loaded script typeface except the chosen ones. Opening the font panel loads
     * dozens of faces to show the tiles in their own type (one per slot held in [faces]),
     * and they stay for the session; closing the panel ([SpektrScreen] calls this) lets them
     * go. A face the stage is drawing with is in [stageFonts] and is kept; the home
     * wordmark's face is held by its own FontFamily until the song changes, so it is kept
     * there too and simply re-read if asked for again.
     */
    fun pruneFaces() {
        val keep = stageFonts.values.filter { it.isNotEmpty() }.toSet()
        synchronized(faces) { faces.keys.retainAll(keep) }
    }

    private const val KEY_STAGE_FONT_PREFIX = "stage_font:"
    private const val KEY_STOP_STYLE = "stop_style"
    private const val KEY_SECOND_LINE = "second_line"
    private const val KEY_WORD_POP = "word_pop"
    private const val KEY_DECK = "deck"
    private const val KEY_SWEEP = "lyric_sweep"
    private const val KEY_LYRIC_SIZE = "lyric_size"

    /** How big the Lyrics mode's words are, against the grid's cell: name to scale. */
    val LYRIC_SIZES = linkedMapOf("normal" to 1f, "large" to 1.3f, "larger" to 1.6f, "huge" to 2f)

    var lyricSize by mutableStateOf("normal")
        private set

    /** Read by LyricStage at every draw. */
    val lyricScale: Float get() = LYRIC_SIZES[lyricSize] ?: 1f

    fun useLyricSize(name: String) {
        if (name !in LYRIC_SIZES) return
        lyricSize = name
        prefs?.edit()?.putString(KEY_LYRIC_SIZE, name)?.apply()
        stageInvalidate?.invoke()
    }

    /** How the lyrics light as they are sung: letter by letter, a word at a time, a line at once. */
    val SWEEPS = listOf("smooth", "word", "line")

    /**
     * Read by LyricStage and LyricOverlay at every draw. Compose state, so the settings chip lit
     * follows a tap (a plain var left the old chip lit: "can't switch", 2026-11-08).
     */
    var lyricSweep by mutableStateOf("smooth")
        private set

    fun useLyricSweep(name: String) {
        if (name !in SWEEPS) return
        lyricSweep = name
        prefs?.edit()?.putString(KEY_SWEEP, name)?.apply()
        val e = engine ?: return
        scope.launch { runCatching { e.setLyricSweep(name) } }
        stageInvalidate?.invoke()
    }

    /** How the controls at the bottom (the deck) look: "flat", one surface, or "boxed", each
     *  control in its own box (the look before 2026-11-08). */
    val DECKS = listOf("flat", "boxed")

    var deck by mutableStateOf("flat")
        private set

    fun useDeck(name: String) {
        if (name !in DECKS) return
        deck = name
        prefs?.edit()?.putString(KEY_DECK, name)?.apply()
    }

    /** The word the sweep reaches: "jump" (hops up and glows), "glow" (glows in place), "off". */
    val WORD_POPS = listOf("jump", "glow", "off")

    /** Read by LyricStage at every draw; a plain field, no recomposition needed. */
    @Volatile var wordPop = "jump"
        private set

    fun useWordPop(name: String) {
        if (name !in WORD_POPS) return
        wordPop = name
        prefs?.edit()?.putString(KEY_WORD_POP, name)?.apply()
        stageInvalidate?.invoke()
    }

    /** Under each line in another script, its reading in Latin letters (romaji, Latin Hindi...): an
     *  experiment, off by default. */
    var secondLine by mutableStateOf(false)
        private set

    fun useSecondLine(on: Boolean) {
        val e = engine ?: return
        scope.launch {
            secondLine = runCatching { e.setSecondLine(on) }.getOrDefault(false)
            prefs?.edit()?.putBoolean(KEY_SECOND_LINE, secondLine)?.apply()
        }
    }

    /** How stop leaves: "glide" (the music fades out and the picture settles into the home screen,
     *  one motion), "morph" (the picture dissolves out, then morphs back in at home) or "fade" (a
     *  slow cinematic fade to black, the mode playing on). */
    var stopStyle by mutableStateOf("glide")
        private set

    val STOP_STYLES = listOf("glide", "morph", "fade")

    fun useStopStyle(name: String) {
        if (name !in STOP_STYLES) return
        stopStyle = name
        prefs?.edit()?.putString(KEY_STOP_STYLE, name)?.apply()
    }

    /** Whether the engine can morph the mode on screen out: grid modes only. A GPU scene, the GPU
     *  dots and the real-text lyrics are not grid frames, so they fade instead. */
    val canMorphOut: Boolean
        get() = mode !in scenes && !(gpuDotsOn && mode in GPU_DOT_MODES) && !onStage

    fun windDown(ms: Long) {
        val e = engine ?: return
        scope.launch { runCatching { e.windDown(ms / 1000.0) } }
    }

    fun windClear() {
        val e = engine ?: return
        scope.launch { runCatching { e.windClear() } }
    }

    fun stopMorph(ms: Long) {
        val e = engine ?: return
        scope.launch { runCatching { e.stopMorph(ms / 1000.0) } }
    }

    fun homeEntrance() {
        val e = engine ?: return
        scope.launch { runCatching { e.homeEntrance() } }
    }

    var stageFonts: Map<String, String> by mutableStateOf(emptyMap())
        private set

    /** The real-text font for the mode on screen; "" is the stage's default. */
    fun useStageFont(key: String) {
        val m = mode
        if ((m !in STAGE_MODES && m != "Bootleg") || (key.isNotEmpty() && key !in STAGE_FONT_CHOICES &&
                SCRIPT_FONTS.none { it.key == key })) return
        stageFonts = if (key.isEmpty()) stageFonts - m else stageFonts + (m to key)
        prefs?.edit()?.putString(KEY_STAGE_FONT_PREFIX + m, key)?.apply()
        stageInvalidate?.invoke()
    }

    /** Whether the mode on screen draws in real text right now ([LyricStage]). */
    val onStage: Boolean get() = lyricText == "real" && mode in STAGE_MODES

    /** Whether the font chip shows: a lyric mode with fonts to pick, real-text or grid. */
    val hasFontChoice: Boolean get() = onStage || mode in FONT_MODES

    /** The font for the mode on screen; "" is the mode's own. */
    fun useFont(key: String) {
        val e = engine ?: return
        val m = mode
        if (m !in FONT_MODES) return
        scope.launch {
            val took = runCatching { e.setModeFont(m, key) }.getOrDefault("")
            modeFonts = if (took.isEmpty()) modeFonts - m else modeFonts + (m to took)
            prefs?.edit()?.putString(KEY_FONT_PREFIX + m, took)?.apply()
        }
    }

    /** The modes that draw the song's words, and so need [NowPlaying]. */
    val LYRIC_MODES = setOf("Lyrics", "Lyric Line", "Bootleg", "TTY", "Lyric Gonio", "Lyric Gonio Hollow", "Lyric Rain")

    /** What the lyric lookup is doing, polled while a lyric mode is on screen. */
    var lyricsState by mutableStateOf("waiting")
        private set

    fun setTrack(title: String, artist: String, duration: Double, position: Double, playing: Boolean, age: Double) {
        val e = engine ?: return
        scope.launch {
            runCatching { e.setTrack(title, artist, duration, position, playing, age) }
                .onFailure { Log.w("spektr", "set_track failed", it) }
        }
    }

    /** Step to the next or previous mode in the offered list, wrapping. */
    fun cycleMode(step: Int) {
        val e = engine ?: return
        val at = e.modes.indexOf(mode)
        if (at < 0) return
        selectMode(e.modes[((at + step) % e.modes.size + e.modes.size) % e.modes.size])
    }

    /**
     * Called from the capture thread, and pushed right there: the ring has its own lock.
     *
     * It used to hop onto the render thread. The frame loop spins out the last of each wait without
     * suspending, so at a tight rate the hops queued for whole seconds; the engine took the quiet
     * for silence and wrote 50 ms of zeros a frame. Live, the analyser ran 150 to 370 hops a second
     * (94 is real time), 60% of a core, half of it on made-up silence with holes in the music.
     */
    fun push(pcm: ByteArray) {
        // The grace stop keeps the sound flowing: the mode goes on playing while it leaves.
        val e = engine ?: return
        runCatching { e.push(pcm) }.onFailure { Log.w("spektr", "push failed", it) }
    }

    /**
     * Whether the app's own window is on screen.
     *
     * The home screen previews the selected mode, so frames are wanted while
     * the UI is up and not only while capturing — but a loop that ran on
     * whichever of those started first would also keep running after both had
     * finished, burning a core in the background for a picture nobody can
     * see. Both conditions are held here and the loop follows their union.
     */
    fun setUiVisible(visible: Boolean) {
        uiVisible = visible
        syncRendering()
    }

    private var uiVisible = false

    fun syncRendering() {
        if (uiVisible || CaptureController.live) {
            startRendering()
        } else {
            stopRendering()
        }
    }

    fun startRendering() {
        if (renderJob?.isActive == true) return
        renderJob = scope.launch {
            var tick = 0
            var lyricTick = 0
            var heldTick = 0
            // A timetable, not "sleep what is left": frame k is due at start + k periods. Sleeping
            // the remainder in whole milliseconds rounded 16.67 down to 16 and lost the rest to
            // wake-up lag, so a 3 ms mode ran at 58. A late frame does not drag the rest with it.
            var due = System.nanoTime()
            while (isActive) {
                val began = System.nanoTime()
                val e = engine
                if (e != null && gridW > 0 && gridH > 0) {
                    try {
                        // A scene ignores the grid entirely, so it must not
                        // feed the field-scale control loop either: its render
                        // is a fraction of a millisecond, which would ratchet
                        // the multiplier to its ceiling and leave it there for
                        // whatever mode is picked next.
                        val isScene = mode in scenes
                        val want = smooth
                        if (want != fieldOn) {
                            e.setFieldMode(want)
                            fieldOn = want
                            fieldScale = 2
                            renderEma = 0.0
                        }
                        // A GPU dot mode draws from numbers, at the grid's own size: smooth's finer
                        // grid would only cost Python time for dots the GPU already finds itself.
                        val listening = CaptureController.live
                        if (listening != listeningOn) {
                            listeningOn = listening
                            runCatching { e.setListening(listening) }
                        }
                        val runner = if (isScene) null else glRunner
                        if ((runner != null) != gpuDotsOn) {
                            gpuDotsOn = runner != null
                            runCatching { e.setGpuDots(gpuDotsOn) }
                        }
                        val gpuDots = gpuDotsOn && mode in GPU_DOT_MODES
                        val s = if (smooth && !isScene && !gpuDots) capScale(fieldScale, gridW, gridH) else 1
                        val gw = gridW * s
                        val gh = gridH * s
                        val m = mode
                        // Render and hand over inside one job: on the GL thread the draw follows in
                        // the same pass, and only the Python time counts, not a wait behind a swap.
                        var tookNs = 0L
                        renderOn(runner) {
                            val t0 = System.nanoTime()
                            val f = e.render(m, gw, gh)
                            if (f != null) {
                                f.overlay = if (lyricScript == "native" && m in LYRIC_MODES) e.overlay() else null
                                publishOverlay(f.overlay)
                                publishStage(if (lyricText == "real" && m in STAGE_MODES) e.lyricStage(stage?.id ?: "") else null)
                                deliver(f)
                            }
                            tookNs = System.nanoTime() - t0
                            f
                        }
                        val took = tookNs / 1e6
                        reportWork(tookNs)
                        if (smooth && !isScene && !gpuDots) adaptScale(took, gridW, gridH)
                        pace(took)
                    } catch (t: Throwable) {
                        Log.w("spektr", "render failed", t)
                    }
                    // How the picture is behaving is decided by numbers that
                    // never leave the Python side, and on a tablet logcat is
                    // the only way to read them. Once a second, debug builds
                    // only — a release build should not narrate itself.
                    // The song's language, for the home screen's name (HeroWordmark): any mode.
                    if (++langTick % 20 == 0) {
                        runCatching { e.songLanguage() }.onSuccess {
                            // A song in another language: the name speaks it at once, home or
                            // capturing (until 2026-11-09 only on stop, so a song started from
                            // home never changed it). A tap still swaps it back.
                            if (it != songLanguage) {
                                songLanguage = it
                                heroLocal = it.isNotEmpty()
                            }
                        }
                    }
                    if (mode in LYRIC_MODES && ++lyricTick % 30 == 0) {
                        runCatching { e.lyricsState() }.onSuccess {
                            if (debuggable && it != lyricsState) Log.i("spektr", "lyrics: $it")
                            lyricsState = it
                        }
                    }
                    if (++heldTick >= fps) {
                        heldTick = 0
                        noteHeld(mode, steady)
                    }
                    if (debuggable && ++tick >= fps) {
                        tick = 0
                        runCatching {
                            val s = e.stats()
                            if (s.size >= 8) Log.i(
                                "spektr",
                                ("%s%s @%d: %.1f fps  dt %.1f ms  render %.1f/%.1f ms  mode %.1f ms  " +
                                    "analyser %.0f ms/s (%.0f hops/s)  energy %.3f  onsets %.1f/s")
                                    .format(
                                        mode,
                                        if (smooth) " [smooth x$fieldScale]" else "",
                                        steady,
                                        s[0], s[1], s[6], s[7], s.getOrElse(10) { 0.0 },
                                        s.getOrElse(8) { 0.0 }, s.getOrElse(9) { 0.0 }, s[2], s[3],
                                    )
                            )
                        }
                    }
                }
                val period = 1_000_000_000L / steady
                due += period
                val now = System.nanoTime()
                if (now - due > period) due = now   // more than a frame behind: start the timetable again
                val wait = due - now
                if (wait > 0) {
                    // delay() sleeps whole milliseconds; sleep most of it, then spin the last bit.
                    val ms = (wait - 1_500_000L) / 1_000_000L
                    if (ms > 0) delay(ms)
                    while (System.nanoTime() < due) Thread.yield()
                } else {
                    kotlinx.coroutines.yield()
                }
            }
        }
    }

    fun stopRendering() {
        renderJob?.cancel()
        renderJob = null
    }
}
