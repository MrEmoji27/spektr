# `glow.py`: the settings row that switches the terminal's glow

`state()` and `switch(on)`; the row is `glow` in `ui/app.py` (`_glow_state`, `_step_glow`,
`_glow_note`), read fresh each time settings open.

- Which terminal: `WT_SESSION` is Windows Terminal, `TERM_PROGRAM=ghostty` or
  `GHOSTTY_RESOURCES_DIR` is Ghostty. Anything else says "not this terminal".
- The shader is copied to `<config dir>/shaders/` and the terminal points at the copy. The
  package folder moves on an upgrade and the .exe unpacks to a new temp folder each run.
- Windows Terminal: `experimental.pixelShaderPath` on the profile in `WT_PROFILE_ID`, or on
  `profiles.defaults` if that profile is not in the file. settings.json allows comments and
  trailing commas; `_strip_jsonc` removes them outside strings, and the file is written back as
  plain JSON, so `settings.json.spektr-backup` is made first, once, and the write is atomic.
  Windows Terminal reloads the file by itself.
- Ghostty: a `# spektr glow` line and the `custom-shader` line under it (Ghostty has no inline
  comments). Off takes out exactly those two.
- Never removes or replaces a shader that is not spektr's (`_is_ours`: `glow.hlsl` in a spektr
  folder, or a file headed "spektr glow").

## Only while spektr runs (2026-11-05, same day)

The first version switched the terminal's setting and left it: the user quit spektr and their
whole shell glowed. Now `settings.glow` (spektr's config, default off) says whether it is wanted,
and the terminal only has it while spektr runs:

- start (`_apply_glow_on_start`, after the first refresh): `cleanup()` first, for a leftover from a
  crash, then `session_on()` if wanted.
- `session_on` writes `shaders/glow-on.json`: the environment it switched in (profile id, settings
  folder). `cleanup` switches exactly that off and deletes the marker; no marker, no change, so a
  shader set by hand is never touched.
- cleanup runs on unmount, at exit (atexit), and on Windows when the console window is closed,
  logged off or shut down (`SetConsoleCtrlHandler`; no atexit runs after those).
- `spektr --glow-off` runs cleanup by hand.
- Two spektrs in one profile: the first to quit takes the glow out for both. Rare; accepted.

## The watcher (2026-11-07)

The user: the glow stayed on with spektr not running. Cause: a native crash (the faulthandler one,
crash.md) and spektr being killed run neither atexit nor the console handler, so the shader stayed
until the next start's cleanup. Now `session_on` also starts `_watch_from`: a hidden process,
`spektr --glow-watch PID DIR` (handled first thing in `cli.main`), its own console and process
group (CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP, out of the terminal's job when allowed), that
waits on spektr's process handle (`watch`: OpenProcess SYNCHRONIZE + WaitForSingleObject; on
POSIX `kill(pid, 0)` once a second) and then runs `cleanup(DIR, owner=PID)`. The marker carries
`pid`; `owner` makes the watcher of an old spektr leave alone the glow of a newer one. A normal
quit has already removed the marker: the watcher finds nothing and exits. Tests set
`SPEKTR_NO_GLOW_WATCH` (conftest) so no test leaves a watcher behind.

## The watcher, every run (2026-11-07)

`start_watcher` (cli.py, before the app) starts the same hidden watcher whether the glow is on or
not; `session_on` still calls `_watch_from`, which starts it once per run. `watch` now also calls
`termguard.after` first, to give the terminal back after a hard death (termguard.md).

**FLOOR in the shaders (2026-12-03).** Glow under FLOOR is dropped, the rest stretched back to full,
and STRENGTH went 0.8 to 0.9 to keep the bright halos. Measured on a numpy copy of the shader
(probes pixel_look.py) at 190 x 50: Lanterns' sky fog between dots 5.6 -> ~4 levels of 255;
Scatter's brightest halo 18 -> ~15. Any cut that clears fine-dot fog also trims sparse halos:
the two sit at the same levels, and a smaller radius did not help.

## `tighten`

The lyric modes' tighter glow (user, 2026-12-09: the full 16 px glow ran from the big line into
the lines under it). The installed Windows Terminal shader is rewritten with RADIUS 7 and
STRENGTH 0.7 while a lyric mode is on, and with the full values otherwise; the terminal reloads a
shader whose file changes, so that is the whole switch. Written only when it differs. The app calls
it 0.6 s after a mode settles (`mode_shown`, `_fit_glow`), so running the mode list does not
reload the shader each step, and puts the full one back on quit. Ghostty reads its shader at start
only: it keeps the full glow.
