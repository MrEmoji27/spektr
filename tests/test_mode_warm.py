"""A mode's first frame is paid for before it is on screen.

Import is cheap. What is not is the first frame: a mode builds its geometry,
look-up tables and grids into scratch the first time it draws at a size, and
for the heaviest that is 20 to 35 ms at 200x50 against a 16.7 ms frame --
landing on exactly the frame a morph starts, which is where a stutter shows
most. The warmer runs that first frame on a background thread for the modes
the window says are likely next, so the switch finds its scratch already
built.
"""
from __future__ import annotations

import threading
import time

import numpy as np

import spektr_audio.modes as M
from spektr_audio.config import Settings
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.ui.warm import ModeWarmer, warm_ctx
from spektr_audio.widget import AudioVisualizer

W, H = 200, 50
PAL = Palette(BUILTIN["gruvbox"])


def _first_frame_ms(name: str, state: dict) -> float:
    ctx = warm_ctx(W, H, PAL, state)
    t0 = time.perf_counter()
    M.get(name).fn(ctx)
    return (time.perf_counter() - t0) * 1000.0


def test_a_warmed_mode_draws_its_first_frame_at_its_steady_cost():
    cold = _first_frame_ms("Valentine", {})
    warmer = ModeWarmer(settle=0.0)
    state: dict = {}
    warmer.request("Valentine", state, W, H, PAL)
    assert warmer.wait("Valentine", timeout=10.0)
    warm = _first_frame_ms("Valentine", state)
    assert warm < cold * 0.5, (cold, warm)
    warmer.stop()


def test_the_warmer_works_off_the_calling_thread():
    seen = []

    def spy(ctx):
        seen.append(threading.current_thread())
        return M.empty(ctx.w, ctx.h)

    M.mode("Warm Spy", group="test")(spy)
    warmer = ModeWarmer(settle=0.0)
    try:
        warmer.request("Warm Spy", {}, W, H, PAL)
        assert warmer.wait("Warm Spy", timeout=10.0)
    finally:
        m = M.get("Warm Spy")
        M.MODES.remove(m)
        M._BY_NAME.pop("Warm Spy", None)
        warmer.stop()
    assert seen and all(t is not threading.main_thread() for t in seen)


def test_a_mode_that_fails_to_warm_is_left_for_the_render_path():
    """The render path owns failures: it quarantines, it reports. A warm-up
    that raised must not take the app down or mark the mode as ready."""
    warmer = ModeWarmer(settle=0.0)
    state: dict = {}

    def boom(ctx):
        raise RuntimeError("nope")

    M.mode("Warm Boom", group="test")(boom)
    try:
        warmer.request("Warm Boom", state, W, H, PAL)
        assert warmer.wait("Warm Boom", timeout=10.0)
    finally:
        m = M.get("Warm Boom")
        M.MODES.remove(m)
        M._BY_NAME.pop("Warm Boom", None)
        warmer.stop()


def test_the_warm_up_does_not_touch_what_the_mode_will_draw():
    """A warmed mode's first real frame must be the frame it would have drawn
    cold: the warm-up builds scratch, it does not advance the animation."""
    cold_state: dict = {}
    warm_state: dict = {}
    warmer = ModeWarmer(settle=0.0)
    warmer.request("Bars", warm_state, W, H, PAL)
    assert warmer.wait("Bars", timeout=10.0)
    warmer.stop()
    a = M.get("Bars").fn(warm_ctx(W, H, PAL, cold_state, level=0.5))
    b = M.get("Bars").fn(warm_ctx(W, H, PAL, warm_state, level=0.5))
    for x, y in zip(a, b):
        assert np.array_equal(x, y)


def test_the_widget_warms_what_its_window_holds():
    viz = AudioVisualizer(settings=Settings())
    viz.set_mode("Wave")
    viz.expect("Valentine")
    viz._warm_window(W, H)
    assert viz._warmer.wait("Valentine", timeout=10.0)
    assert viz._mode_state["Valentine"], "Valentine's scratch was not built"
    viz._warmer.stop()


def test_rendering_a_mode_mid_warm_waits_rather_than_racing():
    """Two threads inside one mode's scratch at once is corruption. The render
    path waits for a warm-up of the mode it is about to draw."""
    viz = AudioVisualizer(settings=Settings())
    gate = threading.Event()
    started = threading.Event()
    original = M.get("Bars").fn

    import dataclasses

    def slow(ctx):
        started.set()
        gate.wait(5.0)
        return original(ctx)

    m = M.get("Bars")
    spy = dataclasses.replace(m, fn=slow)
    idx = M.MODES.index(m)
    M.MODES[idx] = spy
    M._BY_NAME["Bars"] = spy
    try:
        viz._warmer.request("Bars", viz._mode_state["Bars"], W, H, viz.palette)
        assert started.wait(5.0)
        threading.Timer(0.2, gate.set).start()
        t0 = time.perf_counter()
        viz._warmer.wait("Bars", timeout=10.0)
        assert time.perf_counter() - t0 >= 0.1
        assert not viz._warmer.busy("Bars")
    finally:
        M.MODES[idx] = m
        M._BY_NAME["Bars"] = m
        viz._warmer.stop()


def test_the_morph_mask_is_built_before_the_first_morph():
    """It takes a sixth of a second, and it used to be built on the first
    frame of the first morph of a session."""
    ran = []
    warmer = ModeWarmer(settle=0.0)
    done = threading.Event()
    warmer.prime(lambda: (ran.append(threading.current_thread()), done.set()))
    assert done.wait(5.0)
    warmer.stop()
    assert ran and ran[0] is not threading.main_thread()


def test_with_pixels_the_next_mode_is_warmed_at_double_detail():
    """Pixels draw a mode at twice the columns and rows. Warmed at the plain size, its first frame
    on screen built everything again: 111 ms on the frame a morph starts (2026-11-16)."""
    asked = []
    viz = AudioVisualizer(settings=Settings())
    viz.set_mode("Wave")
    viz.expect("Valentine")
    viz._warmer.stop()
    viz._warmer.request = lambda name, state, w, h, palette, seen=None: asked.append((name, w, h))
    viz._warm_window(W, H)
    assert ("Valentine", W, H) in asked, "text: the plain size"
    asked.clear()
    viz._direct = True
    viz._sixel_wanted = lambda: True
    viz._warm_window(W, H)
    assert ("Valentine", 2 * W, 2 * H) in asked and ("Valentine", W, H) not in asked
    asked.clear()
    viz._sixel_single.add("Valentine")              # a mode too slow at double detail is shown at single
    viz._warm_window(W, H)
    assert ("Valentine", W, H) in asked
    asked.clear()
    viz._sixel_single.clear()
    viz._mode_state2["Valentine"][("x", 2 * W, 2 * H)] = 1
    viz._warm_window(W, H)
    assert not [a for a in asked if a[0] == "Valentine"], "already drawn at that size: nothing to warm"


def test_a_scene_after_a_double_mode_is_warmed_at_double_then_fine(monkeypatch):
    """A morph into a scene runs at double detail, then the scene goes fine. Warmed at fine only,
    the morph's frames were cold; one scratch for both rebuilt it as the morph ended (50-100 ms)."""
    asked = []
    viz = AudioVisualizer(settings=Settings())
    viz.set_mode("Wave")
    viz.expect("Lanterns")
    viz._warmer.stop()
    viz._warmer.request = lambda name, state, w, h, palette, seen=None: asked.append((name, w, h, id(state)))
    viz._direct = True
    viz._sixel_wanted = lambda: True
    fine = lambda name: 4 if name == "Lanterns" else 2   # noqa: E731  (a 10 x 20 cell)
    monkeypatch.setattr(viz, "_pixel_scale", fine)
    viz._warm_window(W, H)
    mine = [a for a in asked if a[0] == "Lanterns"]
    assert [a[1:3] for a in mine] == [(2 * W, 2 * H), (4 * W, 4 * H)], "the morph's detail first"
    assert mine[0][3] != mine[1][3], "each detail keeps its own scratch"
    asked.clear()
    viz.set_mode("Lanterns")
    viz.expect("Skyline")
    viz._warmer.request = lambda name, state, w, h, palette, seen=None: asked.append((name, w, h, id(state)))
    monkeypatch.setattr(viz, "_pixel_scale", lambda name: 4)
    primed = []
    viz._warmer.prime = lambda task: primed.append(task)
    viz._warm_window(W, H)
    assert [a[1:3] for a in asked if a[0] == "Skyline"] == [(2 * W, 2 * H), (4 * W, 4 * H)],         "scene to scene: the morph runs at double too"
    assert viz._primed == (2 * H, 2 * W), "no morph tables at fine detail"


def test_a_text_mode_warmed_at_double_detail_is_then_warmed_at_the_plain_size():
    """Pixels show a mode that is not dots as text at the plain size. The warm frame finds that out, so the frame on screen does not."""
    viz = AudioVisualizer(settings=Settings())
    viz._warmed("Dots", (np.full((4, 4), 0x28FF), np.zeros((4, 4), int)))
    assert "Dots" not in viz._sixel_text
    viz._warmed("Letters", (np.full((4, 4), ord("A")), np.zeros((4, 4), int)))
    viz._warmed("Blocks", (np.full((4, 4), 0x28FF), np.zeros((4, 4), int), np.zeros((4, 4), int)))
    assert {"Letters", "Blocks"} <= viz._sixel_text
    viz._warmer.stop()


def test_a_mode_keeps_its_scratch_for_both_details():
    """A morph with a text mode draws a dots mode at the plain size, then pixels draw it at double.
    One scratch for both rebuilt it on that frame (Tunnel: 33 ms). Now each detail has its own."""
    viz = AudioVisualizer(settings=Settings())
    viz.set_mode("Wave")
    viz._warmer.stop()
    from spektr_audio.analysis import Frame

    viz._scale_now = 2
    viz._render_mode("Wave", Frame(), 2 * W, 2 * H, 0)
    double = dict(viz._mode_state2["Wave"])
    assert double and all(k[1:] == (2 * W, 2 * H) for k in double if isinstance(k, tuple))
    viz._scale_now = 1
    viz._render_mode("Wave", Frame(), W, H, 0)
    assert viz._mode_state["Wave"] and all(k[1:] == (W, H) for k in viz._mode_state["Wave"] if isinstance(k, tuple))
    assert set(viz._mode_state2["Wave"]) == set(double), "drawing at the plain size threw the double scratch away"


def test_the_morph_tables_are_built_for_the_size_on_screen():
    primed = []
    viz = AudioVisualizer(settings=Settings())
    viz.set_mode("Wave")
    viz._warmer.stop()
    viz._warmer.prime = lambda task: primed.append(task)
    viz._warmer.request = lambda *a, **k: None
    viz._warm_window(W, H)
    viz._warm_window(W, H)
    assert len(primed) == 1 and viz._primed == (H, W), "once per size"
    viz._direct = True
    viz._sixel_wanted = lambda: True
    viz._warm_window(W, H)
    assert len(primed) == 2 and viz._primed == (2 * H, 2 * W)
    from spektr_audio import dissolve

    dissolve._rank8.cache_clear()
    primed[-1]()
    assert dissolve._rank8.cache_info().currsize == 1


def test_with_a_text_mode_on_screen_the_next_dots_mode_is_warmed_at_both_details():
    """A text mode holds a morph at the plain size, so the next dots mode is drawn there first and
    at double after. Only double was warmed: Tunnel after Boombox, 8 ms cold (46 ms gap live)."""
    asked = []
    viz = AudioVisualizer(settings=Settings())
    viz.set_mode("Wave")
    viz.expect("Valentine")
    viz._warmer.stop()
    viz._warmer.request = lambda name, state, w, h, palette, seen=None: asked.append((name, w, h))
    viz._direct = True
    viz._sixel_wanted = lambda: True
    viz._sixel_text.add("Wave")
    viz._warm_window(W, H)
    mine = [a for a in asked if a[0] == "Valentine"]
    assert mine == [("Valentine", W, H), ("Valentine", 2 * W, 2 * H)], "plain first, it is needed first"
    asked.clear()
    viz._drawn.add(("Valentine", H, W))
    viz._warm_window(W, H)
    assert ("Valentine", W, H) not in asked


def test_the_warmer_takes_one_mode_at_two_sizes():
    warmer = ModeWarmer(settle=60.0)
    warmer.request("Wave", {}, W, H, PAL)
    warmer.request("Wave", {}, 2 * W, 2 * H, PAL)
    warmer.request("Wave", {}, W, H, PAL)
    assert [job[2:4] for job in warmer._queue] == [(W, H), (2 * W, 2 * H)]
    warmer.stop()
