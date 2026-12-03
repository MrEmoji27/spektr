"""Eco mode: what it does, when it switches itself on, and what it leaves alone."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import config  # noqa: E402
from spektr_audio.ui.app import Spektr  # noqa: E402
from spektr_audio.ui.widget import AudioVisualizer  # noqa: E402


def _viz(**settings) -> AudioVisualizer:
    app = Spektr(settings=config.Settings(**settings))
    return AudioVisualizer(settings=app.settings)


def test_eco_is_automatic_unless_told_otherwise():
    viz = _viz()
    assert viz.settings.eco == "auto"
    assert viz.eco_active() is False        # and at full quality until the machine says otherwise


@pytest.mark.parametrize("choice, active", [("on", True), ("off", False), ("auto", False)])
def test_an_explicit_choice_is_obeyed(choice, active):
    assert _viz(eco=choice).eco_active() is active


def test_eco_holds_the_band_count_down():
    viz = _viz(eco="on", fps=60, bands=32)
    viz._apply_eco()
    assert viz.settings.bands <= config.ECO_BANDS


def test_leaving_eco_restores_the_band_count_the_user_chose():
    viz = _viz(eco="on", fps=60, bands=32)
    viz._apply_eco()
    viz.settings.eco = "off"
    viz._apply_eco()
    assert viz.settings.bands == 32


def test_shuffle_only_skips_modes_measured_over_the_budget():
    viz = _viz(eco="on")
    viz._target_fps = 60
    viz._mode_ms["Maelstrom"] = 40.0        # far over a 16.7 ms budget
    viz._mode_ms["Bars"] = 1.0
    assert viz.affordable("Bars") is True
    assert viz.affordable("Maelstrom") is False
    # a mode nobody has drawn yet is not excluded on a guess
    assert viz.affordable("Flame") is True


# ── morph between modes ──────────────────────────────────────────────────────


def test_modes_in_one_family_are_recognised():
    viz = _viz()
    assert viz._same_family("Bars", "Bricks") is True        # both spectrum
    assert viz._same_family("Bars", "Maelstrom") is False
    assert viz._same_family("Bars", "Not A Mode") is False


def test_a_family_switch_keeps_the_outgoing_mode_drawing():
    """Its bars must go on bouncing while they become the new shape."""
    viz = _viz()
    viz._target_fps = viz._fps = 60
    viz.mode_name = "Bricks"
    viz._mode_ms.update({"Bars": 1.0, "Bricks": 1.0})
    viz._frozen_old = ("frozen",)
    drawn = []
    viz._render_mode = lambda name, *a: drawn.append(name) or ("live",)
    assert viz._outgoing("Bars", None, 80, 24, 0) == ("live",)
    assert drawn == ["Bars"]


def test_an_expensive_switch_across_families_holds_the_last_frame():
    import numpy as np

    viz = _viz()
    viz._target_fps = viz._fps = 60
    viz.mode_name = "Maelstrom"
    viz._mode_ms.update({"Maelstrom": 30.0, "Chladni Extreme (o)": 20.0})
    frozen = (np.zeros((24, 80), dtype=np.int32), np.zeros((24, 80), dtype=np.int32))
    viz._frozen_old = frozen
    viz._render_mode = lambda *a: pytest.fail("should not re-render an expensive pair")
    assert viz._outgoing("Chladni Extreme (o)", None, 80, 24, 0) is frozen


def _pic(v=0):
    import numpy as np

    return (np.full((24, 80), v, dtype=np.int32), np.zeros((24, 80), dtype=np.int32))


def test_a_heavy_pair_draws_the_outgoing_mode_every_other_frame():
    """2026-11-16: a tick longer than the timer's interval loses the next slot, so a 26 ms morph
    frame was a 46 ms gap. Over half a frame for the pair: the old picture is drawn at half rate."""
    viz = _viz()
    viz._target_fps = viz._fps = 60                      # a frame is 16.7 ms
    viz.mode_name = "Bricks"
    viz._mode_ms.update({"Bars": 6.0, "Bricks": 6.0})    # 12 ms: fits, but over half
    drawn = []
    viz._render_mode = lambda name, *a: drawn.append(name) or _pic(len(drawn))
    shown = [int(viz._outgoing("Bars", None, 80, 24, 0)[0][0, 0]) for _ in range(6)]
    assert shown == [1, 1, 2, 2, 3, 3] and len(drawn) == 3
    viz._mode_ms.update({"Bars": 3.0, "Bricks": 3.0})    # a light pair: every frame, as before
    drawn.clear()
    for _ in range(4):
        viz._outgoing("Bars", None, 80, 24, 0)
    assert len(drawn) == 4


def test_the_outgoing_mode_is_not_drawn_once_the_morph_has_let_go_of_it():
    viz = _viz()
    viz._target_fps = viz._fps = 60
    viz.mode_name = "Bricks"
    viz._mode_ms.update({"Bars": 1.0, "Bricks": 1.0})
    drawn = []
    viz._render_mode = lambda name, *a: drawn.append(name) or _pic(len(drawn))
    first = viz._outgoing("Bars", None, 80, 24, 0, spent=True)
    assert len(drawn) == 1, "nothing to hand back yet: it is drawn"
    assert viz._outgoing("Bars", None, 80, 24, 0, spent=True) is first and len(drawn) == 1
    viz._outgoing("Bars", None, 100, 30, 0, spent=True)
    assert len(drawn) == 2, "another size: the kept picture is no use"


def test_a_clean_morph_does_not_use_the_old_picture_past_fade_by():
    """What `spent` rests on: from FADE_BY on, the old picture changes nothing in a clean morph."""
    import numpy as np

    from spektr_audio import dissolve
    from spektr_audio.render import BRAILLE_BASE

    rng = np.random.default_rng(2)
    new = ((BRAILLE_BASE + rng.integers(0, 256, (24, 80))).astype(np.int32), rng.integers(0, 16, (24, 80)).astype(np.int32))
    olds = [((BRAILLE_BASE + rng.integers(0, 256, (24, 80))).astype(np.int32), rng.integers(0, 16, (24, 80)).astype(np.int32))
            for _ in range(2)]
    for entrance in (None, *dissolve.ENTRANCE_NAMES):
        style = dissolve.Style(travel=False, entrance=entrance)
        for p in (dissolve.FADE_BY, 0.8, 0.95):
            a, b = (dissolve.blend(old, new, p, style=style) for old in olds)
            assert all(np.array_equal(x, y) for x, y in zip(a, b)), (entrance, p)


# ── eco: auto ────────────────────────────────────────────────────────────────

from spektr_audio.platform import power as power_probe  # noqa: E402
from spektr_audio.ui import governor as gov  # noqa: E402


def test_auto_is_active_only_while_the_governor_has_eased_off():
    viz = _viz(eco="auto")
    for level, active in ((gov.FULL, False), (gov.EASY, False), (gov.ECO, True), (gov.MINIMAL, True)):
        viz._gov.level = level
        assert viz.eco_active() is active


def _stub_timer(viz):
    """These widgets are not mounted, so there is no timer to re-pace: record the rate instead."""
    viz._retime = lambda fps, **kw: setattr(viz, "_fps", viz._resolve_fps(fps))


def test_a_governor_level_becomes_a_frame_rate_ceiling():
    viz = _viz(eco="auto", fps=60)
    _stub_timer(viz)
    viz._target_fps = viz._fps = 60
    viz._gov.level = gov.ECO
    viz._apply_governor(gov.FULL)
    assert viz._target_fps == 30 and viz._fps <= 30
    viz._gov.level = gov.FULL
    viz._apply_governor(gov.ECO)
    assert viz._target_fps == 60          # the ceiling is back; the frame rate climbs to it as frames allow


def test_the_ceiling_never_goes_above_what_the_user_asked_for():
    viz = _viz(eco="auto", fps=24)
    _stub_timer(viz)
    viz._gov.level = gov.EASY
    viz._apply_governor(gov.FULL)
    assert viz._target_fps == 24


def test_the_battery_makes_auto_ease_off_on_the_next_look(monkeypatch):
    viz = _viz(eco="auto", fps=60)
    _stub_timer(viz)
    viz._target_fps = viz._fps = 60
    monkeypatch.setattr(power_probe, "power", lambda: power_probe.Power(True, 60))
    monkeypatch.setattr(viz._load, "sample", lambda: 0.2)
    viz._gov_at = 0.0
    viz._govern(10.0)
    assert viz._gov.level == gov.ECO and viz._target_fps == 30


def test_it_does_not_look_again_before_its_time(monkeypatch):
    viz = _viz(eco="auto")
    seen = []
    monkeypatch.setattr(viz._gov, "update", lambda now, reading: seen.append(reading) or False)
    monkeypatch.setattr(power_probe, "power", lambda: power_probe.Power())
    viz._gov_at = 100.0
    viz._govern(100.5)
    assert not seen
    viz._govern(102.5)
    assert len(seen) == 1


def test_a_slow_frame_build_is_reported_as_late(monkeypatch):
    viz = _viz(eco="auto")
    viz._fps = 60
    viz._build_ms = 20.0                  # over half the 16.7 ms budget
    seen = []
    monkeypatch.setattr(viz._gov, "update", lambda now, reading: seen.append(reading) or False)
    monkeypatch.setattr(power_probe, "power", lambda: power_probe.Power())
    viz._gov_at = 0.0
    viz._govern(5.0)
    assert seen[0].late is True


def test_switching_auto_off_puts_the_frame_rate_back():
    viz = _viz(eco="auto", fps=60)
    viz._gov.level = gov.MINIMAL
    viz._target_fps = 20
    viz.settings.eco = "off"
    viz._apply_eco()
    assert viz._gov.level == gov.FULL and viz._target_fps == 60


def test_on_and_off_leave_the_governor_alone(monkeypatch):
    for choice in ("on", "off"):
        viz = _viz(eco=choice)
        called = []
        monkeypatch.setattr(viz, "_govern", lambda now: called.append(now))
        assert viz.settings.eco != "auto" and not called


def test_the_settings_row_says_what_auto_is_doing():
    viz = _viz(eco="auto")
    assert viz.eco_label() == "auto (full quality)"
    viz._gov.level = gov.ECO
    viz._gov.reason = "running on battery"
    assert viz.eco_label() == "auto (eco)"
    assert "running on battery" in viz.eco_status()
    assert _viz(eco="on").eco_label() == "on" and _viz(eco="off").eco_label() == "off"
    assert "30 fps" in _viz(eco="on").eco_status()


# ── the setting on disk ──────────────────────────────────────────────────────

import json  # noqa: E402


def _saved(tmp_path, **values):
    (tmp_path / "config.json").write_text(json.dumps(values), encoding="utf-8")
    return config.load(config_dir=tmp_path)


def test_an_old_saved_off_was_only_the_old_default_so_it_becomes_auto(tmp_path):
    assert _saved(tmp_path, mode="Bars", eco="off").eco == "auto"


def test_a_saved_off_from_after_the_change_is_a_real_choice(tmp_path):
    assert _saved(tmp_path, eco="off", eco_version=1).eco == "off"


def test_a_saved_on_is_always_a_choice(tmp_path):
    assert _saved(tmp_path, eco="on").eco == "on"
    assert _saved(tmp_path, eco="on", eco_version=1).eco == "on"


def test_junk_becomes_auto_and_the_version_is_written_back(tmp_path):
    settings = _saved(tmp_path, eco="sometimes", eco_version=1)
    assert settings.eco == "auto" and settings.eco_version == config.ECO_VERSION
    config.save(settings, config_dir=tmp_path)
    assert json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))["eco_version"] == 1


def test_a_fresh_install_is_auto():
    assert config.Settings().eco == "auto"


# ── the ceiling must survive idling and a hand-set frame rate ───────────────

from types import SimpleNamespace  # noqa: E402


def test_coming_out_of_idle_respects_the_governors_ceiling():
    """Idle remembers the rate it left; if the ceiling fell meanwhile, it must not go back to it."""
    viz = _viz(eco="auto", fps=60)
    seen = []
    viz._retime = lambda fps, **kw: seen.append(fps)
    viz._idle_from, viz._target_fps = 60, 30
    viz._pace_idle(SimpleNamespace(silent=False), 10.0)
    assert seen == [30]


def test_a_ceiling_that_falls_while_idle_is_remembered():
    viz = _viz(eco="auto", fps=60)
    viz._retime = lambda fps, **kw: None
    viz._idle_from = 60
    viz._gov.level = gov.ECO
    viz._apply_governor(gov.FULL)
    assert viz._idle_from == 30


def test_a_frame_rate_chosen_by_hand_is_still_capped_by_auto():
    viz = _viz(eco="auto", fps=60)
    viz.set_interval = lambda *a, **k: object()
    viz._gov.level = gov.ECO
    viz._retime(120, requested=True)
    assert viz._target_fps == 30 and viz._fps == 30
    assert viz.settings.fps == 120        # what the user asked for is kept, as the ceiling to return to


def test_a_hand_set_frame_rate_is_obeyed_when_eco_is_off():
    viz = _viz(eco="off", fps=60)
    viz.set_interval = lambda *a, **k: object()
    viz._retime(120, requested=True)
    assert viz._target_fps == 120 and viz._fps == 120


# ── eco "on" must hold, survive a restart, and never eat the saved bar count ─

import asyncio  # noqa: E402


def test_eco_on_caps_a_hand_set_frame_rate_too():
    viz = _viz(eco="on", fps=60)
    viz.set_interval = lambda *a, **k: object()
    viz._retime(120, requested=True)
    assert viz._target_fps == config.ECO_FPS and viz._fps == config.ECO_FPS


def test_eco_on_lowers_the_ceiling_so_the_speed_up_ramp_cannot_undo_it():
    viz = _viz(eco="on", fps=60)
    viz._target_fps = viz._fps = 60
    viz._retime = lambda fps, **kw: setattr(viz, "_fps", viz._resolve_fps(fps))
    viz._apply_eco()
    assert viz._target_fps == config.ECO_FPS


def test_a_saved_eco_on_is_in_force_right_after_start(tmp_path):
    async def run():
        from spektr_audio.app import Spektr as App

        app = App(settings=config.Settings(eco="on", fps=60, bands=32, startup_check=False),
                  config_dir=tmp_path)
        app.notify = lambda *a, **k: None
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(1.0)
            viz = app.viz
            return viz._fps, viz._target_fps, viz.settings.bands

    fps, ceiling, bands = asyncio.run(run())
    assert fps == config.ECO_FPS and ceiling == config.ECO_FPS
    assert bands <= config.ECO_BANDS


def test_eco_never_eats_the_bar_count_you_saved(tmp_path):
    async def run():
        from spektr_audio.app import Spektr as App

        app = App(settings=config.Settings(eco="on", fps=60, bands=32, startup_check=False),
                  config_dir=tmp_path)
        app.notify = lambda *a, **k: None
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.8)
            assert app.viz.settings.bands <= config.ECO_BANDS      # eco really is in force
            app._save_settings()
            mid = config.load(config_dir=tmp_path).bands
        return mid, config.load(config_dir=tmp_path).bands          # and again after the app closed

    mid, after = asyncio.run(run())
    assert mid == 32 and after == 32


def test_switching_eco_off_gives_back_the_bars_after_a_restart(tmp_path):
    async def run():
        from spektr_audio.app import Spektr as App

        app = App(settings=config.Settings(eco="on", bands=32, startup_check=False), config_dir=tmp_path)
        app.notify = lambda *a, **k: None
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.6)
            app._set_eco("off")
            await pilot.pause(0.4)
            return app.viz.settings.bands

    assert asyncio.run(run()) == 32


def test_a_bar_count_chosen_by_hand_under_eco_is_the_one_that_is_saved(tmp_path):
    viz = _viz(eco="on", fps=60, bands=32)
    viz._apply_eco()
    assert viz.settings.bands == config.ECO_BANDS
    viz.set_bands(24)                                   # the user picks 24 in settings
    config.save(viz.settings, config_dir=tmp_path)
    assert config.load(config_dir=tmp_path).bands == 24
    viz.settings.eco = "off"
    viz._apply_eco()
    assert viz.settings.bands == 24                     # and turning eco off does not undo it


def test_the_file_keeps_what_the_user_chose_while_eco_has_cut_the_bars(tmp_path):
    viz = _viz(eco="on", fps=60, bands=32)
    viz._apply_eco()
    config.save(viz.settings, config_dir=tmp_path)
    assert config.load(config_dir=tmp_path).bands == 32
    assert viz.settings.bands == config.ECO_BANDS       # the running program is still in eco


def test_the_first_morph_frame_shows_the_old_modes_last_picture():
    """2026-11-17: the switch's first frame drew both modes, the new one for the first time. The
    old one's last picture is on hand: that frame draws the new mode only."""
    viz = _viz()
    viz._target_fps = viz._fps = 60
    viz.mode_name = "Bars"
    viz._last_frame, viz._last_frame_mode = _pic(7), "Bars"
    viz._start_morph("Bars", quick=False)
    viz.mode_name = "Bricks"
    viz._mode_ms.update({"Bars": 1.0, "Bricks": 1.0})     # light: drawn live every frame after
    drawn = []
    viz._render_mode = lambda name, *a: drawn.append(name) or _pic(len(drawn))
    assert int(viz._outgoing("Bars", None, 80, 24, 0)[0][0, 0]) == 7 and not drawn
    viz._outgoing("Bars", None, 80, 24, 0)
    assert drawn == ["Bars"]


def test_an_outgoing_mode_never_drawn_at_the_morphs_size_is_warmed_not_drawn_cold():
    """Dots into text under pixels: the morph runs at the plain size, where the old dots mode has
    never drawn. Its first frame there was a cold one; its last picture, resampled, stands in
    while the warmer pays for it."""
    import numpy as np

    viz = _viz()
    viz._target_fps = viz._fps = 60
    viz.mode_name = "Bricks"
    big = (np.arange(48 * 160, dtype=np.int32).reshape(48, 160), np.zeros((48, 160), np.int32))
    viz._frozen_old = big
    viz._mode_state["Bars"] = {}
    asked = []
    viz._warmer.stop()
    viz._warmer.request = lambda name, state, w, h, *a: asked.append((name, w, h))
    viz._render_mode = lambda *a: pytest.fail("drawn cold")
    out = viz._outgoing("Bars", None, 80, 24, 0)
    assert out[0].shape == (24, 80) and out[0][1, 1] == big[0][2, 2]
    assert asked == [("Bars", 80, 24)]
    viz._drawn.add(("Bars", 24, 80))                      # the warm frame is done
    viz._render_mode = lambda name, *a: _pic(3)
    assert int(viz._outgoing("Bars", None, 80, 24, 0)[0][0, 0]) == 3


def test_under_pixels_the_pacer_judges_a_build_against_the_picture_rate_not_the_tick():
    """Pixels go out at most SIXEL_FPS a second. Judged against half a 144 fps tick (3.5 ms), a
    12 ms pixel build cut the rate to about 48, and pixels then went out every other tick, 24 a
    second (2026-11-17, live)."""
    from spektr_audio.ui import widget as W

    viz = _viz()
    viz._sixel_up = True
    assert viz._pace_budget(144) == pytest.approx(500.0 / W.SIXEL_FPS)
    viz._sixel_up = False
    assert viz._pace_budget(144) == pytest.approx(1000.0 / 144 / 2)


def _paced(viz, build_ms, fps, target=144):
    viz._fps, viz._target_fps, viz._idle_from, viz._build_ms = fps, target, None, build_ms
    seen = []
    viz._retime = lambda f, **k: seen.append(f)
    viz._pace()
    return seen


def test_the_pacer_climbs_back_once_a_frame_fits_the_next_step():
    """It used to climb only under 35% of the budget: once down, a mode that fit stayed slow."""
    viz = _viz()
    viz._sixel_up = False
    assert _paced(viz, 5.0, 60) == [66]            # 5 ms fits 80% of half a 66 fps frame
    assert _paced(viz, 7.0, 60) == []              # fits 60, not 66: stays
    assert _paced(viz, 9.0, 60) == [54]            # over half a 60 fps frame: down
    viz._sixel_up = True
    assert _paced(viz, 12.0, 144) == [], "a 12 ms pixel build fits the picture rate"
    assert _paced(viz, 9.0, 120) == [126]


def test_a_held_mode_gets_more_pictures_when_they_fit_and_a_switch_takes_them_back():
    """Live: the terminal took 90 pictures a second without falling behind; our draw was the
    limit. So light modes climb toward SIXEL_FPS_HELD once held, heavy ones stay put, and a
    switch drops to SIXEL_FPS so the morph has the time (2026-11-17)."""
    from spektr_audio.ui import widget as W

    viz = _viz()
    viz.set_mode("Wave")
    viz._sixel_up = True
    viz._held_from -= W.SIXEL_HOLD_S
    assert _paced(viz, 4.0, 144) == [] and viz._pic_fps == W.SIXEL_FPS + 6, "ticks untouched, pictures up"
    for _ in range(10):
        _paced(viz, 4.0, 144)
    assert viz._pic_fps == W.SIXEL_FPS_HELD
    assert viz._pace_budget(144) == pytest.approx(500.0 / W.SIXEL_FPS_HELD)
    assert _paced(viz, 9.0, 144) == [] and viz._pic_fps == W.SIXEL_FPS_HELD - 6, "pictures down before ticks"
    viz._pic_fps = W.SIXEL_FPS
    assert _paced(viz, 14.0, 144) == [] and viz._pic_fps == W.SIXEL_FPS, "a heavy mode stays at the floor"
    assert _paced(viz, 18.0, 144) == [W.SIXEL_FPS], "at the floor and still over: ticks to the floor at once"

    viz._pic_fps = W.SIXEL_FPS_HELD
    viz.set_mode("Bars")
    assert viz._pic_fps == W.SIXEL_FPS
    _paced(viz, 4.0, 144)
    assert viz._pic_fps == W.SIXEL_FPS, "not held long enough yet"
    viz._held_from -= W.SIXEL_HOLD_S
    viz._dissolve_from = "Wave"
    _paced(viz, 4.0, 144)
    assert viz._pic_fps == W.SIXEL_FPS, "not while a morph runs"


def _pictures_in_three_seconds(viz, ticks, pics, late=0.0):
    viz._fps, viz._pic_fps, viz._sixel_t = ticks, pics, -1.0
    sent = []
    for k in range(ticks * 5):
        t = k / ticks + (late if k % 7 == 3 else 0.0)
        if not viz._pic_early(t):
            viz._pic_sent(t)
            sent.append(t)
    return [s for s in sent if 1.0 <= s < 4.0]


def test_pictures_keep_a_schedule_so_the_cap_is_the_rate():
    """Timed from the end of the last draw, a cap of 60 at 144 ticks came out at 48 live: each
    picture waited for the third tick. On a schedule, the cap is the rate (2026-11-17)."""
    viz = _viz()
    assert len(_pictures_in_three_seconds(viz, 144, 60)) == 180
    assert len(_pictures_in_three_seconds(viz, 144, 30)) == 90
    assert len(_pictures_in_three_seconds(viz, 120, 60)) == 180
    assert abs(len(_pictures_in_three_seconds(viz, 144, 60, late=0.004)) - 180) <= 1, "a late tick does not lose a slot"
    assert len(_pictures_in_three_seconds(viz, 30, 60)) == 90, "never more than one a tick"
    viz._sixel_t = 5.0
    viz._pic_sent(9.0)
    assert viz._sixel_t == 9.0, "fell off the schedule: a new one from now, no burst to catch up"


def test_a_morph_frame_is_not_folded_into_the_pacers_average():
    import time as _t

    viz = _viz()
    viz._build_ms = 5.0
    viz._dissolve_from = "Bars"
    viz._note_build(_t.perf_counter() - 0.030)
    assert viz._build_ms == 5.0
    viz._dissolve_from = None
    viz._note_build(_t.perf_counter() - 0.030)
    assert viz._build_ms > 5.0


def _ticking(monkeypatch, sixel_up: bool, cost_ms: float) -> list:
    """A widget on the direct path with a mode costing ``cost_ms``: which ticks paint."""
    import numpy as np

    from spektr_audio.analysis import Frame

    class _Stub:
        frame = Frame(bands=np.full(32, 0.5), bands_l=np.full(32, 0.5), bands_r=np.full(32, 0.5), silent=False)

    viz = _viz(eco="off")
    viz.analyser = _Stub()
    viz._fps = viz._target_fps = 30
    viz._sixel_up = sixel_up
    viz._mode_ms[viz.mode_name] = cost_ms
    painted = []
    monkeypatch.setattr(viz, "_painting_directly", lambda: True)
    monkeypatch.setattr(viz, "_under_splash", lambda: False)
    monkeypatch.setattr(viz, "_paint", lambda: painted.append(viz._frame))
    monkeypatch.setattr(viz, "_pace", lambda: None)
    monkeypatch.setattr(viz, "_pace_idle", lambda *a: None)
    for _ in range(10):
        viz._tick()
    return painted


def test_a_slow_mode_under_pixels_is_not_halved_again(monkeypatch):
    """A mode over SLOW_MODE_MS paints every other tick on text. Under pixels the picture schedule
    rations paints already: halved on top, the fine scenes gave 15 pictures a second at 30 ticks
    with the main thread two thirds idle (2026-12-03, live, 190x50 sixel)."""
    from spektr_audio.ui import widget as W

    slow = W.SLOW_MODE_MS + 5
    assert len(_ticking(monkeypatch, False, slow)) == 5, "text: every other tick"
    assert len(_ticking(monkeypatch, True, slow)) == 10, "pixels: every tick, the schedule decides"


def test_a_switch_under_pixels_starts_the_ticks_again_from_the_target():
    """The pacer drops a slow pixel mode's ticks to the floor at once; the next mode must not then
    climb back six at a time, a step every 45 slow ticks."""
    viz = _viz()
    viz.set_mode("Bars")
    seen = []
    viz._timer = object()
    viz._retime = lambda f, **k: seen.append(f)
    viz._fps, viz._target_fps = 30, 144
    viz._sixel_up = True
    viz.set_mode("Scatter")
    assert seen == [144]
    seen.clear()
    viz._sixel_up = False
    viz.set_mode("Wave")
    assert seen == [], "text: the pacer's own climb, as before"
