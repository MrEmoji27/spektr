package dev.spektr

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.audiofx.Visualizer
import android.util.Log
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.setValue
import kotlin.math.sqrt

/**
 * The music playing, for the home name's glow, while nothing is being captured.
 *
 * Home has no capture running, so this listens to the phone's output mix through Android's
 * Visualizer (audio session 0). It needs the RECORD_AUDIO permission the capture already asks
 * for; without it, or on a phone that refuses session 0, it stays silent and the glow only
 * breathes. Only the loudness is kept: one number and a kick, twenty-odd times a second.
 *
 * It runs only while the home name is on screen and the app is in front ([want] and [resume]);
 * the capture has its own, far better ears.
 */
object HeroPulse {
    /** How loud now, 0 to 1: quick to rise, slow to fall. */
    var level by mutableFloatStateOf(0f)
        private set

    /** A hit: 1 on a sudden rise over the recent average, fading fast. */
    var kick by mutableFloatStateOf(0f)
        private set

    private var viz: Visualizer? = null
    private var wanted = false
    private var front = true
    private var app: Context? = null
    private var avg = 0f

    /** The home name came on screen ([on]) or went. */
    fun want(context: Context, on: Boolean) {
        wanted = on
        app = context.applicationContext
        sync()
    }

    /** The app came to the front or left it (MainActivity's onResume / onPause). */
    fun resume(on: Boolean) {
        front = on
        sync()
    }

    private fun sync() {
        val ctx = app
        if (wanted && front && ctx != null) start(ctx) else stop()
    }

    private fun start(context: Context) {
        if (viz != null) return
        if (context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) return
        runCatching {
            val v = Visualizer(0)
            v.enabled = false
            v.captureSize = Visualizer.getCaptureSizeRange()[0].coerceAtLeast(256)
            v.scalingMode = Visualizer.SCALING_MODE_NORMALIZED
            v.setDataCaptureListener(object : Visualizer.OnDataCaptureListener {
                override fun onWaveFormDataCapture(vz: Visualizer, wave: ByteArray, rate: Int) = feed(wave)
                override fun onFftDataCapture(vz: Visualizer, fft: ByteArray, rate: Int) {}
            }, Visualizer.getMaxCaptureRate().coerceAtMost(30_000), true, false)
            v.enabled = true
            viz = v
        }.onFailure { Log.w("spektr", "hero pulse: no output mix", it) }
    }

    private fun stop() {
        viz?.let { v -> runCatching { v.enabled = false; v.release() } }
        viz = null
        level = 0f
        kick = 0f
        avg = 0f
    }

    private fun feed(wave: ByteArray) {
        var sum = 0.0
        for (b in wave) {
            val s = ((b.toInt() and 0xff) - 128) / 128.0
            sum += s * s
        }
        val x = (sqrt(sum / wave.size.coerceAtLeast(1)).toFloat() * 2.4f).coerceIn(0f, 1f)
        level += (x - level) * (if (x > level) 0.6f else 0.12f)
        avg += (x - avg) * 0.05f
        kick = if (x > avg * 1.35f + 0.06f) 1f else kick * 0.8f
    }
}
