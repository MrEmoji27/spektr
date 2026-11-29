"""The motion profile setting, held to the things that would break it.

``motion`` is a display-feel switch wired through four layers that have to
agree: ``config`` owns the persisted name, ``motion`` owns the parameter
table those names map to, the widget applies them live, and the settings
panel offers them as stops. A name that exists on one side and not another
means either a row that saves a value the springs have never heard of or a
profile nobody can pick — so the first test here is that the two tables are
the same table.

The rest is the physics: ``spread`` may only ever raise a bar (it is a
maximum against a leak, not an average), a flat field must be a fixed point,
and the glide profile really must move differently from snappy — a big hit up
at once, a small one swelling, a fall that floats and then clears.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import config  # noqa: E402
from spektr_audio.app import Spektr  # noqa: E402
from spektr_audio.config import Settings  # noqa: E402
from spektr_audio.motion import (  # noqa: E402
    GLIDE_SPREAD_DECAY,
    PROFILES,
    Spring,
    spread,
)
from spektr_audio.widget import AudioVisualizer  # noqa: E402

DT = 1.0 / 60.0


def _viz(**settings) -> tuple[AudioVisualizer, Settings]:
    """A widget built the way the real app builds one, plus its settings."""
    app = Spektr(settings=Settings(**settings))
    return AudioVisualizer(settings=app.settings), app.settings


# ── the two tables are one ───────────────────────────────────────────────────

def test_config_choices_and_spring_profiles_are_the_same_set():
    """A choice the panel offers must be a profile the widget can tune to."""
    assert set(config.MOTION_CHOICES) == set(PROFILES)
    assert config.MOTION_DEFAULT in PROFILES


@pytest.mark.parametrize("name", config.MOTION_CHOICES)
def test_every_choice_survives_clamp(name):
    """Picking a stop, closing the panel, and finding it did not stick."""
    assert Settings(motion=name).clamp().motion == name


def test_an_unknown_profile_falls_back_rather_than_breaking():
    """A config written by another build carries no guarantees."""
    assert Settings(motion="junk").clamp().motion == config.MOTION_DEFAULT


# ── spread: cava's monstercat analogue ───────────────────────────────────────

def test_a_hot_band_leaks_to_its_neighbours_and_nowhere_lower():
    """Distance-d neighbours get decay^d; the peak itself is untouched."""
    out = spread(np.array([0.0, 0.0, 1.0, 0.0, 0.0]))
    assert out[2] == 1.0
    assert out[1] == pytest.approx(GLIDE_SPREAD_DECAY)
    assert out[3] == pytest.approx(GLIDE_SPREAD_DECAY)
    assert out[0] == pytest.approx(GLIDE_SPREAD_DECAY * GLIDE_SPREAD_DECAY)
    assert out[4] == pytest.approx(GLIDE_SPREAD_DECAY * GLIDE_SPREAD_DECAY)


def test_spread_can_only_raise_a_bar():
    """It is a maximum against a leak, not a blur — nothing may lose height."""
    rng = np.random.default_rng(7)
    values = rng.uniform(0.0, 1.0, 32)
    assert (spread(values) >= values - 1e-12).all()


def test_spread_leaves_a_flat_field_exactly_as_it_was():
    """A plateau is a fixed point: max(v, v·decay) is v."""
    values = np.full(16, 0.42)
    assert spread(values) == pytest.approx(values)


def test_spread_preserves_the_maximum():
    values = np.zeros(8)
    values[3] = 0.9
    assert spread(values).max() == pytest.approx(0.9)


# ── the profiles move differently ────────────────────────────────────────────

def _height_after(profile: str, hold: float, tail: float) -> float:
    spring = Spring(4, **PROFILES[profile])
    high = np.full(4, 1.0)
    zero = np.zeros(4)
    for _ in range(int(hold / DT)):
        spring.step(high, DT)
    for _ in range(int(tail / DT)):
        spring.step(zero, DT)
    return float(spring.x.mean())


def _kick(profile: str, fps: int = 60, release: float | None = None) -> np.ndarray:
    """One bar through an 80 ms burst and a second of nothing."""
    spring = Spring(1, **PROFILES[profile])
    on = round(0.08 * fps)
    levels = [1.0] * on + [0.0] * fps
    return np.array([float(spring.step(np.array([v]), 1.0 / fps, release=release)[0]) for v in levels])


@pytest.mark.parametrize("fps", [30, 60, 144])
def test_glide_pops_a_kick_at_once_and_to_nearly_full_height(fps):
    """The old glide showed .02 of a kick on its first frame and .47 at best."""
    y = _kick("glide", fps)
    assert y[0] > 0.15 or fps > 60
    assert y.max() >= 0.85


def test_glide_swells_a_small_rise():
    """The same time after a small step and a big one, the small one is less of the way there."""
    def share(step: float) -> float:
        spring = Spring(1, **PROFILES["glide"])
        for _ in range(3):
            spring.step(np.array([step]), DT)
        return float(spring.x[0]) / step

    assert share(0.05) < 0.4
    assert share(0.8) > 0.6


def test_glide_floats_longer_than_snappy_and_then_clears():
    assert _height_after("glide", 0.6, 0.3) > _height_after("snappy", 0.6, 0.3)
    assert _height_after("glide", 0.6, 0.7) < 0.1


@pytest.mark.parametrize("fps", [30, 144])
def test_glide_falls_in_the_same_time_whatever_the_frame_rate(fps):
    def half_ms(rate: int) -> float:
        y = _kick("glide", rate)
        top = int(y.argmax())
        return 1000.0 * int(np.argmax(y[top:] < 0.5 * y.max())) / rate

    assert half_ms(fps) == pytest.approx(half_ms(60), abs=40)


def test_a_short_beat_cuts_the_float_short():
    """react hands half a beat as ``release``: at 156 BPM the bar is down before the next kick."""
    beat = 60.0 / 156
    y = _kick("glide", release=0.5 * beat)
    assert y[round((0.08 + beat) * 60)] < 0.1
    assert _kick("glide")[round((0.08 + beat) * 60)] > y[round((0.08 + beat) * 60)]


def test_retuning_to_glide_starts_from_where_the_bars_are():
    spring = Spring(2, **PROFILES["snappy"])
    for _ in range(60):
        spring.step(np.array([0.8, 0.8]), DT)
    spring.retune(**PROFILES["glide"])
    assert spring.step(np.array([0.8, 0.8]), DT) == pytest.approx([0.8, 0.8], abs=0.01)

# ── live application through the widget ──────────────────────────────────────

def test_set_motion_retunes_the_live_springs():
    """Switching profiles changes the constants in place, not just the label."""
    viz, settings = _viz()
    assert viz._spring._fall_s is None
    settled = viz.set_motion("glide")
    assert settled == "glide"
    assert settings.motion == "glide"
    assert viz._motion == "glide"
    assert viz._spring._fall_s == PROFILES["glide"]["fall_s"]
    # Stereo follows the main spring — one personality at a time.
    assert viz._stereo_l._fall_s == viz._spring._fall_s


def test_set_motion_rejects_unknown_names_without_touching_anything():
    viz, settings = _viz()
    wa = viz._spring._wa
    assert viz.set_motion("nope") == viz._motion
    assert settings.motion != "nope"
    assert viz._spring._wa == wa


def test_a_saved_profile_is_built_in_at_construction():
    viz, settings = _viz(motion="glide")
    assert viz._motion == "glide"
    assert viz._spring._fall_s == PROFILES["glide"]["fall_s"]


# ── the panel binding ────────────────────────────────────────────────────────

def test_the_panel_offers_motion_and_reads_it_back():
    """The row exists, lists every profile, and shows the current one."""
    app = Spektr(settings=Settings())
    viz = AudioVisualizer(settings=app.settings)
    rows, values = app._settings_rows(viz, app.settings)
    by_key = {r.key: r for r in rows}
    assert "motion" in by_key
    row = by_key["motion"]
    assert len(row.choices) == len(config.MOTION_CHOICES)
    assert values["motion"] == Settings().motion


def test_the_panel_row_applies_through_the_widget():
    """Stepping the row lands in settings AND in the moving parts."""
    app = Spektr(settings=Settings())
    viz = AudioVisualizer(settings=app.settings)
    rows, values = app._settings_rows(viz, app.settings)
    row = next(r for r in rows if r.key == "motion")
    row.apply(row.choices[-1])
    assert app.settings.motion == row.choices[-1]
    assert viz._spring._fall_s == PROFILES[row.choices[-1]].get("fall_s")



# ── glide through the widget ─────────────────────────────────────────────────

def test_glide_on_the_widget_needs_no_accent_to_show_a_hit(monkeypatch):
    """A big hit gets up at once, accented or not: the old glide waited for the accent."""
    import time

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import reactivity as R

    from spektr_audio.analysis import Frame

    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    viz = R._widget(now)
    viz.analyser = R._Analyser()
    viz.set_motion("glide")
    for level, ticks in ((0.05, 40), (0.9, 4)):
        bands = np.full(32, level)
        for _ in range(ticks):
            now[0] += 1 / 60
            viz.analyser.frame = Frame(bands=bands, bands_l=bands, bands_r=bands)
            viz._tick()
    assert float(viz._spring.x.mean()) >= 0.6
