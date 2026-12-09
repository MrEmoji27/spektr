"""The Android bridge, checked against the engine it actually wraps.

This exists because the bridge rotted silently. It was written on 2026-08-15
against ``Analyser.snapshot()`` and a ``Frame`` carrying ``peaks``, ``energy``
and ``bars``; none of those are real, and by the time the port was picked up
again the engine had moved 101 commits. Every mode raised ``AttributeError``
on the first render and nothing said so, because no test imported the file.

The bridge is Python that ships inside an Android app, so it cannot be checked
by running the desktop app. It has to be checked here or not at all.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent

# Order matters, and it is the opposite of what it looks like. The vendored
# tree contains a *copy* of ``spektr_audio/``, so putting it first shadows the real
# package for the whole test session — every other test file would then be
# exercising the APK's copy rather than the source, and would fail or, worse,
# pass against the wrong code. The repo root goes first so ``spektr_audio`` is the
# real one; the vendored path is only there for ``spektr_android``, which
# exists nowhere else.
sys.path.insert(0, str(ROOT / "android" / "app" / "src" / "main" / "python"))
sys.path.insert(0, str(ROOT))

spektr_android = pytest.importorskip("spektr_android")

RATE = 48000


def _tone(seconds: float = 4096 / RATE) -> np.ndarray:
    t = np.arange(int(RATE * seconds), dtype=np.float32) / RATE
    return (0.4 * np.sin(2 * np.pi * 220 * t) + 0.3 * np.sin(2 * np.pi * 3000 * t)).astype(np.float32)


def _pcm(seconds: float = 4096 / RATE) -> bytes:
    """Interleaved float32 stereo — what ENCODING_PCM_FLOAT hands over.

    This said 16-bit and packed ``<i2`` for its first version, which is not
    what ``push`` reads. Nothing failed: ``frombuffer`` reinterpreted the same
    bytes as float32 and the modes drew whatever that happened to be. A format
    mismatch that renders is worse than one that raises, so
    ``test_pushed_audio_lands_in_the_ring_unchanged`` now pins the dtype.
    """
    sig = _tone(seconds)
    return np.stack([sig, sig], axis=1).ravel().astype("<f4").tobytes()


@pytest.fixture
def engine():
    return spektr_android.Engine(samplerate=RATE)


def _every_registered_mode() -> list[str]:
    """Every mode ``render`` will accept, hidden ones included.

    Not ``mode_names()``: that is the picker's list and deliberately shorter.
    The wire format has to hold for anything renderable, so this coverage must
    not quietly shrink because the interface stopped offering something.
    """
    import spektr_audio.modes as M

    return M.names()


def test_the_engine_builds_and_lists_what_the_desktop_has(engine):
    import spektr_audio.modes as M
    from spektr_audio.palette import BUILTIN

    # Every listed desktop mode, plus the scenes, which are the port's own
    # and exist nowhere in spektr_audio.modes.
    assert len(engine.mode_names()) == len(M.android_offered()) + len(spektr_android.SCENES)
    assert len(engine.theme_names()) == len(BUILTIN)


def test_the_picker_is_not_offered_modes_android_cannot_draw(engine):
    """The hidden variants draw through Unicode 16 octants (U+1CD00 and up).

    Those landed in 2024 and no font on the device has them, so offering the
    twelve would put twelve entries in the picker that render as tofu — which
    on a visualiser reads as a crash, not as a missing glyph. What the shipped
    font does cover is checked in ``test_android_font.py``.
    """
    import spektr_audio.modes as M

    offered = engine.mode_names()
    hidden = {m.name for m in M.MODES if m.hidden}
    assert hidden, "nothing is hidden — has the flag stopped being applied?"
    assert not (hidden & set(offered)), "a hidden mode reached the picker"
    assert set(offered) == {m.name for m in M.android_offered()} | set(spektr_android.SCENES)


def test_a_hidden_mode_is_still_renderable_by_name(engine):
    """A saved selection naming one must keep working, exactly as on desktop."""
    import spektr_audio.modes as M

    engine.push(_pcm())
    for m in M.MODES:
        if m.hidden:
            engine.render(m.name, 60, 20)


def test_every_mode_renders_through_the_wire_format(engine):
    """The failure this file was written for: all 64 raised on the first call."""
    pcm = _pcm()
    bad = []
    for name in _every_registered_mode():
        try:
            for _ in range(6):
                engine.push(pcm)
                engine.render(name, 80, 24)
        except Exception as exc:                     # noqa: BLE001 — reporting
            bad.append(f"{name}: {type(exc).__name__}: {exc}")
    assert not bad, "modes failed through the bridge:\n" + "\n".join(bad[:10])


def test_the_buffer_is_exactly_the_size_the_header_describes(engine):
    pcm = _pcm()
    for _ in range(6):
        engine.push(pcm)
    for w, h in ((80, 24), (37, 11), (200, 50)):
        buf = engine.render("Bars", w, h)
        magic, ver, planes, bw, bh = spektr_android._HEADER.unpack_from(buf, 0)
        assert magic == spektr_android._MAGIC
        assert ver == spektr_android.WIRE_VERSION
        assert (bw, bh) == (w, h)
        # codes are int32, each colour plane one byte a cell
        want = spektr_android._HEADER.size + w * h * 4 + w * h * (planes - 1)
        assert len(buf) == want, f"{w}x{h}: {len(buf)} bytes, header describes {want}"


def test_some_modes_carry_three_planes_and_the_count_says_so():
    """The trap the design document called out.

    Modes drawing with the half-block trick return a background ramp index as
    well. Kotlin that assumed two planes would not crash — it would render
    every one of them half-wrong, which is the worst kind of failure to ship.
    """
    engine = spektr_android.Engine(samplerate=RATE)
    pcm = _pcm()
    counts = {2: 0, 3: 0}
    for name in _every_registered_mode():
        for _ in range(4):
            engine.push(pcm)
            buf = engine.render(name, 40, 12)
        planes = spektr_android._HEADER.unpack_from(buf, 0)[2]
        assert planes in (2, 3), f"{name}: {planes} planes"
        counts[planes] += 1
    assert counts[3] > 0, "no mode reported a background plane — is bidx dropped?"
    assert counts[2] > 0


def test_colour_indices_stay_inside_the_ramp(engine):
    """They are packed as one byte; a value past the ramp would wrap silently."""
    from spektr_audio.palette import RAMP_STEPS

    pcm = _pcm()
    w, h = 60, 20
    for name in _every_registered_mode():
        for _ in range(4):
            engine.push(pcm)
            buf = engine.render(name, w, h)
        planes = spektr_android._HEADER.unpack_from(buf, 0)[2]
        off = spektr_android._HEADER.size + w * h * 4
        for p in range(planes - 1):
            plane = np.frombuffer(buf, np.uint8, w * h, off + p * w * h)
            assert plane.max() < RAMP_STEPS, f"{name}: ramp index {plane.max()}"


def test_switching_mode_does_not_hand_over_the_last_one_s_scratch(engine):
    """Same rule the desktop widget follows, and for the same reason."""
    pcm = _pcm()
    engine.push(pcm)
    engine.render("Tunnel", 60, 20)
    engine.render("Chladni", 60, 20)          # different shapes in scratch
    engine.render("Tunnel", 60, 20)           # must not read Chladni's arrays


def test_a_resize_mid_session_is_just_two_different_numbers(engine):
    pcm = _pcm()
    engine.push(pcm)
    for w, h in ((80, 24), (200, 60), (40, 10), (80, 24)):
        buf = engine.render("Bars", w, h)
        assert spektr_android._HEADER.unpack_from(buf, 0)[3:] == (w, h)


def test_silence_renders_rather_than_raising(engine):
    """No audio pushed at all — the app opens before the user consents."""
    engine.render("Bars", 80, 24)


def test_an_unknown_mode_is_a_keyerror_not_a_wrong_picture(engine):
    with pytest.raises(KeyError):
        engine.render("No Such Mode", 80, 24)


def test_the_engine_smooths_like_the_desktop_widget():
    """The motion layer is between the analyser and the modes, and easy to miss.

    ``Analyser`` publishes raw bands and no peaks at all; every bit of the
    easing that makes spektr look like spektr lives in the widget. A port that
    forwards the Frame straight to the modes renders the same shapes, jittering
    — so this asserts the springs are actually in the path, by checking that
    one loud block does not arrive at full height in one frame.
    """
    engine = spektr_android.Engine(samplerate=RATE)
    engine.push(_pcm())
    engine.render("Bars", 80, 24)
    first = float(engine._spring.x.max())
    for _ in range(30):
        engine.push(_pcm())
        engine.render("Bars", 80, 24)
    settled = float(engine._spring.x.max())
    assert first < settled, "bands arrived instantly — the spring is not in the path"
    assert engine._peaks.value is not None


def test_the_vendored_engine_matches_the_one_the_desktop_runs():
    """The APK ships a *copy* of ``spektr_audio/``, and a copy can drift.

    It is vendored rather than pip-installed because pip would resolve the
    desktop-only dependencies (sounddevice, soundcard, winrt, dbus-next), none
    of which have Android wheels. ``android/scripts/sync-python.ps1`` refreshes
    it — but a script nobody is forced to run is how this branch got 101
    commits behind in the first place, so forgetting has to fail here instead
    of shipping an APK that renders a stale engine.
    """
    real = ROOT / "spektr_audio"
    shipped = ROOT / "android" / "app" / "src" / "main" / "python" / "spektr_audio"
    assert shipped.is_dir(), "the vendored engine is missing from the APK tree"

    def files(base):
        # Compared as lines, not as bytes. The two copies were committed from a
        # Windows checkout at different times and git stored different line
        # endings for them, so a byte comparison passes on Windows — where
        # checkout normalises both — and fails on a Linux runner, which is
        # exactly how this first went red. What has to match is the code.
        return {
            p.relative_to(base).as_posix(): p.read_text(encoding="utf-8").splitlines()
            for p in sorted(base.rglob("*.py"))
            if "__pycache__" not in p.parts
        }

    a, b = files(real), files(shipped)
    missing = sorted(set(a) - set(b))
    extra = sorted(set(b) - set(a))
    differs = sorted(k for k in set(a) & set(b) if a[k] != b[k])

    assert not missing, f"not shipped in the APK: {missing}  (run sync-python.ps1)"
    assert not extra, f"in the APK but not in spektr_audio/: {extra}  (run sync-python.ps1)"
    assert not differs, f"vendored copy is stale: {differs}  (run sync-python.ps1)"


def test_pushed_audio_lands_in_the_ring_unchanged(engine):
    """Pins the sample format, which nothing else did.

    ``push`` reads float32 because that is what ``ENCODING_PCM_FLOAT`` gives.
    Hand it 16-bit and nothing raises — ``frombuffer`` reinterprets the same
    bytes and the modes cheerfully draw noise. A wrong format that renders is
    worse than one that crashes, so the bytes are checked rather than the fact
    that a frame came out.
    """
    sig = _tone()
    engine.push(np.stack([sig, sig], axis=1).ravel().astype("<f4").tobytes())

    got = engine._ring.latest(sig.size)
    assert got is not None, "nothing reached the ring"
    assert got.shape == (sig.size, 2), f"ring holds {got.shape}, expected stereo pairs"
    assert np.allclose(got[:, 0], sig, atol=1e-6), "samples came back changed — wrong dtype?"


def test_mono_is_widened_to_two_columns(engine):
    sig = _tone()
    engine.push(sig.astype("<f4").tobytes(), channels=1)
    got = engine._ring.latest(sig.size)
    assert got is not None and got.shape == (sig.size, 2)
    assert np.allclose(got[:, 0], got[:, 1]), "mono should land identically in both columns"


def test_the_colours_kotlin_asks_for_come_back_as_flat_lists(engine):
    """The contract that replaced Kotlin reaching into Python's objects.

    ``PyEngine.create`` used to read ``BUILTIN[name]`` and ``Palette.hexes``
    across the boundary. Chaquopy's ``PyObject.get`` is *attribute* access, so
    asking a dict for ``.get("gruvbox")`` returned null and the ``!!`` after it
    threw a NullPointerException before the first frame — which is exactly what
    the tablet showed. These are plain lists reached by method call, which is
    unambiguous from Kotlin.
    """
    from spektr_audio.palette import RAMP_STEPS

    ramp = engine.ramp_hexes()
    assert isinstance(ramp, list) and len(ramp) == RAMP_STEPS
    assert all(isinstance(h, str) for h in ramp), "Kotlin calls toString on each"

    chrome = engine.chrome_hexes()
    assert isinstance(chrome, list) and len(chrome) == 2

    for hexes, what in ((ramp, "ramp"), (chrome, "chrome")):
        for h in hexes:
            assert h.startswith("#") and len(h) == 7, f"{what}: {h!r} is not #rrggbb"
            int(h[1:], 16)          # Kotlin parses these as three hex pairs


def test_set_theme_reports_success_and_actually_changes_the_ramp(engine):
    """Kotlin now throws when this returns False, so the bool has to be right."""
    before = engine.ramp_hexes()
    assert engine.set_theme("nord") is True
    after = engine.ramp_hexes()
    assert after != before, "set_theme said yes and changed nothing"
    assert engine.chrome_hexes() != [], "chrome went missing with the theme"
    assert engine.set_theme("no such theme") is False
    assert engine.ramp_hexes() == after, "a rejected theme still moved the ramp"


# ── the field renderer ───────────────────────────────────────────────────────

def _field_of(engine, name, w, h):
    engine.set_field_mode(True)
    engine.push(_pcm())
    for _ in range(6):
        buf = engine.render(name, w, h)
    magic, ver, planes, fw, fh = spektr_android._HEADER.unpack_from(buf, 0)
    assert magic == spektr_android._MAGIC and ver == spektr_android.WIRE_VERSION
    assert planes == 1, "the field format is one plane"
    assert len(buf) == spektr_android._HEADER.size + fw * fh
    plane = np.frombuffer(buf, np.uint8, fw * fh, spektr_android._HEADER.size)
    return plane.reshape(fh, fw)


def test_the_field_is_finer_than_the_cell_grid(engine):
    """The whole point: a cell is not a pixel.

    Chladni draws through half-blocks, so it computes two rows of picture per
    row of cells and then throws one away choosing a glyph. At 118x34 — the
    tablet's grid — that is a mosaic of something with four times the detail
    in it.
    """
    w, h = 118, 34
    field = _field_of(engine, "Chladni", w, h)
    assert field.shape == (h * 2, w), "half-block modes carry two rows a cell"

    braille = _field_of(engine, "Dither Storm", w, h)
    assert braille.shape == (h * 4, w * 2), "braille carries eight dots a cell"


def test_the_field_says_where_there_is_nothing():
    """Background has to be distinguishable from ramp index 0, which is a colour.

    Built from a grid rather than from a mode: whether a given mode has any
    blank cells this frame depends on the analyser thread having published,
    and that is not what this is about.
    """
    codes = np.array([[0x20, 0x2588, 0x00]], dtype=np.int32)
    cidx = np.array([[7, 41, 7]], dtype=np.uint8)
    field, fw, fh = spektr_android._field(codes, cidx, None)
    # A full block puts this row on the half-block path, so each cell is two
    # rows of picture — which is the whole reason the field is finer.
    assert (fw, fh) == (3, 2)
    for row in (0, 1):
        assert field[row, 0] == spektr_android.FIELD_EMPTY, "a space is not ramp index 0"
        assert field[row, 1] == 41, "a full block is the foreground colour"
        assert field[row, 2] == spektr_android.FIELD_EMPTY, "codepoint 0 is nothing at all"


def test_a_scene_ships_parameters_rather_than_a_picture(engine):
    """Scene frames are planes == 5: a fixed block of float32, no grid at all.

    This is the whole point of the family. The height-mapped view it replaced
    asked Python for a float per pixel every frame — a mode's worth of numpy —
    to build a picture the GPU then had to be told about. A scene says what the
    music is doing in forty numbers and lets the shader do the rest, so the
    frame does not grow with the screen and the grid arguments are ignored.
    """
    engine.push(_pcm())
    for name in spektr_android.SCENES:
        for _ in range(3):
            buf = engine.render(name, 60, 20)
        magic, ver, planes, w, h = spektr_android._HEADER.unpack_from(buf, 0)
        assert magic == spektr_android._MAGIC
        assert ver == spektr_android.WIRE_VERSION
        assert planes == 5, f"{name}: a scene ships parameters"
        assert (w, h) == (spektr_android.SCENE_FLOATS, 1)
        assert len(buf) == spektr_android._HEADER.size + spektr_android.SCENE_FLOATS * 4

        p = np.frombuffer(buf, "<f4", spektr_android.SCENE_FLOATS,
                          spektr_android._HEADER.size)
        assert np.isfinite(p).all(), f"{name}: a non-finite parameter"
        assert p[0] == spektr_android.SCENE_INDEX[name], f"{name}: wrong scene index"
        # Everything the shader reads as a level is normalised, because the
        # shader has no way to find out what a raw magnitude would mean.
        for i in (2, 3, 4, 5, 6, 7, 8, 10, 11):
            assert 0.0 <= p[i] <= 1.0, f"{name}: parameter {i} = {p[i]} out of range"
        assert -1.0 <= p[12] <= 1.0, f"{name}: stereo tilt out of range"
        bands = p[spektr_android.SCENE_HEAD:]
        assert len(bands) == spektr_android.SCENE_BANDS
        assert ((bands >= 0.0) & (bands <= 1.0)).all(), f"{name}: a band out of range"


def test_a_scene_frame_does_not_grow_with_the_grid(engine):
    """The grid arguments are accepted and ignored — there is no grid in a scene."""
    engine.push(_pcm())
    small = engine.render("Metaball", 20, 8)
    large = engine.render("Metaball", 400, 200)
    assert len(small) == len(large) == (
        spektr_android._HEADER.size + spektr_android.SCENE_FLOATS * 4
    )


def test_the_scenes_are_offered_and_are_not_modes(engine):
    """They appear in the picker, and nothing in spektr_audio.modes answers to them."""
    from spektr_audio.modes import MODES

    offered = engine.mode_names()
    registered = {m.name for m in MODES}
    for name in spektr_android.SCENES:
        assert name in offered, f"{name} is not offered to the picker"
        assert name not in registered, (
            f"{name} is registered as a mode; scenes exist precisely because "
            "there is no glyph grid that is a raymarched solid"
        )
    assert engine.scene_names() == list(spektr_android.SCENES)


def test_an_onset_leaves_an_envelope_a_shader_can_use(engine):
    """The pulse decays between hits rather than being an instant.

    A fragment shader has no memory between frames, so a scene cannot build a
    decay from a bare "an onset happened". The envelope is integrated on this
    side and shipped as a number.
    """
    engine.push(_pcm())
    for _ in range(4):
        engine.render("Metaball", 60, 20)

    engine._pulse = 1.0
    engine._hardest = 0.8
    seen = []
    for _ in range(6):
        time.sleep(0.02)
        buf = engine.render("Metaball", 60, 20)
        seen.append(float(np.frombuffer(buf, "<f4", 8, spektr_android._HEADER.size)[6]))
    assert seen[0] < 1.0, "the pulse did not decay at all"
    assert seen == sorted(seen, reverse=True), f"the envelope is not monotone: {seen}"
    assert seen[-1] < 0.9, f"the envelope decays too slowly to read as a hit: {seen}"


def test_a_mode_that_fills_the_screen_fills_the_field(engine):
    field = _field_of(engine, "Chladni", 80, 24)
    lit = field[field != spektr_android.FIELD_EMPTY]
    assert lit.size, "Chladni drew nothing"
    assert lit.max() < 64, "a ramp index escaped the ramp"


def test_every_mode_survives_the_field_path(engine):
    """It unpacks glyphs, and a mode may emit any glyph at all."""
    engine.set_field_mode(True)
    engine.push(_pcm())
    bad = []
    for name in _every_registered_mode():
        try:
            for _ in range(3):
                buf = engine.render(name, 60, 20)
            _, _, planes, fw, fh = spektr_android._HEADER.unpack_from(buf, 0)
            assert planes == 1
            assert len(buf) == spektr_android._HEADER.size + fw * fh
            assert fw >= 60 and fh >= 20, f"{name}: field {fw}x{fh} is coarser than the grid"
        except Exception as exc:                     # noqa: BLE001 — reporting
            bad.append(f"{name}: {type(exc).__name__}: {exc}")
    assert not bad, "modes that broke the field path:\n" + "\n".join(bad[:10])


def test_the_field_draws_the_same_picture_the_glyphs_would(engine):
    """Not a different renderer — the same one, without the quantisation.

    A braille cell's dots and a half-block's two halves are exactly what the
    glyph would have shown. If the field disagreed with the glyph grid it
    would be a second implementation of every mode, quietly drifting.
    """
    engine.set_field_mode(False)
    engine.push(_pcm())
    for _ in range(6):
        buf = engine.render("Chladni", 60, 20)
    off = spektr_android._HEADER.size
    n = 60 * 20
    planes = spektr_android._HEADER.unpack_from(buf, 0)[2]
    codes = np.frombuffer(buf, "<i4", n, off).reshape(20, 60)
    cidx = np.frombuffer(buf, np.uint8, n, off + n * 4).reshape(20, 60)
    bidx = np.frombuffer(buf, np.uint8, n, off + n * 5).reshape(20, 60) if planes == 3 else None

    field, fw, fh = spektr_android._field(codes, cidx, bidx)
    full = codes == 0x2588
    if full.any():
        # A full block is the foreground colour over the whole cell, so both
        # of its sub-rows must be exactly that.
        assert (field[0::2][full] == cidx[full]).all()
        assert (field[1::2][full] == cidx[full]).all()
    upper = codes == 0x2580
    if upper.any() and bidx is not None:
        assert (field[0::2][upper] == cidx[upper]).all(), "top half is not the fg"
        assert (field[1::2][upper] == bidx[upper]).all(), "bottom half is not the bg"


def test_braille_dots_land_where_unicode_puts_them():
    """Dots 7 and 8 are not where counting down the columns would put them."""
    codes = np.array([[0x2800 | 0b00000001]], dtype=np.int32)   # dot 1: top-left
    cidx = np.array([[9]], dtype=np.uint8)
    field, fw, fh = spektr_android._field(codes, cidx, None)
    assert (fw, fh) == (2, 4)
    assert field[0, 0] == 9
    assert (field != 9).sum() == 7, "one dot lit, seven dark"

    codes = np.array([[0x2800 | 0b10000000]], dtype=np.int32)   # dot 8: bottom-right
    field, _, _ = spektr_android._field(codes, cidx, None)
    assert field[3, 1] == 9, "dot 8 belongs at the bottom right"


def test_field_mode_is_a_switch_not_a_one_way_door(engine):
    engine.set_field_mode(True)
    engine.push(_pcm())
    assert spektr_android._HEADER.unpack_from(engine.render("Bars", 40, 12), 0)[2] == 1
    engine.set_field_mode(False)
    assert spektr_android._HEADER.unpack_from(engine.render("Bars", 40, 12), 0)[2] in (2, 3)


def test_stats_report_the_interval_they_cover_and_then_reset(engine):
    """The debug build's only window onto how the engine is behaving."""
    engine.push(_pcm())
    for _ in range(5):
        engine.render("Bars", 60, 20)

    fps, dt_ms, energy, onsets, band, sample, render, render_max, analyser, hops, mode_ms = engine.stats()
    assert fps > 0, "frames were rendered but the rate came back zero"
    # The mode is timed on the thread clock, the render on the wall clock. On Windows the thread
    # clock ticks in 15.6 ms steps (its reported resolution, 100 ns, is not what it does), so one
    # tick inside five renders reads 3.1 ms of mode in 0.7 ms of render: allow one step there. On
    # Android and Linux the thread clock is fine-grained.
    import sys
    tick_ms = 15.7 if sys.platform == "win32" else 0.0
    assert analyser >= 0.0 and hops >= 0.0 and 0.0 <= mode_ms <= render + tick_ms
    assert dt_ms > 0
    assert 0.0 <= energy <= 1.5
    assert onsets >= 0.0
    assert band >= 0.0
    assert sample > 0.0, "audio was pushed but no sample peak was seen"
    assert render > 0.0, "renders were timed at zero"
    assert render_max >= render, "the worst frame cannot beat the average"

    # Reset on read, or every line describes the whole session instead of its
    # own second and a burst stops being visible.
    assert engine.stats()[0] == 0.0


def test_stats_see_the_level_of_what_was_pushed(engine):
    """The number Fireworks' launch rate is a function of.

    ``launch_acc += (0.35 + energy * 7.0) * dt``, so if a platform hands the
    engine hotter audio than another the sky fills faster on the same music —
    a difference no test of the mode itself would show.
    """
    quiet = spektr_android.Engine(samplerate=RATE)
    loud = spektr_android.Engine(samplerate=RATE)
    sig = _tone()
    for e, mul in ((quiet, 0.05), (loud, 1.0)):
        e.push(np.stack([sig * mul] * 2, axis=1).ravel().astype("<f4").tobytes())
        for _ in range(5):
            e.render("Bars", 60, 20)

    assert loud.stats()[5] > quiet.stats()[5] * 10, "the sample peak did not follow the input"


def test_use_theme_switches_and_yields_every_colour_in_one_call(engine):
    """One crossing, so a theme switch cannot half-apply.

    ``set_theme`` plus ``ramp_hexes`` plus ``chrome_hexes`` is three calls that
    can fail independently: a theme that switches and then fails to yield its
    ramp leaves the grid drawn in the old colours on the new background, and
    nothing in the app would say so.
    """
    from spektr_audio.palette import RAMP_STEPS

    before = engine.ramp_hexes()
    got = engine.use_theme("nord")
    assert got is not None
    assert len(got) == RAMP_STEPS + 2, "expected bg + fg + the whole ramp"
    assert got[2:] == engine.ramp_hexes() != before
    assert got[:2] == engine.chrome_hexes()
    for h in got:
        assert h.startswith("#") and len(h) == 7, f"{h!r} is not #rrggbb"
        int(h[1:], 16)                       # Kotlin parses three hex pairs


def test_use_theme_refuses_an_unknown_name_without_moving_anything(engine):
    """What a selection saved by a newer build looks like to an older one."""
    engine.use_theme("nord")
    ramp = engine.ramp_hexes()
    assert engine.use_theme("no such theme") is None
    assert engine.ramp_hexes() == ramp, "a rejected theme still moved the ramp"


def test_every_theme_has_a_swatch_the_picker_can_paint(engine):
    """Fifty-four names is a list, not a choice — the picker draws colours."""
    rows = engine.theme_swatches()
    names = engine.theme_names()
    assert [r[0] for r in rows] == names, "swatches and names are out of step"
    for row in rows:
        assert len(row) == 3 + 6, f"{row[0]}: {len(row)} fields"
        for h in row[1:]:
            assert h.startswith("#") and len(h) == 7, f"{row[0]}: {h!r}"
            int(h[1:], 16)


def test_a_swatch_shows_more_than_one_colour(engine):
    """Taking the first n of a ramp gives six near-background smudges.

    Which makes every theme look the same in the picker — the exact failure
    the swatch exists to prevent, and invisible to a test that only checks the
    fields parse.
    """
    flat = [r[0] for r in engine.theme_swatches() if len(set(r[3:])) < 3]
    assert not flat, f"themes whose swatch is nearly one colour: {flat}"


def test_swatches_are_built_once(engine):
    """They cost ~70 ms of ramp interpolation; that must never land on a frame."""
    first = engine.theme_swatches()
    assert engine.theme_swatches() is first


def test_every_builtin_theme_survives_the_kotlin_path(engine):
    """One bad theme would be a crash on a picker that does not exist yet."""
    bad = []
    for name in engine.theme_names():
        assert engine.set_theme(name) is True, name
        try:
            ramp, chrome = engine.ramp_hexes(), engine.chrome_hexes()
            assert len(ramp) == 64 and len(chrome) == 2
            for h in ramp + chrome:
                assert h.startswith("#") and len(h) == 7
                int(h[1:], 16)
        except Exception as exc:                     # noqa: BLE001 — reporting
            bad.append(f"{name}: {type(exc).__name__}: {exc}")
    assert not bad, "themes Kotlin could not colour:\n" + "\n".join(bad)


def test_the_doctor_reports_engine_and_audio_rows(engine):
    rows = engine.doctor(80, 24, "Bars", 60)
    assert all(len(r) == 5 and all(isinstance(x, str) for x in r) for r in rows)
    names = {r[1] for r in rows}
    assert {"Bars (yours)", "music analysis", "fast cores", "hears", "song titles"} <= names
    hears = next(r for r in rows if r[1] == "hears")
    assert hears[2] in ("no audio arriving", "capture is off") or hears[2].startswith("no audio for")
    for area, name, value, status, advice in rows:
        if status in ("warn", "bad"):
            assert "Fix:" in advice, name


def test_the_doctor_hears_real_sound(engine):
    t = np.arange(4800, dtype=np.float32) / RATE
    tone = (0.1 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    engine.push(np.stack((tone, tone), axis=1).astype("<f4").tobytes())
    hears = next(r for r in engine.doctor(80, 24, "Bars", 60) if r[1] == "hears")
    assert hears[2] == "sound, peak -20 dB" and hears[3] == "ok"


def test_the_doctor_calls_a_subset_of_the_fast_cores_fine(engine, monkeypatch):
    import spektr_android as sa

    monkeypatch.setattr(sa, "_big_cores", lambda: {4, 5, 6, 7})
    monkeypatch.setattr(sa.os, "sched_getaffinity", lambda tid: {4, 5, 7}, raising=False)
    row = next(r for r in engine.doctor(80, 24, "Bars", 60) if r[1] == "fast cores")
    assert row[3] == "ok" and not row[4]


def test_the_doctor_says_when_the_gpu_draws_a_mode(engine):
    engine.set_gpu_dots(True)
    row = next(r for r in engine.doctor(80, 24, "Bars", 60) if r[1].startswith("Crosscurrent"))
    assert row[1] == "Crosscurrent (CPU path)" and "GPU draws it here" in row[2]


def test_true_black_keeps_the_chrome_text_readable_on_every_theme():
    # 2026-11-07: with true black on, modus-operandi's near-black text went onto a black page.
    from spektr_audio.render.palette import BUILTIN, contrast_ratio

    for name, theme in BUILTIN.items():
        assert contrast_ratio(spektr_android._oled_fg(theme), "#000000") >= 4.5, name
    assert spektr_android._oled_fg(BUILTIN["ruby"]) == BUILTIN["ruby"].fg           # dark themes keep their own


def test_rainbow_turns_and_spreads_across_the_width_as_on_the_desktop():
    codes = np.full((2, 8), ord("#"), dtype=np.int32)
    codes[1, 3] = spektr_android._SPACE
    cidx = np.zeros((2, 8), dtype=np.int32)
    out, _ = spektr_android._rainbow(codes, cidx, None, 5)
    steps = spektr_android.RAMP_STEPS
    assert out[0, 0] == 5 and out[0, 4] == (5 + steps // 2) % steps    # half way across, half a turn
    assert out[1, 3] == 0                                                # empty cells keep theirs


def test_rainbow_has_no_black_band_with_true_black(engine):
    engine.use_theme("rainbow", True)
    ramp = engine.colours()[2:]
    assert all(h.lower() != "#000000" for h in ramp)


def test_a_rainbow_frame_moves_on_its_own(engine, monkeypatch):
    engine.use_theme("rainbow", False)
    clock = [100.0]
    monkeypatch.setattr(spektr_android.time, "monotonic", lambda: clock[0])
    engine._rainbow_t0 = 100.0
    a = engine._rainbow_shift()
    clock[0] += spektr_android.RAINBOW_SECONDS_PER_CYCLE / 4
    assert (engine._rainbow_shift() - a) % spektr_android.RAMP_STEPS == spektr_android.RAMP_STEPS // 4


@pytest.mark.parametrize("mode, planes", [("Plasma", 7), ("Crosscurrent", 6)])
def test_a_gpu_frame_carries_the_rainbows_turn_for_its_shader(engine, monkeypatch, mode, planes):
    """Under an animated theme the GPU draws too (it used to fall back to the CPU), and the header's
    high byte says how far the loop has turned: 1 + the shift, 0 for a still theme."""
    clock = [100.0]
    monkeypatch.setattr(spektr_android.time, "monotonic", lambda: clock[0])
    engine.set_gpu_dots(True)

    def header():
        got = spektr_android._HEADER.unpack_from(engine.render(mode, 80, 30), 0)
        return got[2], got[4] & 0xFF, got[4] >> 8

    engine.use_theme("gruvbox", False)
    still = header()
    assert still[0] == planes and still[2] == 0
    engine.use_theme("rainbow", False)
    engine._rainbow_t0 = clock[0]
    clock[0] += spektr_android.RAINBOW_SECONDS_PER_CYCLE / 4
    turned = header()
    assert turned[:2] == still[:2]                       # the same shader, still on the GPU
    assert turned[2] == 1 + spektr_android.RAMP_STEPS // 4


def test_glide_stop_turns_the_music_down_to_silence(engine, monkeypatch):
    seen = []
    class Ring:
        def push(self, block):
            seen.append(float(np.abs(block).max()))

    monkeypatch.setattr(engine, "_ring", Ring())
    clock = [50.0]
    monkeypatch.setattr(spektr_android.time, "monotonic", lambda: clock[0])
    loud = np.full(256, 0.5, dtype="<f4").tobytes()
    engine.push(loud)
    engine.wind_down(2.0)
    for step in (0.5, 0.5, 0.5, 0.6):
        clock[0] += step
        engine.push(loud)
    assert seen[0] == 0.5
    assert seen[1] > seen[2] > seen[3] > seen[4] == 0.0          # down, evenly, to silence
    engine.wind_clear()
    engine.push(loud)
    assert seen[-1] == 0.5                                         # capture again: full volume


def test_lyric_sweep_setting(engine):
    assert engine.set_lyric_sweep("word") == "word"
    assert engine.set_lyric_sweep("nonsense") == "word"
    assert engine.set_lyric_sweep("smooth") == "smooth"


def test_swatches_follow_true_black(engine):
    plain = {row[0]: row for row in engine.theme_swatches()}
    engine.set_oled(True)
    dark = {row[0]: row for row in engine.theme_swatches()}
    engine.set_oled(False)
    assert dark["ruby"][1] == "#000000"
    assert dark["ruby"][3] != plain["ruby"][3]          # the dark end, blackened
    assert dark["ruby"][-1] == plain["ruby"][-1]        # the bright end, as it was
    assert dark["rainbow"][3:] == plain["rainbow"][3:]  # a loop of hues is never blackened


def test_lanterns_goes_to_the_gpu_as_numbers_while_the_gpu_view_is_up(engine):
    import numpy as np

    from spektr_audio.modes import lanterns

    engine.set_gpu_dots(True)
    buf = engine.render("Lanterns", 113 * 2, 34 * 2)
    magic, ver, planes, n, one = spektr_android._HEADER.unpack_from(buf, 0)
    assert planes == 7 and n == lanterns.GPU_FLOATS and one == 1
    vals = np.frombuffer(buf, dtype="<f4", offset=spektr_android._HEADER.size)
    assert vals.size == n and (int(vals[0]), int(vals[1])) == (113 * 2 * 2, 34 * 2 * 4)
    engine.set_gpu_dots(False)
    buf = engine.render("Lanterns", 113, 34)
    assert spektr_android._HEADER.unpack_from(buf, 0)[2] != 7      # the grid view's own picture


def test_a_gpu_scene_the_gpu_could_not_build_is_drawn_in_cells(engine):
    """GridRenderer sends the ids of the shaders the driver refused; those modes come back as cells,
    not as a blank screen. 1 is Lanterns."""
    engine.set_gpu_dots(True)
    engine.set_gpu_off([1])
    try:
        buf = engine.render("Lanterns", 113 * 2, 34 * 2)
        assert spektr_android._HEADER.unpack_from(buf, 0)[2] != 7
        assert engine._gpu_off == frozenset({"Lanterns"})
    finally:
        engine.set_gpu_off([])
        engine.set_gpu_dots(False)
    engine.set_gpu_dots(True)
    buf = engine.render("Lanterns", 113 * 2, 34 * 2)
    assert spektr_android._HEADER.unpack_from(buf, 0)[2] == 7
    engine.set_gpu_dots(False)


def _frames(engine, name, seconds, w=113, h=34):
    out = []
    t0 = time.monotonic()
    while time.monotonic() - t0 < seconds:
        out.append(engine.render(name, w, h))
        time.sleep(1 / 30)
    return out


def test_on_the_home_screen_a_few_flat_modes_breathe(engine):
    """Before capture there is no sound. The modes that would lie flat on it (IDLE_MODES) drift
    faintly instead; nothing else is touched, and capture turns the drift off."""
    engine.set_listening(False)
    late = _frames(engine, "Bars", 3.0)[-20:]
    assert len({bytes(b) for b in late}) > 5                      # it moves
    assert engine._idle_since is not None

    engine.set_listening(True)
    _frames(engine, "Bars", 1.0)
    assert engine._idle_since is None


def test_the_drift_is_faint(engine):
    import spektr_idle

    for t in np.linspace(0, 60, 200):
        b = spektr_idle.bands(24, float(t))
        assert spektr_idle.LOW - 1e-6 <= b.min() and b.max() <= spektr_idle.HIGH + 1e-6
        assert np.abs(spektr_idle.wave(512, float(t))).max() <= spektr_idle.WAVE + 1e-6
        assert np.abs(spektr_idle.stereo(512, float(t))).max() <= spektr_idle.STEREO + 1e-6


def test_modes_outside_the_list_keep_their_own_quiet(engine):
    engine.set_listening(False)
    _frames(engine, "Lanterns", 0.5)
    assert engine._idle_since is None
    assert "Lanterns" not in spektr_android.IDLE_MODES and "Maelstrom" not in spektr_android.IDLE_MODES


def test_the_tree_in_its_own_colours_says_so_in_its_gpu_frame(engine):
    """Christmas Tree's own colours (the "christmas" theme): float 7 of its GPU frame is 1 and no
    rainbow turn rides with it; turned off, or off the GPU, it is the theme's as before."""
    pcm = _pcm()
    engine.set_gpu_dots(True)

    def frame():
        for _ in range(3):
            engine.push(pcm)
            buf = engine.render("Christmas Tree", 120, 40)
        head = spektr_android._HEADER.unpack_from(buf, 0)
        vals = np.frombuffer(buf, "<f4", head[3], spektr_android._HEADER.size)
        return head, vals

    engine.use_theme("rainbow", False)
    head, vals = frame()
    assert head[4] & 0xFF == 44 and head[4] >> 8 == 0 and vals[7] == 1.0
    assert len(engine.tree_hexes()) == 170
    engine.set_tree_colours(False)
    head, vals = frame()
    assert vals[7] == 0.0
    engine.set_tree_colours(True)
    engine.set_gpu_dots(False)
    engine.render("Christmas Tree", 60, 20)              # cells: the theme's ramp (indices test above)
