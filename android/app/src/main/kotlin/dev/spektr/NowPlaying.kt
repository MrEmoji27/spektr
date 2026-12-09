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

/** Android only lets an app read other apps' media sessions if it is a notification listener the user has switched on. */
class MediaAccessService : NotificationListenerService()

/** What the tablet is playing, for the lyric modes: title, artist, length, and where the song is. */
object NowPlaying {
    /** Whether the user has given spektr notification access. Without it there is no song. */
    var granted by mutableStateOf(false)
        private set

    /** "artist — title" for the chrome, or null when nothing is playing. */
    var label: String? by mutableStateOf(null)
        private set

    /** Whether the followed player is playing: the deck's middle button shows pause, else play. */
    var playing by mutableStateOf(false)
        private set

    /** A player is there to drive: the deck shows [MediaStepper]. */
    var canControl by mutableStateOf(false)
        private set

    fun previous() { controller?.transportControls?.skipToPrevious() }
    fun next() { controller?.transportControls?.skipToNext() }
    fun playPause() {
        val t = controller?.transportControls ?: return
        if (playing) t.pause() else t.play()
        playing = !playing          // the player's own state follows in a moment (push)
    }

    /** Access was just allowed and the user has not yet been told what that means: the one-time note (AccessNote) is up. */
    var firstNote by mutableStateOf(false)
        private set

    private const val PREFS = "spektr"
    private const val KEY_NOTE_SEEN = "access_note_seen"

    private var noteChecked = false

    /** The user closed the note. */
    fun noteSeen() {
        firstNote = false
    }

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
        if (granted && !noteChecked) {
            // Marked seen the moment it is shown, not when it is closed: an app killed with the note up must not show it again.
            noteChecked = true
            val store = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            if (!store.getBoolean(KEY_NOTE_SEEN, false)) {
                store.edit().putBoolean(KEY_NOTE_SEEN, true).apply()
                firstNote = true
            }
        }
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
        val age = if (state != null && state.lastPositionUpdateTime > 0) {
            (SystemClock.elapsedRealtime() - state.lastPositionUpdateTime) / 1000.0 * (if (playing) state.playbackSpeed.toDouble() else 0.0)
        } else 0.0
        label = if (title.isBlank()) null else if (artist.isBlank()) title else "$artist — $title"
        this.playing = playing
        canControl = c != null && label != null
        EngineManager.setTrack(title, artist, duration, position, playing, age.coerceAtLeast(0.0))
    }
}
