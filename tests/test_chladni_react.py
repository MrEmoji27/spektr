"""The Chladni family holds a figure and moves with the music: snaps or glides on the downbeat, flashes on the beat.

The user (2026-10-09): in 0.6 "the patterns hold out more and stay in pattern longer"; in 0.7 they
wander and feel unreactive. These pin the rework: hold between downbeats, change on them, breathe
on every beat, and Chladni Extreme's punch between beats back to what 0.6 had.
"""

from __future__ import annotations

import numpy as np

import spektr_audio.modes as M
from spektr_audio.analysis import N_BANDS
from spektr_audio.modes import Ctx
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN[next(iter(BUILTIN))])
FPS = 60


def bands_at(t: float) -> np.ndarray:
    """A spectrum whose weight sweeps from low to high and back every 3 seconds."""
    centre = 0.5 + 0.45 * np.sin(2 * np.pi * t / 3.0)
    x = np.linspace(0, 1, N_BANDS)
    return np.clip(0.15 + 0.8 * np.exp(-((x - centre) ** 2) / 0.02), 0, 1)


def play(name, seconds=4.0, bpm=120.0, w=80, h=24, onsets_every=None, silent=False, level=1.0):
    """Run a mode at 60 fps; return its state key's snapshots and the pictures, one per frame."""
    state: dict = {}
    snaps, pics = [], []
    mode = M.get(name)
    seq = 0
    for k in range(int(seconds * FPS)):
        t = k / FPS
        b = bands_at(t) * level
        beat_phase = (t * bpm / 60.0) % 1.0 if bpm else 0.0
        beat_in_bar = int(t * bpm / 60.0) % 4 if bpm else 0
        hit = bool(onsets_every) and k % int(onsets_every * FPS) == 0 and k > 0
        seq += int(hit)
        ctx = Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(64),
                  stereo=np.zeros((64, 2)), frame=k, t=t, dt=1 / FPS, energy=float(b.mean()),
                  silent=silent, palette=PAL, state=state, tempo_bpm=bpm, beat_phase=beat_phase,
                  beat_in_bar=beat_in_bar, bar_confidence=1.0 if bpm else 0.0, onsets=int(hit), onset_seq=seq,
                  onset_strength=1.0 if hit else 0.0)
        out = mode.fn(ctx)
        pics.append(np.asarray(out[1]).copy())
        st = next((v for key, v in state.items() if isinstance(key, tuple) and "chladni" in str(key[0])
                   and isinstance(v, dict) and "m" in v), {})
        snaps.append(dict(st))
    return snaps, pics


def downbeat_frames(seconds, bpm=120.0):
    bar = 4 * 60.0 / bpm
    return {int(round(b * bar * FPS)) for b in range(1, int(seconds / bar) + 1)}


def changes(snaps, keys=("m", "n")):
    return [k for k in range(1, len(snaps)) if any(snaps[k].get(x) != snaps[k - 1].get(x) for x in keys)]


# ── Chladni: hold, snap on the downbeat ──────────────────────────────────────

def test_chladni_holds_its_figure_through_the_bar():
    snaps, _ = play("Chladni", seconds=8.0)
    down = downbeat_frames(8.0)
    moved = changes(snaps)[1:]
    assert moved, "it does change"
    assert all(min(abs(k - d) for d in down) <= 1 for k in moved), "only on a downbeat"


def test_chladni_changes_figure_on_downbeats_while_the_music_moves():
    snaps, _ = play("Chladni", seconds=8.0)
    assert len(changes(snaps)) >= 2


def test_chladni_breathes_on_every_beat_while_it_holds():
    _, pics = play("Chladni", seconds=2.2)
    beat = int(0.5 * FPS)
    on, off = pics[beat + 1], pics[beat + 15]
    assert not np.array_equal(on, off), "the beat flashes the lines"
    assert on.sum() > off.sum(), "brighter on the beat"


def test_chladni_without_a_tempo_snaps_on_a_strong_hit_but_not_too_often():
    snaps, _ = play("Chladni", seconds=6.0, bpm=0.0, onsets_every=0.25)
    moved = changes(snaps)[1:]
    assert moved, "a hit can change it"
    gaps = np.diff(moved) / FPS
    assert (gaps >= 1.4).all(), gaps


def test_chladni_holds_in_silence():
    snaps, _ = play("Chladni", seconds=4.0, silent=True, level=0.0)
    assert len(changes(snaps)) <= 1


# ── Chladni Flow: hold, glide on the downbeat, spin on the beat ──────────────

def test_chladni_flow_holds_between_downbeats_and_glides_on_them():
    snaps, _ = play("Chladni Flow", seconds=8.0)
    targets = [k for k in changes(snaps, ("tm", "tn"))[1:]]
    down = downbeat_frames(8.0)
    assert targets and all(min(abs(k - d) for d in down) <= 1 for k in targets)
    for d in sorted(down)[:-1]:
        later = snaps[min(len(snaps) - 1, d + int(0.6 * FPS))]
        settled = snaps[min(len(snaps) - 1, d + int(0.9 * FPS))]
        assert abs(later["m"] - settled["m"]) < 0.02, "it settles into the figure and stays"


def test_chladni_flow_spins_harder_on_the_beat():
    snaps, _ = play("Chladni Flow", seconds=2.2)
    beat = int(0.5 * FPS)
    turn = lambda k: snaps[k + 1]["ang"] - snaps[k]["ang"]  # noqa: E731
    assert turn(beat + 1) > 2 * turn(beat - 5)


def test_chladni_flow_breathes_on_every_beat():
    _, pics = play("Chladni Flow", seconds=2.2)
    beat = int(0.5 * FPS)
    assert pics[beat + 1].sum() > pics[beat + 15].sum()


# ── Chladni Extreme: the punch between beats is back ─────────────────────────

def test_chladni_extreme_punches_on_a_hit_between_beats_like_0_6():
    state: dict = {}
    mode = M.get("Chladni Extreme")
    punches = []
    for k in range(40):
        t = k / FPS
        b = bands_at(t)
        hit = k == 30
        ctx = Ctx(w=80, h=24, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(64),
                  stereo=np.zeros((64, 2)), frame=k, t=t, dt=1 / FPS, energy=float(b.mean()),
                  silent=False, palette=PAL, state=state, onsets=int(hit), onset_seq=int(hit),
                  onset_strength=1.0 if hit else 0.0, tempo_bpm=60.0, beat_phase=(t + 0.2) % 1.0,
                  beat_in_bar=0, bar_confidence=1.0)
        if hit:
            groove = float(np.clip((ctx.flatness - 0.35) / 0.45, 0.0, 1.0))
        mode.fn(ctx)
        st = next(v for key, v in state.items() if isinstance(key, tuple) and key[0] == "chladni_x")
        punches.append(st["punch"])
    want = min(1.4, punches[29] + (0.45 + 1.6) * (0.35 + groove)) - punches[29]
    got = punches[30] - punches[29]
    assert got >= want * 0.9, f"0.6.0 gave (0.45 + 1.6 x strength) x (0.35 + groove) a hit: want {want:.2f}, got {got:.2f}"
