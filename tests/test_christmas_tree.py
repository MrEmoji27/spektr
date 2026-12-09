"""Christmas Tree: a melody note lights its own bulbs, a beat's wave flares the star, silence puts
the lights out, and the GPU's segments and discs draw the tree where the terminal's dots are."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import christmas as X
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ruby"])
ROOT = Path(__file__).resolve().parent.parent


def _ctx(st, k, w=113, h=34, chroma=None, silent=False, tempo=0.0, onsets=0):
    t = k / 60.0
    b = np.full(16, 0.6)
    beat = 60.0 / tempo if tempo else 1.0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=t, dt=1 / 60, energy=0.0 if silent else 0.4, silent=silent, palette=PAL, state=st,
               chroma=np.zeros(12, np.float32) if chroma is None else chroma, tempo_bpm=tempo,
               beat_phase=(t / beat) % 1.0 if tempo else 0.0, onsets=onsets,
               beat_in_bar=int(t / beat) % 4 if tempo else None, bar_confidence=0.9 if tempo else 0.0)


def _grown(w=113, h=34):
    """A state with the tree grown (GROW_S skipped) and drawn once."""
    st: dict = {}
    X.christmas_tree(_ctx(st, 0, w, h))
    st["christmas"]["p"] = 1.0
    X.christmas_tree(_ctx(st, 1, w, h))
    return st


def test_grows_from_the_star_down():
    st: dict = {}
    X.christmas_tree(_ctx(st, 0))
    for k in range(1, 61):
        X.christmas_tree(_ctx(st, k))
    d = st["christmas"]["scene"]["dots"]
    p = st["christmas"]["p"]
    shown = d["birth"] <= p
    # A second in: the star is up, the presents at the foot are not.
    assert shown[d["kind"] == X.STAR].all()
    assert not shown[d["kind"] == X.GIFT].any()
    assert 0.1 < p < 0.25


def test_a_note_lights_its_own_bulbs():
    st = _grown()
    note = 4
    chroma = np.zeros(12, np.float32)
    chroma[note] = 1.0
    for k in range(2, 20):
        X.christmas_tree(_ctx(st, k, chroma=chroma))
    s = st["christmas"]
    bl = s["scene"]["geo"]["bulbs"]
    lv = X._bulb_levels(s, bl, 19 / 60.0, 1.0)
    mine = bl["note"] == note
    assert mine.any() and (~mine).any()
    assert lv[mine].min() > lv[~mine].max() + 0.3
    # Neighbours on the string go round the circle of fifths (the far side's bulbs are left
    # out, so now and then two the same meet): a chord's notes sit side by side.
    step = (bl["note"][1:] - bl["note"][:-1]) % 12
    assert (step == 7).mean() > 0.8


def test_a_beat_runs_up_and_flares_the_star():
    st = _grown()
    s = st["christmas"]
    s["waves"].append([2 / 60.0, 1.0, True, False])
    s["flare"] = 0.0
    lit = []
    for k in range(2, 2 + int(X.WAVE_S * 60) + 6):
        X.christmas_tree(_ctx(st, k))
        lit.append(s["flare"])
    assert lit[0] < 0.05 and max(lit) > 0.8


def _lights(st, k, silent):
    """Each cell's light this frame, and the drawn tree's groups."""
    s = st["christmas"]
    dr, dc = 34 * 4, 113 * 2
    snow, X._snow = X._snow, lambda *a: np.zeros((0, 3))     # the tree alone, no flakes in front
    try:
        _, light, _ = X._paint(_ctx(st, k, silent=silent), s, s["scene"], s["drawn"], dr, dc)
    finally:
        X._snow = snow
    return light.reshape(-1), s["drawn"]["groups"]


def test_silence_puts_the_lights_out():
    """The terminal: without music the tree stands dark. No bulbs, no star, the boughs unlit; only
    the snow on the ground keeps its glimmer."""
    st = _grown()
    for k in range(2, 2 + 60 * 6):
        X.christmas_tree(_ctx(st, k, silent=True))
    assert st["christmas"]["night"] < 0.01
    light, gr = _lights(st, 2 + 60 * 6, True)
    dark = lambda at: light[at].max() < 0.01
    assert dark(gr["bulb"][0]) and dark(gr["star"][0])
    at, _, _, kind, _ = gr["body"]
    assert dark(at[kind != X.GROUND_K])
    assert light[at[kind == X.GROUND_K]].max() > 0.05


def test_a_silent_start_stands_dark_until_the_music_lights_it_from_the_star():
    st = {}
    for k in range(120):
        X.christmas_tree(_ctx(st, k, silent=True))
    s = st["christmas"]
    assert s["p"] == 0.0
    assert s["drawn"]["mask"].sum() > 1000                # the whole tree is there, unlit
    light, gr = _lights(st, 120, True)
    dark = lambda at: light[at].max() < 0.01
    assert dark(gr["bulb"][0]) and dark(gr["star"][0])
    for k in range(120, 180):
        X.christmas_tree(_ctx(st, k))
    assert 0.0 < s["p"] < 1.0
    light, gr = _lights(st, 180, False)
    at, w, born = gr["star"]
    assert light[at].max() > 0.3                         # the star first
    at, _, _, kind, born = gr["body"]
    late = (kind == X.TREE_K) & (born > s["p"])
    assert late.any() and light[at[late]].max() == 0.0   # the lower boughs still dark


def test_nothing_behind_the_tree_but_the_night():
    g = X.build(136, 226, 1.0)
    for part in ("segs", "discs", "specks"):
        col = 4 if part == "segs" else 3 if part == "discs" else 2
        assert not (g[part][:, col] == X.SKY).any()      # no stars, no far hill


def test_a_drop_sends_a_shooting_star_over_the_sky_and_not_two_at_once():
    from types import SimpleNamespace

    st = _grown()
    s = st["christmas"]
    drop = SimpleNamespace(drop=True, down=False, intensity=1.0)
    c = _ctx(st, 700)
    X._meteor_tick(c, s, drop)
    t0 = s["meteor"][0]
    X._meteor_tick(_ctx(st, 730), s, drop)
    assert s["meteor"][0] == t0                          # one at a time, then a gap
    assert X._meteor(s, t0 + 0.5, 136, 226, 1.0) is not None
    assert X._meteor(s, t0 + X.METEOR_S + 0.01, 136, 226, 1.0) is None
    head, tail, _ = X._meteor(s, t0 + 0.5, 136, 226, 1.0)
    assert head[1] > tail[1] and head[1] < 0.5 * 136      # down a little, high in the sky
    X._meteor_tick(_ctx(st, 800, silent=True), s, drop)
    assert s["meteor"][0] == t0                          # none in silence


def test_the_snow_falls_in_three_depths_the_near_faster():
    st = _grown()
    s = st["christmas"]
    sn = X._snow(_ctx(st, 900), s, 136, 226, s["scene"]["geo"]["sh"])
    layer = sn[:, 2].astype(int)
    assert set(layer.tolist()) == {0, 1, 2}
    v = s["snow"]["v"]
    assert v[layer == 2].mean() > 1.5 * v[layer == 0].mean()


def test_comes_back_lit_from_the_star_again():
    st = _grown()
    X.christmas_tree(_ctx(st, 600))                     # ten seconds away, then back
    assert st["christmas"]["p"] < 0.01


def _raster(lines, points, dr, dc):
    out = np.zeros((dr, dc), bool)
    for x0, y0, _, x1, y1, _ in lines:
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 2
        s = np.linspace(0.0, 1.0, n)
        xs = np.floor(x0 + (x1 - x0) * s).astype(int)
        ys = np.floor(y0 + (y1 - y0) * s).astype(int)
        ok = (xs >= 0) & (xs < dc) & (ys >= 0) & (ys < dr)
        out[ys[ok], xs[ok]] = True
    for x, y, _, kind in points:
        r = kind - 200 if kind > 199.5 else kind - 100 if kind > 99.5 else 0.0
        if kind < 99.5:
            continue                                    # glows and the like: not the tree
        x0, x1 = max(0, int(x - r) - 1), min(dc, int(x + r) + 2)
        y0, y1 = max(0, int(y - r) - 1), min(dr, int(y + r) + 2)
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        out[y0:y1, x0:x1] |= (gx - x) ** 2 + (gy - y) ** 2 <= (r + 0.7) ** 2
    return out


def test_gpu_draws_the_tree_where_the_dots_are():
    w, h = 113, 34
    st = _grown(w, h)
    dots = st["christmas"]["scene"]["dots"]
    dr, dc = h * 4, w * 2
    tree = dots["flat"][np.isin(dots["kind"], (X.TREE_K, X.BULB, X.STAR, X.GIFT))]
    g: dict = {}
    X.christmas_tree_gpu(_ctx(g, 0, w, h))
    g["christmas"]["p"] = 1.0
    vals = X.christmas_tree_gpu(_ctx(g, 1, w, h))
    n, m = int(vals[2]), int(vals[3])
    data = np.frombuffer(g["christmas"]["gpu_bytes"], "<f4").astype(np.float64)
    assert np.isfinite(data).all()
    points, lines = data[:n * 4].reshape(n, 4), data[n * 4:n * 4 + m * 6].reshape(m, 6)
    assert (lines[:, [2, 5]] >= 0).all() and (lines[:, [2, 5]] <= 1.0001).all()
    assert (points[:, 2] >= 0).all() and (points[:, 2] <= 1.0001).all()
    drawn = _raster(lines, points, dr, dc).reshape(-1)
    assert drawn[tree].mean() > 0.9


def test_android_knows_it():
    bridge = (ROOT / "android/app/src/main/python/spektr_android.py").read_text(encoding="utf-8")
    assert '"Christmas Tree": (44, "christmas", "christmas_tree_gpu")' in bridge
    assert '"Christmas Tree": "christmas_tree_gpu_bytes"' in bridge
    kt = (ROOT / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt").read_text(encoding="utf-8")
    assert "XMAS_ID = 44" in kt and "XMAS_ID)" in kt
    pts = (ROOT / "android/app/src/main/kotlin/dev/spektr/PointsGpu.kt").read_text(encoding="utf-8")
    assert "aV.w > 9.5" in pts and "vKind == 7" in pts


def test_frame_cost_holds_at_fine_detail():
    """Grown, a frame at the user's fine detail (190x50 cells, 8x16 dots a cell) is light."""
    import time

    st = _grown(760, 200)
    times = []
    for k in range(2, 40):
        t0 = time.perf_counter()
        X.christmas_tree(_ctx(st, k, 760, 200, tempo=120.0))
        times.append(time.perf_counter() - t0)
    assert sorted(times)[len(times) // 2] < 0.03, math.fsum(times) / len(times)


def test_the_string_of_lights_starts_with_a_whole_run_across_the_front():
    """It used to start round the front already: two bulbs at the top, a gap, then the string."""
    g = X.build(136, 226, 1.0)
    bl = g["bulbs"]
    order = np.argsort(bl["birth"], kind="stable")
    first = bl["at"][order[:6]].astype(np.float64)
    step = np.hypot(np.diff(first[:, 0]), np.diff(first[:, 1]) * g["A"])
    assert step.max() < 3.0 * X.BULB_GAP * g["H"]           # six bulbs in one run, no jump
    assert first[:, 0].max() - first[:, 0].min() > 0.04 * g["H"]
