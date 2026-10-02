"""Hostile input at everything added for 0.6.5: nothing may raise, and invariants must hold.

These are not tests of exact answers. They throw seeded random input (odd terminal
sizes, junk lyric files, junk config files, nonsense sensor readings) at each new piece
and check the things that must always be true: no exception, sane shapes, ranges kept,
no flapping. A failure prints the seed, so it can be replayed.
"""
from __future__ import annotations

import json
import math
import random
import string

import numpy as np
import pytest

import spektr_audio.modes as M
from spektr_audio import config, lyrics
from spektr_audio.analysis import N_BANDS
from spektr_audio.audio import key as key_module
from spektr_audio.modes import Ctx
from spektr_audio.palette import BUILTIN, RAMP_STEPS, Palette
from spektr_audio.platform import power as P
from spektr_audio.platform.nowplaying import Track
from spektr_audio.ui import governor as G

PAL = Palette(BUILTIN["gruvbox"])
SEEDS = range(12)


# ── the governor ────────────────────────────────────────────────────────────

def _readings(rng, n, cores):
    for _ in range(n):
        power = rng.choice([None, P.Power(), P.Power(False, 90), P.Power(True, 70),
                            P.Power(True, 10), P.Power(True, 60, saver=True)])
        yield G.Reading(
            own=rng.uniform(0, 3 * cores), machine=rng.choice([None, rng.random()]),
            power=power, late=rng.random() < 0.2,
        )


@pytest.mark.parametrize("seed", SEEDS)
def test_the_governor_stays_in_range_and_never_flaps(seed):
    rng = random.Random(seed)
    cores = rng.choice([1, 2, 4, 8, 16, 64])
    gov = G.Governor(cores)
    now, last_move, last_level = 0.0, -1e9, G.FULL
    for seen in _readings(rng, 3000, cores):
        now += rng.choice([G.EVAL_S, G.EVAL_S, 0.5, 7.0])
        floor = gov.floor(seen.power)[0]
        moved = gov.update(now, seen)
        assert G.FULL <= gov.level <= G.MINIMAL, f"seed {seed}"
        assert gov.level >= floor or not moved and gov.level >= floor - 3
        assert 15 <= gov.fps(60) <= 60 or gov.fps(60) == 20
        if moved:
            jump = abs(gov.level - last_level)
            if jump > 1:                                   # only the power floor may jump levels
                assert gov.level == floor, f"seed {seed}: jumped without power"
            elif gov.level < last_level or gov.level > floor:
                assert now - last_move >= G.HOLD_S or gov.level == floor, f"seed {seed}: moved too soon"
            last_move, last_level = now, gov.level


@pytest.mark.parametrize("seed", SEEDS)
def test_a_steady_middling_load_never_moves_it(seed):
    rng = random.Random(seed)
    cores = rng.choice([2, 4, 8])
    gov = G.Governor(cores)
    seen = G.Reading(own=cores * rng.uniform(0.17, 0.28), machine=rng.uniform(0.71, 0.84),
                     power=P.Power(False, 80), late=False)
    for i in range(2000):
        assert not gov.update(i * G.EVAL_S, seen)


def test_hostile_numbers_never_raise():
    gov = G.Governor(4)
    for own in (0.0, -1.0, 1e9, float("inf"), float("nan")):
        for machine in (None, -5.0, 7.0, float("nan")):
            gov.update(1.0, G.Reading(own, machine, P.Power(True, 50), False))
            assert G.FULL <= gov.level <= G.MINIMAL


@pytest.mark.parametrize("ac", [0, 1, 2, 7, 255])
@pytest.mark.parametrize("flag", [0, 1, 8, 128, 255])
@pytest.mark.parametrize("pct", [0, 50, 100, 101, 254, 255])
@pytest.mark.parametrize("saver", [0, 1, 2, 255])
def test_every_windows_status_byte_combination_parses(ac, flag, pct, saver):
    got = P.parse_windows(ac, flag, pct, saver)
    assert got.percent is None or 0 <= got.percent <= 100
    assert isinstance(got.saver, bool)
    assert G.Governor().floor(got)[0] in (G.FULL, G.ECO, G.MINIMAL)


def test_load_counters_that_go_backwards_are_unknown_not_wrong():
    assert P.busy_share((100, 1000), (50, 900)) in (None, 1.0, 0.0) or 0 <= P.busy_share((100, 1000), (50, 900)) <= 1
    for _ in range(200):
        a = (random.randrange(10**9), random.randrange(10**9))
        b = (random.randrange(10**9), random.randrange(10**9))
        got = P.busy_share(a, b)
        assert got is None or 0.0 <= got <= 1.0


# ── the settings file ───────────────────────────────────────────────────────

JUNK = [None, True, False, 0, -1, 7, 3.5, 1e30, float("nan"), "", "x", "auto", "on", "off",
        [], ["a", "a", 3], {}, {"a": 1}, "octant", "quadrant", "glide", "timer", "bar"]


@pytest.mark.parametrize("seed", range(40))
def test_any_junk_in_the_config_loads_into_valid_settings(seed, tmp_path):
    rng = random.Random(seed)
    raw = {f: rng.choice(JUNK) for f in config.Settings.__dataclass_fields__ if rng.random() < 0.8}
    raw["surprise"] = rng.choice(JUNK)
    text = json.dumps(raw, default=str)
    (tmp_path / "config.json").write_text(text, encoding="utf-8")
    s = config.load(config_dir=tmp_path)
    assert s.eco in config.ECO_CHOICES and s.eco_version == config.ECO_VERSION
    assert s.motion in config.MOTION_CHOICES and s.morph in config.MORPH_CHOICES
    assert s.shuffle_scope in config.SHUFFLE_SCOPES and s.shuffle_timing in config.SHUFFLE_TIMINGS
    assert s.chrome_mode in config.CHROME_CHOICES and s.cells in ("octant", "quadrant")
    assert 15 <= s.fps <= config.FPS_MAX or s.fps == config.FPS_UNLIMITED
    assert s.bands == 0 or 8 <= s.bands <= 64
    assert s.lyrics_lookup in (True, False) and isinstance(s.loadout, list)
    assert 0.15 <= s.sensitivity <= 8.0 and 1e-6 <= s.gate <= 2e-3
    assert s.clamp().eco == s.eco                       # clamping twice changes nothing


@pytest.mark.parametrize("text", ["", "{", "[]", "null", "42", "\"eco\"", "{\"eco\": }", "\x00\x01"])
def test_a_broken_config_file_gives_defaults(text, tmp_path):
    (tmp_path / "config.json").write_text(text, encoding="utf-8", errors="replace")
    assert config.load(config_dir=tmp_path).eco == "auto"


# ── lyrics: files and answers made by strangers ─────────────────────────────

def _garbage(rng, n=200):
    alphabet = string.printable + "[]:.\n\r\t晴れ​﻿" + "0123456789" * 3
    return "".join(rng.choice(alphabet) for _ in range(n))


@pytest.mark.parametrize("seed", range(40))
def test_parse_lrc_survives_garbage_and_stays_sorted_and_finite(seed):
    rng = random.Random(seed)
    text = _garbage(rng, 500) + "\n[00:12.34]a\n[99:99.999]b\n[ar:x]\n[1:2:3:4]c\n"
    out = lyrics.parse_lrc(text)
    times = [t for t, _ in out]
    assert times == sorted(times)
    assert all(math.isfinite(t) and t >= 0 for t in times)
    assert all(isinstance(line, str) for _t, line in out)


@pytest.mark.parametrize("payload", [None, 1, "x", [], {}, {"syncedLyrics": 5}, {"syncedLyrics": None},
                                     {"plainLyrics": ["a"]}, {"syncedLyrics": "\n\n"}, {"plainLyrics": "  \n "},
                                     {"syncedLyrics": "[00:01.00]", "plainLyrics": ""}])
def test_an_odd_answer_from_the_service_is_none_or_lyrics_never_an_error(payload):
    got = lyrics._from_payload(payload)
    assert got is None or (isinstance(got, lyrics.Lyrics) and got)


@pytest.mark.parametrize("seed", range(30))
def test_line_at_and_the_clock_survive_any_numbers(seed):
    rng = random.Random(seed)
    lines = sorted((rng.uniform(-5, 300), _garbage(rng, 5)) for _ in range(rng.randrange(0, 40)))
    for pos in (-1e9, -1.0, 0.0, 1.0, 150.0, 1e9, float("inf")):
        index, progress = lyrics.line_at(lines, pos)
        assert -1 <= index < max(1, len(lines)) and 0.0 <= progress <= 1.0
    clock = lyrics.LyricsClock(now=lambda: rng.uniform(0, 1e6))
    for _ in range(50):
        clock.sync(rng.uniform(-100, 1e5), rng.choice([True, False, None]))
        clock.nudge(rng.uniform(-3, 3))
        clock.tick(rng.uniform(-1, 1), rng.random() < 0.5)
        assert math.isfinite(clock.position)


def test_track_timing_never_raises_and_never_goes_backwards():
    rng = random.Random(1)
    for _ in range(500):
        t = Track("s", "a", position=rng.choice([None, rng.uniform(-10, 500)]),
                  duration=rng.choice([None, 0.0, rng.uniform(1, 400)]),
                  playing=rng.choice([None, True, False]), at=rng.uniform(0, 1000))
        a = t.now(500.0)
        b = t.now(600.0)
        assert (a is None) == (b is None)
        if a is not None:
            assert b >= a - 1e-9


# ── the key detector ────────────────────────────────────────────────────────

@pytest.mark.parametrize("seed", range(10))
def test_the_key_estimator_survives_any_chroma(seed):
    rng = np.random.default_rng(seed)
    est = key_module.KeyEstimator()
    for i in range(3000):
        c = rng.random(12) * rng.choice([0.0, 1e-9, 1.0, 1e6])
        if i % 500 == 250:
            c[rng.integers(0, 12)] = np.nan if seed % 2 else np.inf
        est.feed(c, float(rng.choice([-0.1, 0.0, 0.005, 0.005, 0.2])))
        assert 0.0 <= est.confidence <= 1.0 or math.isnan(est.confidence)
    est.reset()
    assert est.key is None and est._owed == 0.0


# ── the new modes, at hostile sizes and states ──────────────────────────────

SIZES = [(1, 1), (2, 2), (5, 3), (7, 4), (8, 5), (19, 6), (20, 6), (23, 9), (24, 12), (31, 13),
         (60, 16), (97, 31), (120, 30), (200, 50), (400, 100)]
MODES = ["Tetris", "Tetris Wide", "JP Stack", "JP LED Wall", "JP Sequencer", "Lyrics", "Locket Beat", "JP Bars", "JP Drift"]


def _fn(name):
    """A registered mode's function; the withheld LED Wall is called directly."""
    from spektr_audio.modes import jp_music

    return jp_music.jp_led_wall if name == "JP LED Wall" else M.get(name).fn


def _view(rng):
    n = rng.randrange(0, 12)
    words = tuple(rng.choice(["", "hello world", "晴れ の 日", "x" * rng.randrange(1, 90), _garbage(rng, 30)])
                  for _ in range(n))
    times = tuple(sorted(rng.uniform(0, 200) for _ in words))
    return lyrics.LyricsView(
        state=rng.choice(["ready", "ready", "ready", "off", "waiting", "searching", "none", "bogus"]),
        track=rng.choice([None, "Artist - Title", "晴れ", "x" * 300]),
        lines=words, times=times, index=rng.randrange(-3, n + 3), progress=rng.uniform(-0.5, 1.5),
        position=rng.uniform(-10, 300), synced=rng.random() < 0.7, exact=rng.random() < 0.5,
        playing=rng.choice([None, True, False]), duration=rng.choice([None, 0.0, 200.0]),
    )


def _ctx(rng, w, h, state, i):
    level = rng.choice([0.0, 0.01, 0.3, 0.9, 1.0])
    bands = np.clip(rng.random() * np.ones(N_BANDS) * level + np.random.default_rng(i).random(N_BANDS) * 0.1, 0, 1)
    return Ctx(
        w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands, wave=np.zeros(512),
        stereo=np.zeros((512, 2)), frame=i, t=i / 60.0, dt=rng.choice([1 / 60, 1 / 60, 0.0, 0.2]),
        energy=float(level), silent=level < 0.02, palette=PAL, state=state,
        onsets=rng.choice([0, 0, 1, 3]), onset_strength=rng.random(), tempo_bpm=rng.choice([0.0, 60.0, 128.0, 300.0]),
        beat_phase=rng.random(), bar_phase=rng.random(), bar_confidence=rng.random(),
        beat_in_bar=rng.choice([None, 0, 1, 2, 3]),
        drums={"kick": rng.random(), "snare": rng.random(), "hat": rng.random()},
        lyric=_view(rng) if rng.random() < 0.9 else None,
    )


@pytest.mark.parametrize("name", MODES)
def test_the_new_modes_survive_every_size_and_a_storm_of_states(name):
    fn = _fn(name)
    for seed in range(4):
        rng = random.Random(seed)
        for w, h in SIZES:
            state: dict = {}
            for i in range(25):
                out = fn(_ctx(rng, w, h, state, i))
                codes, cidx = out[0], out[1]
                assert codes.shape == (h, w) and cidx.shape == (h, w), f"{name} {w}x{h} seed {seed}"
                assert np.issubdtype(codes.dtype, np.integer) and np.issubdtype(cidx.dtype, np.integer)
                if codes.size:
                    assert 0 <= int(codes.min()) and int(codes.max()) <= 0x10FFFF, f"{name} {w}x{h}"
                    assert 0 <= int(cidx.min()) and int(cidx.max()) < RAMP_STEPS, f"{name} {w}x{h} cidx"


@pytest.mark.parametrize("name", MODES)
def test_the_new_modes_survive_a_resize_in_the_middle(name):
    fn = _fn(name)
    rng = random.Random(9)
    state: dict = {}
    for i, (w, h) in enumerate(SIZES * 2):
        out = fn(_ctx(rng, w, h, state, i))
        assert out[0].shape == (h, w)


def test_tetris_never_leaves_a_stack_that_reaches_the_top_for_long():
    rng = random.Random(3)
    state: dict = {}
    top_rows = 0
    for i in range(60 * 240):
        c = _ctx(rng, 96, 30, state, i)
        c.lyric = None
        c.silent, c.energy, c.dt, c.tempo_bpm, c.onsets = False, 0.5, 1 / 60, 120.0, 0
        c.beat_phase = (i / 30.0) % 1.0
        M.get("Tetris").fn(c)
        s = next(v for k, v in state.items() if k[0] == "tetris")
        if s["board"][:3].any():
            top_rows += 1
    assert top_rows < 60 * 30, "the AI spent over 30 s of 4 minutes with a stack near the top"


# ── bad samples from a bad driver ───────────────────────────────────────────

def test_one_bad_chroma_does_not_poison_the_key_for_good():
    est = key_module.KeyEstimator()
    good = np.array([1.0, 0.0, 0.3, 0.0, 0.7, 0.4, 0.0, 0.8, 0.0, 0.3, 0.0, 0.2])
    for _ in range(2500):
        est.feed(good, 0.005333)
    bad = good.copy()
    bad[3] = np.nan
    est.feed(bad, 0.005333)
    with np.errstate(invalid="ignore"):
        est.feed(good * np.inf, 0.005333)
    for _ in range(2500):
        est.feed(good, 0.005333)
    assert est._avg is not None and np.isfinite(est._avg).all()
    assert est.key == "C major"


def test_nan_and_infinity_never_get_into_the_ring():
    from spektr_audio.audio.capture import RingBuffer

    ring = RingBuffer(48000)
    block = np.ones((480, 2), dtype=np.float32)
    block[5, 0] = np.nan
    block[9, 1] = np.inf
    block[11, 0] = -np.inf
    ring.push(block)
    window = ring.window(480, ring.written)
    assert window is not None and np.isfinite(window).all()


def test_the_analyser_stays_finite_after_a_burst_of_bad_samples():
    from spektr_audio.audio.analysis import Analyser
    from spektr_audio.audio.capture import RingBuffer

    sr = 48000
    ring = RingBuffer(sr * 4)
    an = Analyser(ring, lambda: sr)
    rng = np.random.default_rng(0)
    at = 0
    for i in range(400):
        block = (rng.standard_normal((256, 2)) * 0.2).astype(np.float32)
        if i == 150:
            block[10:20] = np.nan
        if i == 160:
            block[:] = np.inf
        ring.push(block)
        at += 256
        an._at = at
        an._analyse_once(end=at, now=at / sr)
    frame = an.frame
    assert np.isfinite(frame.bands).all() and np.isfinite(frame.wave).all()
    assert math.isfinite(frame.tempo_bpm) and math.isfinite(frame.beat_phase)


# ── data from strangers: titles from other programs, answers from the network ─

from spektr_audio.platform import nowplaying  # noqa: E402


def test_a_title_cannot_carry_terminal_commands():
    t = Track("\x1b[2J\x1b]0;pwned\x07 hello", "\x9b31m artist\x00")
    for text in (t.title, t.artist, str(t)):
        assert not any(ord(c) < 32 or 0x7F <= ord(c) <= 0x9F for c in text), repr(text)
        assert "\x1b" not in text
    assert "hello" in t.title and "artist" in t.artist


def test_a_title_cannot_reorder_itself_on_screen():
    t = Track("normal‮gnp.exe", "a⁦b⁩")
    assert "‮" not in t.title and "⁦" not in t.artist and "⁩" not in t.artist


def test_white_space_is_tidied_and_the_length_capped():
    t = Track("a\n\n\tb   c", "x" * 5000)
    assert t.title == "a b c"
    assert len(t.artist) == nowplaying.MAX_TEXT


def test_ordinary_titles_are_untouched_including_emoji_and_other_scripts():
    for text in ("Song [Remastered 2009]", "晴れの日", "Café del Mar", "Beyoncé", "👨‍👩‍👧 family", "AC/DC"):
        assert Track(text, "").title == text


def test_a_title_is_still_the_identity_after_cleaning():
    assert Track("Song\x1b", "A") == Track("Song ", "A") or Track("Song\x1b", "A").title == "Song"


def test_a_non_string_title_is_empty_not_a_crash():
    assert nowplaying.clean(None) == "" and nowplaying.clean(12) == ""


def test_an_enormous_lyrics_answer_is_refused(monkeypatch):
    class Big:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n=-1):
            return b"x" * (n if n and n > 0 else 10**7)

    monkeypatch.setattr(lyrics, "urlopen", lambda *a, **k: Big())
    assert lyrics._request("t", "a", 1.0) == (None, False)
