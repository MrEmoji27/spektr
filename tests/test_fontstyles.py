"""The font styles (fontstyles.py): a face per script, and limits that are said out loud."""
from __future__ import annotations

from pathlib import Path

import pytest

from spektr_audio import fontstyles as FS
from spektr_audio.render import stage, textraster

FONTS = Path(__file__).parents[1] / "spektr_audio" / "fonts"
SAMPLES = {"latin": "The night train hums, slowly!", "devanagari": "यह रात बहुत लंबी है",
           "arabic": "یہ رات بہت لمبی ہے", "japanese": "夜の電車は川を走る",
           "bengali": "আলো ধরে রাখো", "gujarati": "પ્રકાશ પકડી રાખો", "gurmukhi": "ਰੋਸ਼ਨੀ ਫੜੀ ਰੱਖੋ",
           "malayalam": "വെളിച്ചം പിടിക്കൂ", "oriya": "ଆଲୋକ ଧରି ରଖ"}


def test_every_face_file_ships_with_its_licence():
    licences = (FONTS / "OFL-faces.txt").read_text(encoding="utf-8")
    assert all((FONTS / name).is_file() for name in FS.FILES)
    assert licences.count("SIL OPEN FONT LICENSE") >= len(FS.FILES)


def test_the_desktop_faces_stay_inside_the_size_budget():
    """The user: desktop under 50 MB. The faces are 25.7 MB of it, unpacked (one face a native
    script added 2026-12-08, 3.4 MB; rounded Baloo for six Indian scripts and pixel DotGothic16
    added 2026-12-09, 4.9 MB; the installer was 36.5 MB before both)."""
    assert sum((FONTS / name).stat().st_size for name in FS.FILES) < 26_500_000


def test_limits_say_why():
    assert not FS.refusal("pixel", "Lyrics") and not FS.refusal("handwritten", "Lyrics")  # 2026-12-09
    assert FS.refusal("bold", "TTY") and not FS.refusal("pixel", "Lyric Line")
    assert FS.offered("TTY") == ("clean", "pixel", "terminal")
    assert FS.effective("handwritten", "Lyrics") == "handwritten"
    assert FS.effective("bold", "TTY") == "clean"
    assert FS.effective("serif", "Lyric Rain") == "terminal"
    assert "not in TTY" in FS.label("bold", "TTY") and FS.label("pixel", "TTY") == "pixel"


def test_the_script_picks_the_face():
    for kind, text in SAMPLES.items():
        assert FS.script(text) == kind
    assert FS.script("夜明", japanese=True) == "japanese" and FS.script("夜明") == "other"
    assert FS.face("handwritten", SAMPLES["devanagari"], "Lyric Line")[0] == "Kalam"
    assert FS.face("bold", SAMPLES["japanese"], "Lyrics") is None
    assert FS.face("rounded", SAMPLES["devanagari"], "Lyric Line") == ("Baloo 2", 600)   # 2026-12-09
    assert FS.face("rounded", SAMPLES["bengali"], "Lyric Line") == ("Baloo Da 2", 600)
    assert FS.face("pixel", SAMPLES["japanese"], "Lyric Line") == ("DotGothic16", 400)


@pytest.mark.skipif(not textraster.available(), reason="real text needs Windows GDI")
@pytest.mark.parametrize("style", [s for s in FS.STYLES if s not in ("clean", "terminal")])
def test_every_chosen_face_loads_and_has_its_scripts_letters(style):
    for kind, (family, weight) in FS.FACES[style].items():
        assert stage.styled(style, SAMPLES[kind], "Lyric Line", 800) == (family, weight), (style, kind)


def test_every_native_script_has_its_own_face_shipped():
    """One face a script the lyrics are turned into (romantonative.LANGS), its file shipped and
    named as the table says."""
    from spektr_audio import ownfonts
    from spektr_audio.romantonative import LANGS

    samples = {"bn": "আ", "gu": "આ", "hi": "क", "kn": "ಕ", "ml": "ക",
               "mr": "क", "pa": "ਕ", "sd": "س", "si": "ක", "ta": "க",
               "te": "క", "ur": "س"}
    assert set(samples) == set(LANGS)
    families = {ownfonts.read(FONTS / name).family for name in FS.FILES}
    for lang, ch in samples.items():
        got = FS.native(ch)
        assert got is not None, lang
        assert got[0] in families, lang
    assert FS.native("hello") is None and FS.native("あ") is None      # system faces
