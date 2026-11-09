package dev.spektr

import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.snapshotFlow

/**
 * Consent -> capture -> grid.
 *
 * The activity owns only the permission dance and the projection consent;
 * mode and theme live in [EngineManager] and are picked from the screen, so
 * nothing about a switch comes back through here.
 */
class MainActivity : ComponentActivity() {

    private val consentLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK && result.data != null) {
            startCaptureService(result.resultCode, result.data!!)
        }
    }

    private val notificationPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { _ ->
        // The foreground service runs regardless; the grant only controls
        // whether its notification is visible. Consent opens either way.
        launchConsent()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        CrashReports.install(applicationContext)
        EngineManager.start(applicationContext)
        NowPlaying.refresh(applicationContext)
        // Draw under the status and gesture bars; [applyFullScreen] hides them.
        WindowCompat.setDecorFitsSystemWindows(window, false)
        setContent {
            LaunchedEffect(Unit) {
                snapshotFlow { EngineManager.fullScreen }.collect { applyFullScreen(it) }
            }
            SpektrScreen(
                onStartCapture = ::onStartCaptureClicked,
                onStopCapture = ::stopCapture,
            )
        }
    }

    // The home screen previews the selected mode, so frames are wanted
    // whenever this window is up — and only then, unless capture is running.
    override fun onResume() {
        HeroPulse.resume(true)
        super.onResume()
        NowPlaying.refresh(applicationContext)
        debugPick(intent)
        EngineManager.setUiVisible(true)
    }

    /**
     * Hides the status bar and the gesture bar, or brings them back. Hidden, a swipe from the
     * edge shows them for a moment and they go again on their own.
     */
    private fun applyFullScreen(on: Boolean) {
        val c = WindowCompat.getInsetsController(window, window.decorView)
        if (on) {
            c.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            c.hide(WindowInsetsCompat.Type.systemBars())
        } else {
            c.show(WindowInsetsCompat.Type.systemBars())
        }
    }

    // Some dialogs (the capture consent) bring the bars back; take them away again after.
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) applyFullScreen(EngineManager.fullScreen)
    }

    override fun onNewIntent(intent: android.content.Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        debugPick(intent)
    }

    /**
     * Debug builds only: `adb shell am start -n dev.spektr.debug/dev.spektr.MainActivity --es mode Chladni
     * --ei fps 120` picks a mode or a rate without touching the screen, so it can be measured from a desk.
     */
    private fun debugPick(intent: android.content.Intent?) {
        val debuggable = (applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0
        if (!debuggable || intent == null) return
        android.util.Log.i("spektr", "debug pick: mode=${intent.getStringExtra("mode")} fps=${intent.getIntExtra("fps", 0)}")
        val mode = intent.getStringExtra("mode")
        val fps = intent.getIntExtra("fps", 0)
        val replay = intent.getStringExtra("replay")
        val profile = intent.getIntExtra("profile", 0)
        val title = intent.getStringExtra("title")
        val artist = intent.getStringExtra("artist").orEmpty()
        // On a cold start the engine is still loading; the pick waits for it.
        lifecycleScope.launch {
            while (EngineManager.engine == null) kotlinx.coroutines.delay(100)
            mode?.let { EngineManager.selectMode(it) }
            if (fps > 0) EngineManager.useFps(fps)
            title?.let { EngineManager.setTrack(it, artist, 200.0, 20.0, true, 0.0) }
            replay?.let { EngineManager.replay(it) }
            if (profile > 0) EngineManager.profile(profile)
        }
        intent.removeExtra("mode")
        intent.removeExtra("fps")
    }

    override fun onPause() {
        HeroPulse.resume(false)
        super.onPause()
        EngineManager.setUiVisible(false)
    }

    private val audioPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        // Not optional, unlike the notification one: denied, AudioRecord
        // cannot be built at all, so opening the consent dialog would ask for
        // a screen we are never going to read.
        if (granted) askNotificationsThenConsent() else EngineManager.reportNoAudioPermission()
    }

    /**
     * RECORD_AUDIO first, then notifications, then the projection consent.
     *
     * The audio permission is easy to leave out — the projection token is what
     * everyone associates with capture, and it genuinely is all you need to
     * capture the *screen*. Audio is different: an AudioRecord built from an
     * AudioPlaybackCaptureConfiguration is still an audio record, and the
     * platform refuses it without RECORD_AUDIO. Leave it out and the app
     * starts, draws, and shows a picture of silence with nothing to say why.
     */
    private fun onStartCaptureClicked() {
        // Start while a stop is still leaving: the service never ended, so call the stop off.
        if (CaptureController.state == CaptureController.State.Stopping) {
            graceHandler.removeCallbacks(finishStopWhole)
            CaptureController.resume()
            return
        }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO)
            != PackageManager.PERMISSION_GRANTED
        ) {
            audioPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
            return
        }
        askNotificationsThenConsent()
    }

    private fun askNotificationsThenConsent() {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        } else {
            launchConsent()
        }
    }

    private fun launchConsent() {
        val mpm = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        consentLauncher.launch(mpm.createScreenCaptureIntent())
    }

    private fun startCaptureService(resultCode: Int, data: Intent) {
        CaptureController.state = CaptureController.State.Capturing
        val intent = Intent(this, CaptureService::class.java)
            .putExtra(CaptureService.EXTRA_RESULT_CODE, resultCode)
            .putExtra(CaptureService.EXTRA_RESULT_DATA, data)
        ContextCompat.startForegroundService(this, intent)
    }

    /**
     * The grace stop: the first tap lets the picture leave the way the "stop" setting says (morph
     * or fade, [CaptureController.beginStop]) before the service ends; a second tap ends it now.
     * A mode the engine cannot morph (a GPU scene, real-text lyrics) fades instead, at the fade's
     * own pace.
     */
    private fun stopCapture() {
        if (CaptureController.state == CaptureController.State.Capturing) {
            val kind = when {
                EngineManager.stopStyle == "glide" -> CaptureController.StopKind.Glide
                EngineManager.stopStyle == "morph" && EngineManager.canMorphOut -> CaptureController.StopKind.Morph
                else -> CaptureController.StopKind.Fade
            }
            if (kind == CaptureController.StopKind.Glide) EngineManager.heroOnStop()
            val ms = CaptureController.beginStop(kind)
            if (kind == CaptureController.StopKind.Morph) EngineManager.stopMorph(ms)
            if (kind == CaptureController.StopKind.Glide) EngineManager.windDown(ms)
            graceHandler.postDelayed(finishStopWhole, ms)
        } else {
            graceHandler.removeCallbacks(finishStopWhole)
            finishStop.run()
        }
    }

    private val finishStopWhole = Runnable {
        CaptureController.stopCompleted()
        finishStop.run()
    }

    private val graceHandler = android.os.Handler(android.os.Looper.getMainLooper())

    // The application context: the wind-down outlives the activity if the user leaves meanwhile.
    private val finishStop = Runnable {
        applicationContext.stopService(Intent(applicationContext, CaptureService::class.java))
    }
}
