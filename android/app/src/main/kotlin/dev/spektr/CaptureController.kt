package dev.spektr

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** Who owns the screen: nothing, the capture foreground service, or the service on its way out. */
object CaptureController {
    /**
     * [Stopping] is the grace stop: stop was tapped, the mode keeps running on the music, and the
     * picture leaves the way [stopKind] says, then the service ends. Tapping stop again ends it at
     * once. [StopKind.Morph]: the picture dissolves out like a mode change played backwards, at full
     * light, over [MORPH_STOP_MS]; home then morphs the mode back in at the home screen's level.
     * [StopKind.Fade]: a slow cinematic fade to black over [FADE_STOP_MS]; home then rises in.
     * [StopKind.Glide]: one motion into home over [GLIDE_STOP_MS]: the engine turns the music down
     * to silence (Engine.wind_down) while the light eases to [IDLE_DIM], and the home screen's name
     * and bar come in over it; when the service ends the picture is already home's.
     */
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
                // Morph: full light while the picture dissolves; glide: down to home's level as the
                // music fades; fade: slowly down to black.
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

    /**
     * Back home. After a morph the screen is empty: the light goes straight to the home level and
     * the engine morphs the mode in. After a whole fade the picture is black and rises back. After
     * a cut it settles quickly from wherever it was, no jump.
     */
    private fun home() {
        EngineManager.heroOnStop()
        val wasMorph = stopKind == StopKind.Morph
        when {
            wasMorph -> {
                fadeTo(IDLE_DIM, 0L)
                EngineManager.homeEntrance()
            }
            // A glide ends where home starts: whatever is left of the ease runs on, no jump.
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

    /** The service is running: capturing, or winding down. */
    val live: Boolean get() = state != State.Idle

    // The fade is a pure function of the clock, read by the renderers on the GL thread every frame.
    // The first version animated a Compose float: every step recomposed the capture screen, and each
    // recomposition re-submitted the view's last *kind-change* frame, seconds old, so the dimming
    // picture flickered back to an old frame sixty times a second. Here nothing recomposes.
    private class Fade(val from: Float, val to: Float, val startNs: Long, val lenNs: Long, val slow: Boolean = false)

    // One object swapped whole, so the GL thread never reads half of a new fade.
    @Volatile private var fade = Fade(IDLE_DIM, IDLE_DIM, 0L, 0L)

    private fun fadeTo(target: Float, ms: Long, slow: Boolean = false) {
        val now = System.nanoTime()
        fade = Fade(brightness(now), target, now, ms * 1_000_000L, slow)
    }

    /** The picture's brightness now: 1 is full, [IDLE_DIM] is the home screen. Any thread. */
    fun brightness(now: Long = System.nanoTime()): Float {
        val f = fade
        if (f.lenNs <= 0L) return f.to
        val t = ((now - f.startNs).toFloat() / f.lenNs).coerceIn(0f, 1f)
        // Smoothstep: no kink at either end, so the dim neither jolts in nor lands with a bump.
        // The cinematic fade uses smootherstep, flatter still at both ends: it lingers at full
        // light, then lets go, and settles into black instead of arriving there.
        val e = if (f.slow) t * t * t * (t * (t * 6f - 15f) + 10f) else t * t * (3f - 2f * t)
        return f.from + (f.to - f.from) * e
    }
}
