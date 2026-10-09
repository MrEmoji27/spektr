"""Boot's htop screen fills its empty corner with spektr's own source streaming past, a sync ratio, a psy level and a hazard stripe."""
from __future__ import annotations

import numpy as np

import spektr_audio.modes as M
from spektr_audio.analysis import N_BANDS
from spektr_audio.modes import Ctx
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["gruvbox"])


def _run(w, h, seconds=30.0):
    m = M.get("Boot")
    st: dict = {}
    text = ""
    for k in range(int(seconds * 30)):
        t = k / 30
        bands = np.full(N_BANDS, 0.5)
        ctx = Ctx(w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands,
                  wave=np.zeros(512), stereo=np.zeros((512, 2)), frame=k, t=t, dt=1 / 30,
                  energy=0.5, silent=False, palette=PAL, state=st, tempo_bpm=120.0,
                  beat_phase=(t * 2) % 1.0, beat_in_bar=int(t * 2) % 4, bar_confidence=0.9)
        codes, _ = m.fn(ctx)
        text = "\n".join("".join(map(chr, row)) for row in codes)
    return st[("boot", w, h)], text


def test_the_panel_fills_the_corner_on_a_wide_screen():
    st, text = _run(160, 40)
    assert st["phase"] == "top"
    for word in ("spektr_audio/modes/boot.py", "SYNC RATIO", "PSY LEVEL", "EMERGENCY"):
        assert word in text, word
    assert "_SOURCE" in text or "def " in text or "import" in text      # the source itself, typed out


def test_no_panel_where_there_is_no_room():
    st, text = _run(60, 20)
    assert st["phase"] == "top" and "SYNC RATIO" not in text


def test_zemo_is_the_admin():
    _, text = _run(160, 40)
    assert " zemo " in text, "the process table runs as the admin"
    assert "root" in text, "the kernel and X still run as root"
    from spektr_audio.modes import boot
    assert any("user zemo" in name for name in boot.SERVICES)
    assert any(label.startswith("Administrator") for label, _ in boot.DEVICES)
