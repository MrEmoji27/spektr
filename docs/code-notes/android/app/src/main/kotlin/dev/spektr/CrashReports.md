# `android/app/src/main/kotlin/dev/spektr/CrashReports.kt`

## CrashReports

Crash reports, as on the desktop (spektr_audio/crash.py): when the app dies, a plain text file
that says why, which the doctor section can copy for the user to send.

[install] puts a default uncaught-exception handler in front of Android's: it writes the report,
then hands the crash on, so the system still shows its dialog and the process still ends. A
Python error reaches Kotlin as a PyException whose message carries the Python traceback, so it
lands in the same report. An engine that fails to start writes one too ([write]). Reports stay
in the app's own files; nothing is sent anywhere. The ten newest are kept.

