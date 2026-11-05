package dev.spektr

import android.content.Context
import android.os.Build
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Crash reports, as on the desktop (spektr_audio/crash.py): when the app dies, a plain text file
 * that says why, which the doctor section can copy for the user to send.
 *
 * [install] puts a default uncaught-exception handler in front of Android's: it writes the report,
 * then hands the crash on, so the system still shows its dialog and the process still ends. A
 * Python error reaches Kotlin as a PyException whose message carries the Python traceback, so it
 * lands in the same report. An engine that fails to start writes one too ([write]). Reports stay
 * in the app's own files; nothing is sent anywhere. The ten newest are kept.
 */
object CrashReports {
    private const val KEEP = 10
    private const val ISSUES = "https://github.com/MrEmoji27/spektr/issues"
    @Volatile private var dir: File? = null
    @Volatile private var version = ""

    fun install(context: Context) {
        val app = context.applicationContext
        dir = File(app.filesDir, "crashes").apply { mkdirs() }
        version = runCatching {
            app.packageManager.getPackageInfo(app.packageName, 0).versionName ?: ""
        }.getOrDefault("")
        val previous = Thread.getDefaultUncaughtExceptionHandler()
        if (previous is Handler) return
        Thread.setDefaultUncaughtExceptionHandler(Handler(previous))
    }

    private class Handler(val next: Thread.UncaughtExceptionHandler?) : Thread.UncaughtExceptionHandler {
        override fun uncaughtException(t: Thread, e: Throwable) {
            write("crash", "in thread ${t.name}:\n${e.stackTraceToString()}")
            next?.uncaughtException(t, e)
        }
    }

    /** Write a report; never throws, a crash report must not crash. */
    fun write(kind: String, detail: String): File? = try {
        val d = dir ?: return null
        val stamp = SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(Date())
        var n = 1 + (d.listFiles()?.mapNotNull {
            it.name.removePrefix("spektr-crash-$stamp-").takeIf { r -> r != it.name }?.substringBefore("-")?.toIntOrNull()
        }?.maxOrNull() ?: 0)
        val file = File(d, "spektr-crash-$stamp-%02d-$kind.txt".format(n))
        file.writeText(text(kind, detail))
        d.listFiles { f -> f.name.startsWith("spektr-crash-") }?.sortedBy { it.name }?.dropLast(KEEP)?.forEach { it.delete() }
        file
    } catch (t: Throwable) {
        null
    }

    private fun text(kind: String, detail: String): String {
        val now = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(Date())
        val scene = runCatching {
            "mode      ${EngineManager.mode}\nfps       ${EngineManager.fps} (holding ${EngineManager.steady})\n" +
                "glow      ${EngineManager.glow}\ncapture   ${CaptureController.state}"
        }.getOrDefault("")
        val soc = if (Build.VERSION.SDK_INT >= 31) " (${Build.SOC_MANUFACTURER} ${Build.SOC_MODEL})" else ""
        return buildString {
            append("spektr crash report (Android, $kind)\n\n")
            append("when      $now\n")
            append("spektr    $version\n")
            append("device    ${Build.MANUFACTURER} ${Build.MODEL}$soc\n")
            append("android   ${Build.VERSION.RELEASE}, API ${Build.VERSION.SDK_INT}\n")
            append("graphics  ${GridRenderer.glInfo.ifEmpty { "not started" }}\n")
            if (scene.isNotEmpty()) append(scene).append("\n")
            append("\nwhat went wrong\n\n").append(detail.trimEnd()).append("\n\n")
            append("Send this to the developer: $ISSUES\n")
            append("It holds no audio and no notifications.\n")
        }
    }

    /** The newest report's text, or null when there is none. */
    fun latest(): String? = runCatching {
        dir?.listFiles { f -> f.name.startsWith("spektr-crash-") }?.maxByOrNull { it.name }?.readText()
    }.getOrNull()
}
