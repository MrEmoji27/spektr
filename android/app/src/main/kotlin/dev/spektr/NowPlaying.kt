package dev.spektr

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.media.MediaMetadata
import android.media.session.MediaController
import android.media.session.MediaSessionManager
import android.media.session.PlaybackState
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import android.service.notification.NotificationListenerService
import android.util.Log
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/**
 * Android only lets an app read other apps' media sessions if it is a notification listener the
 * user has switched on. This service does nothing else: it exists so [NowPlaying] may ask.
 */
class MediaAccessService : NotificationListenerService()

/**
 * What the tablet is playing, for the lyric modes: title, artist, length, and where the song is.
 *
 * The desktop asks Windows; this asks Android's media sessions. Position comes with the time it was
 * read (`lastPositionUpdateTime`), so the engine places the words by the player's own clock rather
 * than by guessing.
 */
object NowPlaying {
    /** Whether the user has given spektr notification access. Without it there is no song. */
    var granted by mutableStateOf(false)
        private set

    /** "artist — title" for the chrome, or null when nothing is playing. */
    var label: String? by mutableStateOf(null)
        private set

    private var manager: MediaSessionManager? = null
    private var component: ComponentName? = null
    private var controller: MediaController? = null
    private val main = Handler(Looper.getMainLooper())

    private val callback = object : MediaController.Callback() {
        override fun onMetadataChanged(metadata: MediaMetadata?) = push()
        override fun onPlaybackStateChanged(state: PlaybackState?) = push()
        override fun onSessionDestroyed() = pick(manager?.getActiveSessions(component).orEmpty())
    }

    private val sessions = MediaSessionManager.OnActiveSessionsChangedListener { list -> pick(list.orEmpty()) }

    /** Every few seconds the position is sent again, so a long song cannot drift off its words. */
    private val resync = object : Runnable {
        override fun run() {
            push()
            main.postDelayed(this, RESYNC_MS)
        }
    }

    private const val RESYNC_MS = 4000L

    /** Called on start and on every resume: the user may have just switched access on in Settings. */
    fun refresh(context: Context) {
        val app = context.applicationContext
        val name = ComponentName(app, MediaAccessService::class.java)
        component = name
        val enabled = Settings.Secure.getString(app.contentResolver, "enabled_notification_listeners")
        granted = enabled?.split(":")?.any { ComponentName.unflattenFromString(it) == name } == true
        if (!granted || manager != null) return
        try {
            val m = app.getSystemService(MediaSessionManager::class.java) ?: return
            m.addOnActiveSessionsChangedListener(sessions, name, main)
            manager = m
            pick(m.getActiveSessions(name))
            main.post(resync)
        } catch (t: SecurityException) {
            Log.w("spektr", "media sessions refused", t)
            granted = false
        }
    }

    /** The screen in Settings where notification access is switched on. */
    fun openSettings(context: Context) {
        context.startActivity(
            Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        )
    }

    /** The playing session if there is one, else the first. */
    private fun pick(list: List<MediaController>) {
        val best = list.firstOrNull { it.playbackState?.state == PlaybackState.STATE_PLAYING } ?: list.firstOrNull()
        if (best?.sessionToken == controller?.sessionToken) {
            push()
            return
        }
        controller?.unregisterCallback(callback)
        controller = best
        best?.registerCallback(callback, main)
        push()
    }

    private fun push() {
        val c = controller
        val meta = c?.metadata
        val title = meta?.getString(MediaMetadata.METADATA_KEY_TITLE).orEmpty()
        val artist = (meta?.getString(MediaMetadata.METADATA_KEY_ARTIST)
            ?: meta?.getString(MediaMetadata.METADATA_KEY_ALBUM_ARTIST)).orEmpty()
        val duration = (meta?.getLong(MediaMetadata.METADATA_KEY_DURATION) ?: 0L) / 1000.0
        val state = c?.playbackState
        val playing = state?.state == PlaybackState.STATE_PLAYING
        val position = if (state != null && state.position >= 0) state.position / 1000.0 else -1.0
        // How long ago the player read that position, on the same clock it used.
        val age = if (state != null && state.lastPositionUpdateTime > 0) {
            (SystemClock.elapsedRealtime() - state.lastPositionUpdateTime) / 1000.0 * (if (playing) state.playbackSpeed.toDouble() else 0.0)
        } else 0.0
        label = if (title.isBlank()) null else if (artist.isBlank()) title else "$artist — $title"
        EngineManager.setTrack(title, artist, duration, position, playing, age.coerceAtLeast(0.0))
    }
}
