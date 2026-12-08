"""The JP family has to go quiet when the music does.

Every one of these was a picture that did not match its audio, and none of
them showed up in the audit, because the audit asks whether a mode moves and
responds — not whether it *stops*.

* JP Pulse lit a full hot ring at its hub in silence: a peak of 0 floors
  to bulb 0, and bulb 0 was drawn as a peak. It also launched chasers off a
  timer, so the ring was flared by beats that were not there.
* JP Drift (when it was a sand pile) only ever gained sand: the panel froze
  full when the music stopped.
* The flat panel lit its bottom bulb at any positive level, and bands decay
  toward zero without reaching it, so every column kept one lit bulb for as
  long as the app stayed open after a track ended.

And one that is about legibility rather than timing: unlit bulbs were drawn in
ramp index 0, which on half the themes is the loudest colour on the ramp and on
most of the rest is nearly the background. They are now drawn in a colour
chosen by measured contrast, and that has to stay visible on every theme.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import spektr_audio.modes as M  # noqa: E402
import spektr_audio.modes.jp as K  # noqa: E402
from spektr_audio.analysis import N_BANDS  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette, contrast_ratio, rgb_to_hex  # noqa: E402
from spektr_audio.render import SPACE  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
FLAT = ["JP Bars", "JP Drift"]
FAMILY = FLAT + ["JP Pulse"]
DT = 1 / 60
_X = np.linspace(0.0, 1.0, N_BANDS)


def _bass(t: float) -> np.ndarray:
    """A kick on every half second over a quiet top end."""
    kick = np.exp(-(t % 0.5) / 0.12)
    lo = np.clip(0.35 + 0.6 * kick, 0, 1) * np.exp(-(_X / 0.18) ** 2)
    mid = 0.28 * np.exp(-((_X - 0.45) / 0.2) ** 2)
    return np.clip(lo + mid + 0.08, 0.0, 1.0)


def _ctx(w, h, state, t, bands, peaks=None, onsets=0, pal=PAL):
    if peaks is None:
        peaks = bands
    return Ctx(
        w=w, h=h, bands=bands, peaks=peaks, bands_l=bands, bands_r=bands,
        wave=np.zeros(512), stereo=np.zeros((512, 2)), frame=int(t / DT), t=t,
        dt=DT, energy=float(np.mean(bands)), silent=float(np.max(bands)) < 0.02,
        palette=pal, state=state, onsets=onsets,
        onset_strength=0.8 if onsets else 0.0,
    )


def _play(name, w, h, state, t0, secs, source, onset_every=None, pal=PAL):
    """Render ``secs`` of ``source(t)``, smoothed and peak-held like the app."""
    fn = M.get(name).fn
    sm = np.zeros(N_BANDS)
    pk = np.zeros(N_BANDS)
    out = None
    for f in range(int(round(secs / DT))):
        t = t0 + f * DT
        raw = source(t)
        sm = sm + (raw - sm) * np.where(raw > sm, 0.6, 0.12)
        pk = np.maximum(pk - 0.6 * DT, sm)
        onset = int(onset_every is not None and (t % onset_every) < DT)
        out = fn(_ctx(w, h, state, t, sm.copy(), pk.copy(), onset, pal))
    return out


def _silence(t):
    return np.zeros(N_BANDS)


def _quiet_picture(name, codes, cidx, pal=PAL):
    """What is left on screen that is not an unlit bulb or the panel's printed text."""
    recede = K.recede_index(pal)
    if name in FLAT:
        lit = (codes == K._LED) | (codes == K._PEAK) | (codes == K._TRAIL)
        return int(np.count_nonzero(lit))
    return int(np.count_nonzero((codes != SPACE) & (cidx != recede)))


@pytest.mark.parametrize("size", [(120, 40), (60, 20)])
@pytest.mark.parametrize("name", FAMILY)
def test_silence_draws_only_unlit_bulbs(name, size):
    state: dict = {}
    codes, cidx = _play(name, *size, state, 0.0, 3.0, _silence)[:2]
    assert _quiet_picture(name, codes, cidx) == 0
    if name in FLAT:
        # In silence the panel is its unlit bulbs, faint (the user, 2026-12-09: gone, then back
        # subtle, terminal only).
        drawn = codes != SPACE
        assert drawn.any(), "the panel itself vanished in silence"
        assert (codes[drawn] == K._OFF).all() and (cidx[drawn] == K.unlit_index(PAL)).all()


@pytest.mark.parametrize("size", [(120, 40), (60, 20)])
@pytest.mark.parametrize("name", FAMILY)
def test_every_variant_clears_after_the_music_stops(name, size):
    """Twenty seconds of bass, then silence: dark again within four seconds.

    The source after the stop is a decaying tail rather than zeros, because
    that is what the analyser hands over — a level that approaches zero and
    never reaches it is what kept the bottom bulb lit.
    """
    state: dict = {}
    _play(name, *size, state, 0.0, 20.0, _bass, onset_every=0.5)
    codes, cidx = _play(name, *size, state, 20.0, 4.0, lambda t: _bass(20.0) * 1e-7)[:2]
    assert _quiet_picture(name, codes, cidx) == 0


def test_pulse_launches_chasers_only_on_onsets():
    state: dict = {}
    steady = lambda t: np.full(N_BANDS, 0.5)  # noqa: E731
    _play("JP Pulse", 120, 40, state, 0.0, 5.0, steady)
    born = next(v for k, v in state.items() if k[0] == "jp_pulse")["born"]
    assert np.all(born < 0), "a chaser launched with no onset"

    _play("JP Pulse", 120, 40, state, 5.0, 0.2, steady, onset_every=0.1)
    assert np.any(born >= 5.0), "an onset no longer launches a chaser"


def test_pulse_draws_no_peak_at_the_hub_in_silence():
    """The specific failure: a peak of 0 landing on bulb 0 of every spoke."""
    state: dict = {}
    fn = M.get("JP Pulse").fn
    z = np.zeros(N_BANDS)
    for f in range(30):
        codes, cidx = fn(_ctx(120, 40, state, f * DT, z, z))[:2]
    assert np.all(cidx[codes != SPACE] == K.recede_index(PAL))


def _steady(level):
    return lambda t: np.full(N_BANDS, level)


def test_drift_sheds_bulbs_when_a_column_falls():
    """The mechanic: a bar that drops loses bulbs, and they fall on their own.

    Measured as ink above the bar. The level is held high, then dropped, and
    the panel must still be lit well above where the bar now is.
    """
    state: dict = {}
    _play("JP Drift", 120, 40, state, 0.0, 1.0, _steady(0.95))
    codes = _play("JP Drift", 120, 40, state, 1.0, 0.15, _steady(0.05))[0]
    rows = codes.shape[0]
    above = int(np.count_nonzero(codes[: rows // 2] == K._LED))
    assert above, "nothing fell: the panel is empty above the bar"


def test_drift_bulbs_fall_downward():
    """They travel toward the foot, not away from it."""
    state: dict = {}
    _play("JP Drift", 120, 40, state, 0.0, 1.0, _steady(0.95))
    centres = []
    for _ in range(3):
        codes = _play("JP Drift", 120, 40, state, 1.0, 0.12, _steady(0.05))[0]
        lit = np.argwhere(codes == K._LED)
        centres.append(float(lit[:, 0].mean()) if lit.size else float("nan"))
    assert centres[0] < centres[-1], f"ink rose instead of falling: {centres}"


def test_drift_top_bulb_holds_then_falls_back_into_the_bar():
    """The user's words (2026-12-09): hold the top bulb, and fall when the bar goes down. A bar
    dropped from loud to quiet leaves its top bulb where it was for a moment, then it falls, and
    within a second it is the bar's top again."""
    state: dict = {}
    _play("JP Drift", 120, 40, state, 0.0, 1.0, _steady(0.95))
    first = _play("JP Drift", 120, 40, state, 1.0, 0.05, _steady(0.35))[0]
    lit = np.argwhere(first == K._LED)
    assert lit[:, 0].min() <= 2, "the top bulb did not hold up where the bar was"
    rows_seen = []
    for k in range(6):
        codes = _play("JP Drift", 120, 40, state, 1.05 + k * 0.05, 0.05, _steady(0.35))[0]
        rows_seen.append(int(np.argwhere(codes == K._LED)[:, 0].min()))
    assert rows_seen[-1] > rows_seen[0], f"the top bulb never fell: {rows_seen}"
    codes = _play("JP Drift", 120, 40, state, 1.4, 1.0, _steady(0.35))[0]
    col = codes[K.bulb_row_index(40), 5]
    lit_k = np.flatnonzero(col == K._LED)
    assert lit_k.size and (np.diff(lit_k) == 1).all(), "the top bulb never rejoined its bar"


def test_jp_bars_peak_led_holds_then_falls_faster_and_faster():
    """A real meter's peak lamp holds at the top, then drops under gravity."""
    state: dict = {}
    _play("JP Bars", 120, 40, state, 0.0, 0.5, _steady(0.95))
    rows_of_peak = []
    for f in range(40):
        codes = _play("JP Bars", 120, 40, state, 0.5 + f * DT, DT, _steady(0.05))[0]
        peaks = np.argwhere(codes == K._PEAK)
        rows_of_peak.append(int(peaks[:, 0].min()) if peaks.size else None)
    held = [r for r in rows_of_peak[: int(0.3 / DT)] if r is not None]
    assert held and len(set(held)) == 1, f"the peak did not hold: {held}"
    moving = [r for r in rows_of_peak[int(0.5 / DT):] if r is not None]
    steps = np.diff(moving)
    assert len(moving) > 3 and steps.sum() > 0, "the peak never fell"
    assert steps[-3:].mean() >= steps[:3].mean(), "the fall did not speed up"


def test_pulse_rings_on_the_beat():
    """A beat lights the outermost bulb of every spoke, briefly."""
    fn = M.get("JP Pulse").fn
    bands = np.full(N_BANDS, 0.2)
    state: dict = {}

    def outer_ring_lit(t, onsets) -> int:
        codes = fn(_ctx(120, 40, state, t, bands, onsets=onsets))[0]
        geo = next(v for k, v in state.items() if k[0] == "jp_dial")
        dots = np.zeros(geo["bulb"].shape, dtype=bool)
        bits = (codes - 0x2800).clip(0, 255)
        for r, c, bit in ((0, 0, 1), (1, 0, 2), (2, 0, 4), (0, 1, 8),
                          (1, 1, 16), (2, 1, 32), (3, 0, 64), (3, 1, 128)):
            dots[r::4, c::2] = (bits & bit) != 0
        return int((dots & geo["ok"] & (geo["bulb"] == K._RING_SEGS - 1)).sum())

    outer_ring_lit(0.0, 0)
    flash = outer_ring_lit(DT, 1)
    after = outer_ring_lit(0.3, 0)
    assert flash > after * 2 + 20, (flash, after)


def test_the_ladder_is_coloured_in_zones_like_hardware():
    """Three zones -- low, mid, top -- rather than one smooth gradient: the
    jumps between them are far bigger than the slope inside one."""
    steps = np.diff(K.zone(np.linspace(0.0, 1.0, 200)))
    assert (steps > 0.05).sum() == 2
    assert steps[steps < 0.05].max() < 0.01


def test_drift_answers_quiet_input_without_accumulating():
    """Quiet material must not slowly fill the panel."""
    state: dict = {}
    codes = _play("JP Drift", 120, 40, state, 0.0, 8.0, _steady(0.18))[0]
    lit = int(np.count_nonzero(codes == K._LED))
    col_band, active = M.band_columns(120, M.Ctx(w=120, h=40, bands=np.zeros(N_BANDS), peaks=np.zeros(N_BANDS),
        bands_l=np.zeros(N_BANDS), bands_r=np.zeros(N_BANDS), wave=np.zeros(8), stereo=np.zeros((8, 2)),
        frame=0, t=0.0, dt=DT, energy=0.0, silent=True, palette=PAL, state={}).n_display)
    panel = K.bulb_count(40) * int(active.sum())               # every bulb, lit or not
    assert lit < panel * 0.4, f"quiet input filled {lit} of {panel} bulbs"
def test_peaks_and_trails_never_cover_a_lit_bulb():
    """Lit bulbs are the heaviest ink and nothing is drawn over them."""
    state: dict = {}
    fn = M.get("JP Bars").fn
    sm = np.zeros(N_BANDS)
    pk = np.zeros(N_BANDS)
    for f in range(600):
        t = f * DT
        raw = _bass(t)
        sm = sm + (raw - sm) * np.where(raw > sm, 0.6, 0.12)
        pk = np.maximum(pk - 0.6 * DT, sm)
        ctx = _ctx(120, 40, state, t, sm.copy(), pk.copy())
        codes = fn(ctx)[0]
        head, rows = 0, 40                                   # no strips: the ladder is the screen
        col_band, active = M.band_columns(120, ctx.n_display)
        levels = np.where(active, ctx.display_bands(ctx.n_display)[col_band], 0.0)
        lit_rows = K.crest_bulb(levels, rows) + 1            # bulbs lit per column
        for c in np.flatnonzero(active & (lit_rows > 0)):
            rws = head + K.bulb_row_index(rows)[: lit_rows[c]]
            assert np.all(codes[rws, c] == K._LED), f"column {c} lost a lit bulb at frame {f}"


@pytest.mark.parametrize("theme", sorted(BUILTIN))
def test_unlit_bulbs_stay_visible_on_every_theme(theme):
    """Visible, not necessarily quiet: on about thirty built-ins every ramp
    entry is well above the 2.2 target, so there the dots recede by glyph size
    alone. What must never happen is the old failure on the dark ramps — a
    colour at contrast 1.2 that is simply not there."""
    pal = Palette(BUILTIN[theme])
    rgb = np.clip(np.rint(pal.rgb), 0, 255).astype(int)
    ratios = [contrast_ratio(rgb_to_hex(c), pal.theme.bg) for c in rgb]
    got = ratios[K.recede_index(pal)]
    assert got >= min(1.8, max(ratios)), f"unlit bulbs at contrast {got:.2f} on {theme}"
    assert got <= max(ratios)


def _kick_loop(name, secs, fps=60):
    """Bars and Drift under the kick loop, frame by frame: yields (codes, crest bulb per column)."""
    fn = M.get(name).fn
    dt = 1.0 / fps
    state: dict = {}
    sm = np.zeros(N_BANDS)
    pk = np.zeros(N_BANDS)
    rows = 50
    for f in range(int(secs * fps)):
        t = f * dt
        raw = _bass(t)
        sm = sm + (raw - sm) * np.where(raw > sm, 1 - 0.4 ** (dt * 60), 1 - 0.88 ** (dt * 60))
        pk = np.maximum(pk - 0.6 * dt, sm)
        ctx = Ctx(w=190, h=rows, bands=sm.copy(), peaks=pk.copy(), bands_l=sm, bands_r=sm,
                  wave=np.zeros(512), stereo=np.zeros((512, 2)), frame=f, t=t, dt=dt,
                  energy=float(sm.mean()), silent=False, palette=PAL, state=state,
                  onsets=int((t % 0.5) < dt), onset_strength=0.8)
        codes = fn(ctx)[0]
        col_band, active = M.band_columns(190, ctx.n_display)
        levels = np.where(active, ctx.display_bands(ctx.n_display)[col_band], 0.0)
        yield codes[K.bulb_row_index(rows)], K.crest_bulb(levels, rows)


@pytest.mark.parametrize("fps", [60, 144])
def test_drift_top_bulb_is_seen_clear_of_its_bar_and_only_one(fps):
    """Under kicks the top bulb hangs clear of the falling bar (air between them) on a good share
    of frames, and a column never shows more than that one bulb above its bar. The bug before
    (2026-12-09): shed bulbs landed the frame they broke off and nothing was ever in the air."""
    c = 5  # a bass column
    airborne = frames = 0
    for codes, crest in _kick_loop("JP Drift", 3.0, fps):
        col = codes[:, c]
        top = crest[c]
        above = np.flatnonzero(col[top + 1:] == K._LED)
        assert above.size <= 1, f"{above.size} bulbs over one bar"
        airborne += bool(above.size and above[0] > 0)
        frames += 1
    assert airborne > frames * 0.15, f"the top bulb was clear of its bar on {airborne} of {frames}"


@pytest.mark.parametrize("fps", [60, 144])
def test_bars_sheds_one_short_block_with_air_under_it(fps):
    """The bug of 2026-12-09: a falling bar shed a bulb every frame and the trail climbed in whole
    steps, so the ladder above each bar filled with striped lit bulbs as heavy as the bar, and the
    reading was lost. Now each fall sheds the bar's top as one block of at most three bulbs; it
    rises clear of the bar and dies young."""
    c = 5
    clear = 0
    for codes, crest in _kick_loop("JP Bars", 3.0, fps):
        col = codes[:, c]
        top = crest[c]
        above = np.flatnonzero(col[top + 1:] == K._LED)
        assert above.size <= K._SHED_BULBS, f"{above.size} trail bulbs over one bar"
        if above.size and above.min() > 0:
            clear += 1
    assert clear > 20, "the shed block never came clear of its bar"


@pytest.mark.parametrize("theme", ["ruby", "gruvbox", "ember", "nord"])
def test_unlit_bulbs_are_fainter_than_before(theme):
    """The unlit dots came back subtle (2026-12-09): never more contrast than the old recede
    colour, and on a theme whose ramp goes dark enough, close to 1.5."""
    pal = Palette(BUILTIN[theme])
    c = M.bg_contrast(pal)
    assert c[K.unlit_index(pal)] <= c[K.recede_index(pal)] + 1e-9
    if c.min() < 1.4:
        assert abs(c[K.unlit_index(pal)] - K._UNLIT_CONTRAST) < 0.3
