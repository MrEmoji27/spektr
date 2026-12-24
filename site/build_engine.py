"""Build the browser preview's files into one folder: spektr.zip (spektr_audio without the
terminal UI, the lyric tables or compiled bits, plus the Android bridge at the root) and
themes.json (every built-in theme's ramp, so the page can show them before Python loads)."""

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "py"

SKIP_DIRS = {"__pycache__", "ui"}
SKIP_SUFFIX = {".pyc", ".pyd", ".so", ".c", ".gz", ".ttf"}
STOPS = 8


def files():
    pkg = ROOT / "spektr_audio"
    for p in sorted(pkg.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if SKIP_DIRS & set(rel.parts) or p.suffix in SKIP_SUFFIX:
            continue
        yield p, rel.as_posix()
    yield ROOT / "android/app/src/main/python/spektr_android.py", "spektr_android.py"


def themes():
    sys.path.insert(0, str(ROOT))
    from spektr_audio.render.palette import BUILTIN, Palette

    out = []
    for name in sorted(BUILTIN):
        th = BUILTIN[name]
        hexes = Palette(th).hexes
        step = (len(hexes) - 1) / (STOPS - 1)
        out.append({"name": name, "bg": th.bg, "fg": th.fg,
                    "ramp": [hexes[round(i * step)] for i in range(STOPS)]})
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    z_path = OUT / "spektr.zip"
    n = 0
    with zipfile.ZipFile(z_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src, arc in files():
            z.write(src, arc)
            n += 1
    t = themes()
    (OUT / "themes.json").write_text(json.dumps(t, separators=(",", ":")), encoding="utf-8")
    print(f"{z_path} {n} files {z_path.stat().st_size / 1e6:.2f} MB; themes.json {len(t)} themes")


if __name__ == "__main__":
    main()
