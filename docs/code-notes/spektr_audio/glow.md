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
