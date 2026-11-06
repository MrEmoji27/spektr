package dev.spektr

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** Who owns the screen: nothing, the capture foreground service, or the service on its way out. */
object CaptureController {
    /**
     * [Stopping] is the grace stop: stop was tapped, the audio is no longer fed to the engine (so
     * every mode falls to rest its own way), the picture dims to the home screen's level over
     * [GRACE_MS], and only then does the service end. Tapping stop again ends it at once.
     */
    enum class State { Idle, Capturing, Stopping }

    private var _state by mutableStateOf(State.Idle)

    /** Setting it also aims the picture's brightness: up on capture, down on stop. */
    var state: State
        get() = _state
        set(v) {
            if (v == _state) return
            _state = v
            when (v) {
                State.Capturing -> fadeTo(1f, RISE_MS)
                State.Stopping -> fadeTo(IDLE_DIM, GRACE_MS)
                // After a grace stop the picture is already there and this moves nothing; after a
                // cut (second tap, the system ending the projection) it settles quickly, no jump.
                State.Idle -> fadeTo(IDLE_DIM, SETTLE_MS)
            }
        }

    /** How long the picture takes to wind down after stop. */
    const val GRACE_MS = 2000L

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
    private class Fade(val from: Float, val to: Float, val startNs: Long, val lenNs: Long)

    // One object swapped whole, so the GL thread never reads half of a new fade.
    @Volatile private var fade = Fade(IDLE_DIM, IDLE_DIM, 0L, 0L)

    private fun fadeTo(target: Float, ms: Long) {
        val now = System.nanoTime()
        fade = Fade(brightness(now), target, now, ms * 1_000_000L)
    }

    /** The picture's brightness now: 1 is full, [IDLE_DIM] is the home screen. Any thread. */
    fun brightness(now: Long = System.nanoTime()): Float {
        val f = fade
        if (f.lenNs <= 0L) return f.to
        val t = ((now - f.startNs).toFloat() / f.lenNs).coerceIn(0f, 1f)
        // Smoothstep: no kink at either end, so the dim neither jolts in nor lands with a bump.
        val e = t * t * (3f - 2f * t)
        return f.from + (f.to - f.from) * e
    }
}
