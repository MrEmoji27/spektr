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
