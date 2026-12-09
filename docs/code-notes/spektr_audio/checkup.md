# `checkup.py`: the doctor's measured checks

Platform-neutral rows for the doctor, every one a `doctor.Check`, none of them raising. A check
that cannot run says so as INFO. See `doctor.md`, "Deep checks".

- `mode_ms(name, w, h)`: median build of one frame, after warm-up. Mode build only: the writer and
  the terminal are not in it, so it is the floor of a frame, not all of it.
- `speed(w, h, mode, fps)`: rows for the user's mode first, then `_REFERENCE`. A crash is a BAD row
  with the exception, not a traceback.
- `analyser()`: one second of tone through `Analyser._analyse_hops`, the way capture feeds it.
- `listen(seconds)`: `Capture().start()`, wait for samples, then peak in dB of the last second.
- `engine_checks(w, h, mode, fps)`: libraries, speed, analysis, fonts. What Android runs.

## Lyric font rows (2026-12-09)

`lyric_faces` checks every `fontstyles.FILES` entry is in `spektr_audio/fonts` (WARN with the
missing names: those styles fall back to clean). `letter_fonts` lists `ownfonts.scan(fresh=True)`
and shows the folder when empty. `real_text` asks `textraster.available()`: no is INFO, not a
fault (off Windows the words are dots). `fonts` is the FIGlet count; its row is "figlet fonts"
now, which is what it counts. All three link to the guide's Lyrics section (doctor SECTION).
