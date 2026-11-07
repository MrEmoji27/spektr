# `crash.py`: crash reports

See the module docstring for what is hooked. Choices that are not obvious:

- `install()` runs in `cli.main` after the quick flags (help, version, glow, crash-report), before
  anything that can crash. Textual catches exceptions in handlers and exits; `Spektr._handle_exception`
  (ui/app.py) writes the report before Textual's own handling. `cli.main` prints `told()` after
  `app.run()` returns, when the terminal is back to normal.
- Native crashes: `faulthandler` writes every thread's stack to `crashes/native.log`, and the log
  counts only when the `running` mark (removed at a clean exit) is still there at the next start.
  Not on Windows (`_NATIVE_STACKS`, 2026-11-07): there faulthandler fires on every SEH exception,
  handled COM ones included (the audio capture raises RPC_E_WRONG_THREAD), dumps all threads each
  time, and once faulted inside the dump: an access violation that killed spektr six seconds after
  a reboot and left the terminal in mouse mode.
- Names are `spektr-crash-YYYYMMDD-HHMMSS-NN-kind.txt`. `NN` continues from the highest used in
  that second, so names sort in the order written even after culling to `KEEP` (10); restarting at
  01 once made the cull delete the newest.
- `unseen()` marks reports seen with the `seen` file's mtime; the app shows "spektr crashed last
  time" once per new report.
- Quarantined modes (`widget._quarantine_mode`) write a `mode` report: the user sees only a banner.
- `note()` lines (mode switches, audio status) and `scene()` (mode, theme) give the report context.
- Android has its own (`CrashReports.kt`): an uncaught-exception handler before Android's, and the
  engine's start failure; copied from the doctor section.

## Two false reports (2026-11-05)

Two reports in the user's folder came from Claude's own scripts that started the app with a temp
config folder: one passed the folder as a str, one exited while the status banner's 3.5 s timer
was pending. Reports went to the user's folder because `folder()` ignored the app's config dir.
Now `write(..., config_dir=)` follows the app's own folder (`Spektr._handle_exception`,
`widget._quarantine_mode`). And every app timer goes through `Spektr._guard`: a callback that hits
NoMatches with no visualiser mounted (shutdown) returns instead of crashing the app.
