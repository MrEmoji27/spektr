"""The tablet's named font styles are the desktop's: same faces, files that ship.

EngineManager.kt STYLE_FACES lists asset files; SCRIPT_FONTS names each file's family. Every
family fontstyles.FACES gives a style must be in the tablet's list for it, and nothing more."""
from __future__ import annotations

import re
from pathlib import Path

from spektr_audio import fontstyles

ROOT = Path(__file__).resolve().parent.parent
KT = (ROOT / "android/app/src/main/kotlin/dev/spektr/EngineManager.kt").read_text(encoding="utf-8")
ASSETS = ROOT / "android/app/src/main/assets/fonts/script"


def _tablet_styles() -> dict:
    block = KT[KT.index("val STYLE_FACES"):KT.index("private val JAPANESE_FACES")]
    return {name: re.findall(r'"([\w-]+\.ttf)"', body)
            for name, body in re.findall(r'"(\w+)" to listOf\(([^)]*)\)', block)}


def _family_of_file() -> dict:
    return dict(re.findall(r'ScriptFont\("([\w-]+\.ttf)", "([^"]+)"', KT))


def test_the_tablet_styles_use_the_desktop_faces():
    tablet, family = _tablet_styles(), _family_of_file()
    desktop = {k: v for k, v in fontstyles.FACES.items() if v}       # clean: the system's own
    assert set(tablet) == set(desktop)
    for style, faces in desktop.items():
        want = {name for name, _weight in faces.values()}
        assert {family[f] for f in tablet[style]} == want, style


def test_every_style_face_ships_and_latin_comes_first():
    for style, files in _tablet_styles().items():
        assert all((ASSETS / f).is_file() for f in files), style
        latin = fontstyles.FACES[style].get("latin")
        assert latin and _family_of_file()[files[0]] == latin[0], f"{style}: Latin face must lead the chain"
