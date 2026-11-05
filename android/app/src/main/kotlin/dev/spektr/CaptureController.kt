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

    var state by mutableStateOf(State.Idle)

    /** How long the picture takes to wind down after stop. */
    const val GRACE_MS = 2000L

    /** The brightness the home screen shows the mode at; the grace stop dims to exactly this. */
    const val IDLE_DIM = 0.35f

    /** The service is running: capturing, or winding down. */
    val live: Boolean get() = state != State.Idle
}
