"""The font styles (fontstyles.py): a face per script, and limits that are said out loud."""
from __future__ import annotations

from pathlib import Path

import pytest

from spektr_audio import fontstyles as FS
from spektr_audio.render import stage, textraster

FONTS = Path(__file__).parents[1] / "spektr_audio" / "fonts"
SAMPLES = {"latin": "The night train hums, slowly!", "devanagari": "यह रात बहुत लंबी है",
           "arabic": "یہ رات بہت لمبی ہے", "japanese": "夜の電車は川を走る"}


def test_every_face_file_ships_with_its_licence():
    licences = (FONTS / "OFL-faces.txt").read_text(encoding="utf-8")
    assert all((FONTS / name).is_file() for name in FS.FILES)
    assert licences.count("SIL OPEN FONT LICENSE") >= len(FS.FILES)


def test_the_desktop_faces_stay_inside_the_size_budget():
    """The user: desktop under 50 MB. The faces are 17 MB of it, unpacked."""
    assert sum((FONTS / name).stat().st_size for name in FS.FILES) < 18_500_000


def test_limits_say_why():
    assert FS.refusal("pixel", "Lyrics") and not FS.refusal("pixel", "Lyric Line")
    assert FS.offered("TTY") == ("clean", "pixel", "terminal")
    assert FS.effective("handwritten", "Lyrics") == "clean"
    assert FS.effective("serif", "Lyric Rain") == "terminal"
    assert "not in Lyrics" in FS.label("pixel", "Lyrics") and FS.label("pixel", "TTY") == "pixel"


def test_the_script_picks_the_face():
    for kind, text in SAMPLES.items():
        assert FS.script(text) == kind
    assert FS.script("夜明", japanese=True) == "japanese" and FS.script("夜明") == "other"
    assert FS.face("handwritten", SAMPLES["devanagari"], "Lyric Line")[0] == "Kalam"
    assert FS.face("bold", SAMPLES["japanese"], "Lyrics") is None
    assert FS.face("rounded", SAMPLES["devanagari"], "Lyric Line") is None


@pytest.mark.skipif(not textraster.available(), reason="real text needs Windows GDI")
@pytest.mark.parametrize("style", [s for s in FS.STYLES if s not in ("clean", "terminal")])
def test_every_chosen_face_loads_and_has_its_scripts_letters(style):
    for kind, (family, weight) in FS.FACES[style].items():
        assert stage.styled(style, SAMPLES[kind], "Lyric Line", 800) == (family, weight), (style, kind)
