"""Each family arrives its own way, and a morph moves until it is over.

Every switch used to hand over in the same order: a blue-noise scatter behind
one left-to-right front. Between two bar modes and between a starfield and a
fluid it was the same gesture. Now the incoming picture enters the way its
family moves -- bars rise from the floor, particles burst out of the centre,
a trace is drawn across, a field ripples outward, a scene closes in from the
edges, rain falls -- and still dithered, so it is never a hard wipe.

The morph also used to go still a third of the way before it ended: the
widget eases progress and the travel eased it again inside an 80% window, so
the frames from about two thirds on were identical.
"""
from __future__ import annotations

import numpy as np
import pytest

import spektr_audio.modes as M
from spektr_audio import dissolve
from spektr_audio.render import BRAILLE_BASE

ROWS, COLS = 24, 80
OLD_GLYPH, NEW_GLYPH = ord("█"), ord("▓")


def _shaped_old(rows: slice = slice(None), cols: slice = slice(None)):
    """A block-glyph picture occupying only part of the frame, so a picture
    grown into its shape is visibly not the incoming one yet."""
    codes = np.full((ROWS, COLS), ord(" "), np.int32)
    codes[rows, cols] = OLD_GLYPH
    return codes, np.full((ROWS, COLS), 5, np.int32)


def _braille_new(seed: int):
    dots = np.random.default_rng(seed).integers(1, 256, size=(ROWS, COLS))
    return (BRAILLE_BASE + dots).astype(np.int32), np.full((ROWS, COLS), 40, np.int32)


def _block_pair():
    old = (np.full((ROWS, COLS), OLD_GLYPH, np.int32), np.full((ROWS, COLS), 5, np.int32))
    new = (np.full((ROWS, COLS), NEW_GLYPH, np.int32), np.full((ROWS, COLS), 40, np.int32))
    return old, new


def _arrived(entrance: str, progress: float, push: float = 0.0) -> np.ndarray:
    old, new = _block_pair()
    style = dissolve.Style(entrance=entrance)
    out = dissolve.blend(old, new, progress, gather=0.0, push=push, style=style)
    return out[0] == NEW_GLYPH


def _thirds(mask: np.ndarray, axis: int) -> tuple[float, float]:
    n = mask.shape[axis]
    lo = np.take(mask, range(n // 3), axis=axis).mean()
    hi = np.take(mask, range(n - n // 3, n), axis=axis).mean()
    return float(lo), float(hi)


def _rings(mask: np.ndarray) -> tuple[float, float]:
    y, x = np.indices(mask.shape)
    d = np.hypot((y - (ROWS - 1) / 2) * 2.0, x - (COLS - 1) / 2)
    d /= d.max()
    return float(mask[d < 0.3].mean()), float(mask[d > 0.7].mean())


MID = 0.55


def test_bars_rise_from_the_floor():
    top, bottom = _thirds(_arrived("rise", MID), axis=0)
    assert bottom > top + 0.3


def test_rain_falls_from_the_top():
    top, bottom = _thirds(_arrived("fall", MID), axis=0)
    assert top > bottom + 0.3


def test_a_trace_is_drawn_across():
    left, right = _thirds(_arrived("draw", MID), axis=1)
    assert left > right + 0.3


def test_particles_burst_out_of_the_centre():
    centre, edge = _rings(_arrived("burst", MID))
    assert centre > edge + 0.3


def test_a_scene_closes_in_from_the_edges():
    centre, edge = _rings(_arrived("dive", MID))
    assert edge > centre + 0.3


def test_a_field_ripples_outward():
    centre, edge = _rings(_arrived("ripple", MID))
    assert centre > edge + 0.2


@pytest.mark.parametrize("entrance", dissolve.ENTRANCE_NAMES)
def test_an_entrance_is_dithered_not_wiped(entrance):
    """A hard edge between old and new reads as a wipe from a slideshow. Along
    the front, old and new cells are mixed."""
    mask = _arrived(entrance, MID)
    assert 0.1 < mask.mean() < 0.9
    mixed_rows = sum(1 for r in mask if 0.05 < r.mean() < 0.95)
    mixed_cols = sum(1 for c in mask.T if 0.05 < c.mean() < 0.95)
    assert mixed_rows + mixed_cols > (ROWS + COLS) // 4


@pytest.mark.parametrize("entrance", dissolve.ENTRANCE_NAMES)
def test_every_entrance_starts_old_and_ends_new(entrance):
    assert not _arrived(entrance, 0.02).any()
    assert _arrived(entrance, 0.999).all()


def test_the_wild_family_clashes_in_from_both_sides():
    """Both side thirds arrive ahead of the middle, and the seam where the two
    fronts meet is not a straight line."""
    mask = _arrived("clash", MID)
    third = COLS // 3
    sides = (mask[:, :third].mean() + mask[:, -third:].mean()) / 2
    assert sides > mask[:, third:-third].mean() + 0.2
    order = dissolve._order(ROWS, COLS, "clash", 2.0)
    seam = order.argmax(axis=1)
    assert np.ptp(seam) >= 2, "the seam is a ruled line"


def test_a_beat_carries_the_front_on():
    assert _arrived("rise", MID, push=0.2).mean() > _arrived("rise", MID).mean()


def test_every_family_has_an_entrance():
    groups = {m.group for m in M.MODES if m.group != "off"}
    missing = groups - set(dissolve.ENTRANCES)
    assert not missing, f"no entrance for {sorted(missing)}"
    assert set(dissolve.ENTRANCES.values()) <= set(dissolve.ENTRANCE_NAMES)


def test_two_kinds_of_frame_get_the_entrance_too():
    """A bar mode into a braille mode cannot share one frame, so the incoming
    picture grows out of the old shape -- and snaps to its own form along
    the entrance, rather than everywhere at once."""
    old = _shaped_old(rows=slice(0, ROWS // 2))
    new = _braille_new(1)
    style = dissolve.Style(entrance="rise")
    out = dissolve.blend(old, new, MID, gather=0.0, style=style)
    settled = out[0] == new[0]
    top, bottom = _thirds(settled, axis=0)
    assert bottom > top + 0.2


def test_the_morph_is_still_moving_near_its_end():
    """Consecutive frames in the last third must differ: a morph that has
    finished before its clock has is a pause, not a morph."""
    old = _shaped_old(cols=slice(0, COLS // 3))
    new = _braille_new(2)
    style = dissolve.Style(entrance="burst")
    frames = [
        dissolve.blend(old, new, float(dissolve.ease(p)), style=style)[0]
        for p in (0.7, 0.8, 0.9)
    ]
    assert not np.array_equal(frames[0], frames[1])
    assert not np.array_equal(frames[1], frames[2])


# ── the morph the app draws: one clean front, nothing bent ───────────────────

CLEAN = dict(travel=False)


def _clean_arrived(entrance: str, progress: float) -> np.ndarray:
    old, new = _block_pair()
    out = dissolve.blend(old, new, progress, style=dissolve.Style(entrance=entrance, **CLEAN))
    return out[0] == NEW_GLYPH


@pytest.mark.parametrize("entrance", dissolve.ENTRANCE_NAMES)
def test_the_front_is_a_narrow_band_not_a_speckle(entrance):
    """What read as messy was two thirds of the frame mid-change at once. The
    band of mixed cells is now a fraction of the frame at any moment."""
    for p in (0.4, 0.55, 0.7):
        mask = _clean_arrived(entrance, p)
        y, x = np.indices(mask.shape)
        order = dissolve._order(ROWS, COLS, entrance, 2.0)
        # cells whose order is far behind or far ahead of the front are settled
        mixed = np.zeros_like(mask)
        for lo in np.linspace(0, 1, 21)[:-1]:
            band = (order >= lo) & (order < lo + 0.05)
            if band.any() and 0.05 < mask[band].mean() < 0.95:
                mixed |= band
        assert mixed.mean() < 0.3, (entrance, p, mixed.mean())


def test_the_clean_front_still_goes_the_family_s_way():
    top, bottom = _thirds(_clean_arrived("rise", MID), axis=0)
    assert bottom > top + 0.3
    centre, edge = _rings(_clean_arrived("burst", MID))
    assert centre > edge + 0.3


def _old_left(entrance: str, progress: float) -> float:
    old, new = _block_pair()
    out = dissolve.blend(old, new, progress, style=dissolve.Style(entrance=entrance, **CLEAN))
    return float((out[0] == OLD_GLYPH).mean())


@pytest.mark.parametrize("entrance", dissolve.ENTRANCE_NAMES)
def test_the_old_picture_does_not_linger_as_a_ghost(entrance):
    """Ahead of the front the old picture used to stand whole, still moving,
    until the front reached it -- for a burst that is the very end, and two
    complete modes on screen at once is what ghosting looks like. It thins
    away instead, and is gone before the morph is."""
    assert _old_left(entrance, 0.05) > 0.8          # it starts as itself
    assert _old_left(entrance, 0.5) < _old_left(entrance, 0.3)
    assert _old_left(entrance, dissolve.FADE_BY) == 0.0


def test_a_new_dot_is_drawn_in_the_new_picture_s_colour():
    old = _braille_new(5)
    new = _braille_new(6)
    new = (new[0], np.full((ROWS, COLS), 40, np.int32))
    for p in (0.3, 0.5, 0.7):
        out = dissolve.blend(old, new, p, style=dissolve.Style(entrance="burst", **CLEAN))
        dots_out = dissolve._braille_dots(out[0])
        dots_old = dissolve._braille_dots(old[0])
        # a cell whose lit dots are all new ones is coloured as the new picture
        only_new = (dissolve._dot_count(dots_out & ~dots_old) > 0) &             (dissolve._dot_count(dots_out & dots_old) == 0)
        assert (out[1][only_new] == 40).all()


def test_the_classic_morph_is_still_there():
    """The 0.5.5 morph, as a setting: pictures bent onto each other, the swap
    in the window it shipped with."""
    style = dissolve.Style(handover=dissolve.CLASSIC_HANDOVER)
    assert style.travel and style.entrance is None
    old, new = _block_pair()
    # Without the wavefront's head start, to read the window itself.
    windowed = dissolve.Style(handover=dissolve.CLASSIC_HANDOVER, wavefront=0.0)
    early = dissolve.blend(old, new, 0.28, style=windowed)
    assert not (early[0] == NEW_GLYPH).any()         # nothing swaps before 0.30
    assert (dissolve.blend(old, new, 0.95, style=style)[0] == NEW_GLYPH).all()


def test_the_setting_picks_the_morph():
    from spektr_audio.config import Settings
    from spektr_audio.widget import AudioVisualizer

    viz = AudioVisualizer(settings=Settings())
    frame = type("F", (), {"tempo_bpm": 0.0})()
    assert viz._morph_style(frame, False).travel is False
    assert viz.set_morph("classic") == "classic"
    assert viz.settings.morph == "classic"
    style = viz._morph_style(frame, False)
    assert style.travel and style.handover == dissolve.CLASSIC_HANDOVER
    assert viz.set_morph("nonsense") == "classic"
    assert Settings(morph="nonsense").clamp().morph == "clean"


def test_a_frame_with_a_background_keeps_it_under_old_glyphs():
    """Braille (no background of its own) into a half-block field: ahead of
    the front the old dots sit on the field's background, not on ramp 0."""
    old = _braille_new(3)
    codes = np.full((ROWS, COLS), ord("▀"), np.int32)
    new = (codes, np.full((ROWS, COLS), 30, np.int32), np.full((ROWS, COLS), 12, np.int32))
    out = dissolve.blend(old, new, MID, style=dissolve.Style(entrance="burst", **CLEAN))
    assert len(out) == 3
    assert (out[2] == 12).all()


def test_the_clean_morph_costs_a_fraction_of_the_bent_one():
    import time

    rows, cols = 100, 400
    rng = np.random.default_rng(4)
    a = ((BRAILLE_BASE + rng.integers(0, 256, (rows, cols))).astype(np.int32),
         np.full((rows, cols), 10, np.int32))
    b = ((BRAILLE_BASE + rng.integers(0, 256, (rows, cols))).astype(np.int32),
         np.full((rows, cols), 40, np.int32))

    def cost(**kw):
        style = dissolve.Style(entrance="burst", **kw)
        dissolve.blend(a, b, 0.5, style=style)
        t0 = time.perf_counter()
        for p in np.linspace(0.1, 0.9, 9):
            dissolve.blend(a, b, float(p), style=style)
        return time.perf_counter() - t0

    assert cost(travel=False) < cost(travel=True) * 0.5


# -- the clean morph on cells (2026-11-16) ------------------------------------

def _reveal_on_dots(old, new, progress, push, style):
    """The clean braille morph as it was written first, dot by dot: the reference."""
    from spektr_audio.render import pack_braille

    fade = float(dissolve.ease(min(1.0, progress / dissolve.FADE_BY)))
    dots_old = dissolve._braille_dots(old[0])
    dots_new = dissolve._braille_dots(new[0])
    rank = dissolve._rank(*dots_new.shape)
    arrived = rank < dissolve._arrival(progress, style, rank.shape, 1.0, push)
    kept = dots_old & (rank < np.float32(1.0 - fade))
    showing_new = arrived & dots_new
    showing_old = ~arrived & kept
    own = dissolve._dot_count(showing_new) >= dissolve._dot_count(showing_old)
    return pack_braille(showing_new | showing_old), np.where(own, new[1], old[1])


@pytest.mark.parametrize("entrance", [None, *dissolve.ENTRANCE_NAMES])
@pytest.mark.parametrize("shape", [(100, 380), (24, 80), (7, 13), (2, 3)])
def test_the_clean_morph_on_cells_is_the_same_picture_dot_for_dot(entrance, shape):
    """It mixes bytes per cell now, not dots: faster, and not one dot or colour may differ."""
    rng = np.random.default_rng(len(entrance or '') * 1000 + shape[1])
    rows, cols = shape

    def frame(fill):
        codes = (BRAILLE_BASE + ((rng.random((rows, cols, 8)) < fill) * (1 << np.arange(8))).sum(axis=2)).astype(np.int32)
        codes[rng.random((rows, cols)) < 0.1] = 32
        return codes, rng.integers(0, 16, (rows, cols)).astype(np.int32)

    old, new = frame(0.4), frame(0.15)
    for levels in (None, rng.random(48).astype(np.float32)):
        style = dissolve.Style(travel=False, entrance=entrance, levels=levels)
        for progress in (0.02, 0.2, 0.41, 0.5, 0.73, 0.97):
            push = float(rng.uniform(0.0, 0.3))
            got = dissolve.blend(old, new, progress, push=push, style=style)
            want = _reveal_on_dots(old, new, progress, push, style)
            assert got[0].dtype == want[0].dtype
            assert np.array_equal(got[0], want[0]) and np.array_equal(got[1], want[1]), (entrance, progress)


def test_the_clean_morph_at_double_detail_is_cheap():
    """Pixels draw at 380x100. The morph's own share of a frame there was 5.4 ms; it is about 1."""
    import time

    rng = np.random.default_rng(5)
    codes = lambda: (BRAILLE_BASE + rng.integers(0, 256, (100, 380))).astype(np.int32)  # noqa: E731
    old, new = (codes(), np.zeros((100, 380), np.int32)), (codes(), np.ones((100, 380), np.int32))
    style = dissolve.Style(travel=False, entrance="burst")
    ours, ref = [], []
    for i in range(12):
        p = 0.1 + 0.06 * i
        t0 = time.perf_counter()
        dissolve.blend(old, new, p, style=style)
        t1 = time.perf_counter()
        _reveal_on_dots(old, new, p, 0.0, style)
        ours.append(t1 - t0)
        ref.append(time.perf_counter() - t1)
    assert min(ours) < 0.5 * min(ref), (min(ours) * 1000, min(ref) * 1000)
