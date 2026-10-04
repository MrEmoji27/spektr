"""What the music is doing this frame, read once the same way for every mode that plays the drums."""
from __future__ import annotations

import math
from types import SimpleNamespace

from . import Ctx, led_wall

_INTENSITY = {"calm": 0.2, "build": 0.4, "groove": 0.65, "peak": 1.0, "break": 0.12}
_INTENSITY_S = 0.6
_DRUM = 0.2


def conduct(ctx: Ctx, st: dict) -> SimpleNamespace:
    """What the music is doing this frame: which drum hit, the beat and the bar, and how far into the song it is."""
    c = st.get("conductor")
    if c is None:
        c = st["conductor"] = {**led_wall._state(), "beat_n": 0, "intensity": None,
                               "was": "calm", "since_hit": 9.0}
        heard = 0.0 if ctx.silent else float(ctx.energy)
        c["slow"] = c["fast"] = heard
    dt = max(ctx.dt, 0.0)
    phase, bar_beat, beat_s = led_wall.clock(ctx, c)
    beat = c["beats"] != c["beat_n"]
    c["beat_n"] = c["beats"]
    section = led_wall.section_of(ctx, c)
    drop = c["was"] == "build" and section in ("groove", "peak")
    c["was"] = section
    target = _INTENSITY[section]
    if section == "build":
        target += 0.45 * min(1.0, c["build_t"] / led_wall.BUILD_S)
    if ctx.silent:
        target = 0.0
    else:
        target = 0.7 * target + 0.3 * min(1.0, float(ctx.energy) * 1.6)
    if c["intensity"] is None:
        c["intensity"] = target
    c["intensity"] += (target - c["intensity"]) * (1.0 - math.exp(-dt / _INTENSITY_S))
    kick = snare = hat = 0.0
    c["since_hit"] += dt
    if ctx.onsets and not ctx.silent:
        strength = min(1.0, max(0.3, float(ctx.onset_strength)))
        drums = ctx.drums or {}
        which = max(("kick", "snare", "hat"), key=lambda k: float(drums.get(k, 0.0)))
        if which == "snare" and float(drums.get("snare", 0.0)) > _DRUM:
            snare = strength
        elif which == "hat" and float(drums.get("hat", 0.0)) > _DRUM:
            hat = strength
        else:
            kick = strength
        c["since_hit"] = 0.0
    if ctx.tempo_bpm > 0.0:
        pulse = (1.0 - phase) ** 2
    else:
        pulse = math.exp(-c["since_hit"] / 0.25)
    return SimpleNamespace(kick=kick, snare=snare, hat=hat, beat=beat, down=beat and bar_beat == 0,
                           phase=phase, bar_beat=bar_beat, beat_s=beat_s, pulse=pulse,
                           intensity=c["intensity"], section=section, drop=drop, bar=c["bar"],
                           sixteenth=c["beats"] * 4 + int(phase * 4) if ctx.tempo_bpm > 0.0 else int(ctx.t * 8))
