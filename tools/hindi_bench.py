"""How well romanised Hindi comes back in Devanagari, on real songs.

The bench now lives in :mod:`native_bench`, for every language. This
is the old path: it runs the same Hindi numbers as
``tools/native_bench.py --lang hi``.

    python tools/hindi_bench.py

Needs the network (lrclib.net only). Nothing is written to disk and
no lyrics are committed: they are fetched at run time and only the
scores are printed.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import native_bench  # noqa: E402

if __name__ == "__main__":
    sys.argv = [sys.argv[0], "--lang", "hi"]
    raise SystemExit(native_bench.main())
