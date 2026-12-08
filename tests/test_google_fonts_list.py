"""The free-font list (tools/build_google_fonts.py): one table, the same on the desktop and the
tablet, every family under a free licence, four fields a line as GoogleFonts.kt reads them."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESKTOP = ROOT / "spektr_audio/data/google_fonts.tsv"
TABLET = ROOT / "android/app/src/main/assets/fonts/google-fonts.tsv"


def _rows() -> list[list[str]]:
    return [line.split("\t") for line in DESKTOP.read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("#")]


def test_one_list_on_both():
    assert DESKTOP.read_bytes() == TABLET.read_bytes()


def test_every_family_is_free_and_well_formed():
    rows = _rows()
    assert len(rows) > 1500
    assert all(len(r) == 4 and r[0] for r in rows)
    assert {r[2] for r in rows} <= {"OFL", "APACHE2", "UFL"}
    assert {r[1] for r in rows} <= {"sans serif", "serif", "display", "handwriting", "monospace"}
    names = [r[0] for r in rows]
    assert len(names) == len(set(names))
    assert {"Anton", "VT323", "Press Start 2P"} <= set(names)


def test_the_list_ships_in_the_package():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "google_fonts.tsv" in text
