# `spektr_audio/render/_runs.c` and `setup.py`

Notes for the optional C extension (see [the index](../../README.md)).

## Why it exists

The direct writer (`render/direct.py`, `Screen.frame`) turns a frame into
terminal escapes. On a many-coloured mode at a large size nearly every cell is
its own colour run: Swell at 400x100 has about 31,000 runs in 40,000 cells, and
about 1.1 MB of output a frame. Python spent about 0.45 us a run joining the
pieces (cursor move, colour escape, glyph slice), 14 to 17 ms a frame, most of
the 16.7 ms budget at 60 fps.

Tried first, in pure Python, and dropped (2026-09-27):

- a `zip`/`chain` join instead of the append loop: no gain;
- merging near-equal colours into one run: runs only fell from 31k to 23k even
  at 16-step bands, because Swell's texture changes colour cell to cell;
- gathering the whole output with numpy indexing: twice as slow.

## What it does

`assemble(text, escapes, esc, start, length, row, col)` builds the frame's
string in two passes: the first sums the length (and checks every index), the
second allocates one `str` and copies each run's pieces into it with
`PyUnicode_CopyCharacters`. `row < 0` means the run continues its row, so no
cursor move is written. All the numpy work (finding changed rows, runs,
colours) stays in Python; only the join moved.

Measured on the busiest real Swell frame at 400x100: 17.1 ms in Python,
6.6 ms with the extension, identical output.

## Fallback and switches

- The extension is optional. If it is not built (Android, a pip install from
  the pure wheel, no compiler), `direct.py` uses the Python loop, unchanged.
- `SPEKTR_NO_ACCEL=1` forces the Python writer at runtime, for debugging.
  CI runs `tests/test_direct_writer.py` both ways; `tests/test_direct_accel.py`
  checks the two writers produce the same string.
- `SPEKTR_PURE=1` makes `setup.py` build no extension. The PyPI workflow sets
  it: a wheel built on Ubuntu with the extension would be tagged
  `linux_x86_64`, which PyPI rejects. Per-platform PyPI wheels would need
  cibuildwheel; until then pip users get the Python writer.
- `optional=True` means a failed compile never fails an install.
- `pip install -e .` builds it in place (MSVC on Windows, gcc on Linux), which
  is what the Windows and Linux release builds do, and PyInstaller bundles it
  (`hiddenimports` in `packaging/spektr.spec`).
- `android/scripts/sync-python.ps1` strips `*.pyd`, `*.so` and `*.c` from the
  Android copy: Chaquopy runs the Python writer.
