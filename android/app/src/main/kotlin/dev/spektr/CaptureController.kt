package dev.spektr

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** Who owns the screen: nothing, the capture foreground service, or the service on its way out. */
object CaptureController {
    /** [Stopping] is the grace stop: stop was tapped, the mode keeps running on the music, and the picture leaves the way [stopKind] says, then the service ends. */
    enum class State { Idle, Capturing, Stopping }

    enum class StopKind { Glide, Morph, Fade }

    /** How the stop running now (or the last one) leaves. Set by [beginStop]. */
    @Volatile var stopKind = StopKind.Fade
        private set

    /** Whether the stop ran its whole course (else it was cut: a second tap, the system). */
    @Volatile private var completed = false

    /** Starts a grace stop of [kind]; returns how long it runs, in ms. */
    fun beginStop(kind: StopKind): Long {
        stopKind = kind
        completed = false
        state = State.Stopping
        return when (kind) {
            StopKind.Morph -> MORPH_STOP_MS
            StopKind.Glide -> GLIDE_STOP_MS
            StopKind.Fade -> FADE_STOP_MS
        }
    }

    /** The stop ran its course; the service is about to end. */
    fun stopCompleted() {
        completed = true
    }

    private var _state by mutableStateOf(State.Idle)

    /** Setting it also aims the picture's brightness: up on capture, down on stop. */
    var state: State
        get() = _state
        set(v) {
            if (v == _state) return
            _state = v
            when (v) {
                State.Capturing -> {
                    EngineManager.windClear()
                    fadeTo(1f, RISE_MS)
                }
                State.Stopping -> when (stopKind) {
                    StopKind.Morph -> fadeTo(1f, 0L)
                    StopKind.Glide -> fadeTo(IDLE_DIM, GLIDE_STOP_MS, slow = true)
                    StopKind.Fade -> fadeTo(0f, FADE_STOP_MS, slow = true)
                }
                State.Idle -> home()
            }
        }

    /** The morph stop: as long as the dissolve takes to clear the screen. */
    const val MORPH_STOP_MS = 1200L

    /** The glide: a song's fade-out, quick. */
    const val GLIDE_STOP_MS = 2200L

    /** Whether the stop running now is a glide: the home screen shows during it. */
    val gliding: Boolean get() = state == State.Stopping && stopKind == StopKind.Glide

    /** Called off mid-stop (start tapped while the picture was leaving): back to capturing. */
    fun resume() {
        if (state != State.Stopping) return
        val wasMorph = stopKind == StopKind.Morph
        completed = false
        stopKind = StopKind.Fade
        state = State.Capturing
        if (wasMorph) EngineManager.homeEntrance()
    }

    /** The cinematic fade: long enough to feel like an ending, short enough to wait for. */
    const val FADE_STOP_MS = 4000L

    /** After a fade to black, the home screen's picture rises back in over this. */
    const val HOME_RISE_MS = 900L

    /** Back home. */
    private fun home() {
        EngineManager.heroOnStop()
        val wasMorph = stopKind == StopKind.Morph
        when {
            wasMorph -> {
                fadeTo(IDLE_DIM, 0L)
                EngineManager.homeEntrance()
            }
            stopKind == StopKind.Glide -> fadeTo(IDLE_DIM, if (completed) 0L else SETTLE_MS)
            completed -> fadeTo(IDLE_DIM, HOME_RISE_MS)
            else -> fadeTo(IDLE_DIM, SETTLE_MS)
        }
        completed = false
        stopKind = StopKind.Fade
    }

    /** How long the picture takes to come up to full when capture starts. */
    const val RISE_MS = 450L

    /** How long a cut stop takes to settle at the home screen's level. */
    const val SETTLE_MS = 250L

    /** The brightness the home screen shows the mode at; the grace stop dims to exactly this. */
    const val IDLE_DIM = 0.35f

    /** The home screen resting as a screensaver: the controls gone, the mode this bright. */
    const val REST_LEVEL = 0.7f

    /** How long the picture takes to rise into the rest, and to drop back at a touch. */
    const val REST_RISE_MS = 2500L
    const val REST_WAKE_MS = 350L

    /** The home screen rests (a screensaver) or wakes. Only on the home screen: a capture
     *  starting or stopping sets its own brightness, and this never fights it. */
    fun homeRest(on: Boolean) {
        if (state != State.Idle) return
        val target = if (on) REST_LEVEL else IDLE_DIM
        if (fade.to == target) return
        fadeTo(target, if (on) REST_RISE_MS else REST_WAKE_MS)
    }

    /** The service is running: capturing, or winding down. */
    val live: Boolean get() = state != State.Idle

    // The fade is a pure function of the clock, read by the renderers on the GL thread every frame.
    private class Fade(val from: Float, val to: Float, val startNs: Long, val lenNs: Long, val slow: Boolean = false)

    // One object swapped whole, so the GL thread never reads half of a new fade.
    @Volatile private var fade = Fade(IDLE_DIM, IDLE_DIM, 0L, 0L)

    private fun fadeTo(target: Float, ms: Long, slow: Boolean = false) {
        val now = System.nanoTime()
        fade = Fade(brightness(now), target, now, ms * 1_000_000L, slow)
    }

    /** Debug builds (the `lit` intent extra): the mode at full brightness on the home screen, so
     *  it can be shot from a desk and set beside the terminal's picture without a capture. */
    fun debugLit() {
        fade = Fade(1f, 1f, 0L, 0L)
    }

    /** The same for a message on the stage: full, but as dim as the picture while the home screen rests. */
    fun messageBrightness(now: Long): Float {
        if (state != State.Idle) return 1f
        val rest = ((brightness(now) - IDLE_DIM) / (REST_LEVEL - IDLE_DIM)).coerceIn(0f, 1f)
        return 1f - (1f - REST_LEVEL) * rest
    }

    /** The picture's brightness now: 1 is full, [IDLE_DIM] is the home screen. Any thread. */
    fun brightness(now: Long = System.nanoTime()): Float {
        val f = fade
        if (f.lenNs <= 0L) return f.to
        val t = ((now - f.startNs).toFloat() / f.lenNs).coerceIn(0f, 1f)
        val e = if (f.slow) t * t * t * (t * (t * 6f - 15f) + 10f) else t * t * (3f - 2f * t)
        return f.from + (f.to - f.from) * e
    }
}
