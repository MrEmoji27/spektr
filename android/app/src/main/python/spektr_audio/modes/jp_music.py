"""The JP family's music machines: five pieces of hardware the song plays."""
from __future__ import annotations

import numpy as np

from ..audio.drums import named
from ..render import SPACE, pack_octant_bits
from . import Ctx, empty, mode
from .jp import _LED, _OFF, _PEAK, _TRAIL, recede_index, zone

_STEPS = 16

_ROWS = (("hat", 0.95), ("snare", 0.65), ("kick", 0.35))

_LEVEL_FLOOR = 0.08

_SURE = 0.4

_IDLE_BAR_S = 2.0

_FLASH_S = 0.06


def _playhead(ctx: Ctx, st: dict) -> tuple[float, bool, bool]:
    """Where the playhead is across the bar, 0..1; whether that is the bar (step one is known); and whether there is a beat at all."""
    if ctx.bar_confidence >= _SURE and ctx.tempo_bpm > 0.0:
        return float(ctx.bar_phase) % 1.0, True, True
    if ctx.tempo_bpm > 0.0:
        if ctx.beat_phase < st["last_beat"] - 0.5:
            st["count"] = (st["count"] + 1) % 4
        st["last_beat"] = ctx.beat_phase
        return (st["count"] + float(ctx.beat_phase)) / 4.0, False, True
    st["idle"] = (st["idle"] + max(ctx.dt, 0.0) / _IDLE_BAR_S) % 1.0
    return st["idle"], False, False


_PITCHES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

_NOTE_SHARE = 0.6
_NOTE_MAX = 3

_KEY_SURE = 0.5


def _notes(ctx: Ctx) -> list[int]:
    """The pitch classes sounding now, loudest first; none in silence."""
    if ctx.silent:
        return []
    chroma = np.asarray(ctx.chroma, dtype=np.float32)
    top = float(chroma.max()) if chroma.size else 0.0
    if top <= 0.0:
        return []
    order = np.argsort(chroma)[::-1][:_NOTE_MAX]
    return [int(p) for p in order if chroma[p] >= _NOTE_SHARE * top]


def _pitch_heat(p: int) -> float:
    """Where pitch class ``p`` sits on the theme's ramp: C low, B high."""
    return 0.25 + 0.7 * p / 11.0


def _tonic(ctx: Ctx) -> int | None:
    """The key's tonic as a pitch class, when the key is known well enough."""
    if not ctx.key or ctx.key_uncertain or ctx.key_confidence < _KEY_SURE:
        return None
    name = ctx.key.split()[0]
    return _PITCHES.index(name) if name in _PITCHES else None


def _text(codes, cidx, row: int, col: int, s: str, colour: int) -> None:
    """Write ``s`` into the frame at ``row``, ``col``, clipped to the frame."""
    h, w = codes.shape
    if not 0 <= row < h:
        return
    for i, ch in enumerate(s):
        c = col + i
        if 0 <= c < w and ch != " ":
            codes[row, c] = ord(ch)
            cidx[row, c] = colour


_PADS = 8

_PAD_TAU = 0.12

_SHOW_SPEED = 12.0

_SHOWS = 16

_SHOW_REACH = {"ring": 5.5, "square": 4.5, "cross": 8.0, "x": 8.0, "wipe": 15.0}

_DOUBLE_AT = 0.85
_DOUBLE_S = 0.1

_GRID_R, _GRID_C = np.mgrid[0:_PADS, 0:_PADS]
_MID = (_PADS - 1) / 2
_FROM_CENTRE = np.hypot(_GRID_R - _MID, _GRID_C - _MID)
_SQUARE = np.maximum(np.abs(_GRID_R - _MID), np.abs(_GRID_C - _MID))

_CORNERS = ((0, 0), (0, _PADS - 1), (_PADS - 1, _PADS - 1), (_PADS - 1, 0))

_RING_OF = np.minimum(_FROM_CENTRE.astype(int), 3)
_AMBIENT = 0.45
_BACKSTOP_GAP = 0.15
_BACKSTOP_MERGE = 0.12
_BACKSTOP_AMP = 0.5
_FLUX_HIT = 0.45
_FLUX_GAP = 0.09
_BREATH = 0.5


def _pad_gaps(rows: int, w: int) -> tuple[int, int]:
    """The Sequencer's gutters between pads, in text cells."""
    return 1 if rows >= 2 + _PADS * 2 + (_PADS - 1) else 0, 2 if w >= 60 else 1


def _pad_size(rows: int, w: int) -> tuple[int, int]:
    """The Sequencer's pad in text cells at this size: tall, and about square on a cell."""
    gr, gc = _pad_gaps(rows, w)
    pad_h = (rows - 2 - gr * (_PADS - 1)) // _PADS
    return pad_h, min((w - gc * (_PADS - 1)) // _PADS, 2 * pad_h + 2)


def _pad_geometry(n_r: int, n_c: int) -> dict:
    """Distances and layout for an ``n_r`` by ``n_c`` pad grid."""
    gr, gc = np.mgrid[0:n_r, 0:n_c]
    mr, mc = (n_r - 1) / 2, (n_c - 1) / 2
    centre = np.hypot(gr - mr, gc - mc)
    scale = _PADS / max(n_r, n_c)
    return {
        "rows": n_r, "cols": n_c, "r": gr, "c": gc, "centre": centre,
        "square": np.maximum(np.abs(gr - mr), np.abs(gc - mc)),
        "ring_of": np.minimum((centre * scale).astype(int), 3),
        "reach": {k: v / scale for k, v in _SHOW_REACH.items()},
        "corners": ((0, 0), (0, n_c - 1), (n_r - 1, n_c - 1), (n_r - 1, 0)),
    }


def _show_front(kind: str, r: int, c: int, reach: float, geo: dict) -> np.ndarray:
    """The pads a show lights at ``reach`` pads from where it began."""
    if kind == "ring":
        return np.abs(geo["centre"] - reach) < 0.75
    if kind == "square":
        return np.abs(geo["square"] - 0.5 - reach) < 0.5
    dr, dc = np.abs(geo["r"] - r), np.abs(geo["c"] - c)
    if kind == "cross":
        return ((dr == 0) | (dc == 0)) & (np.maximum(dr, dc) <= reach)
    if kind == "x":
        return (dr == dc) & (dr <= reach)
    return np.abs((dr + dc) - reach) < 0.75


_GEO8 = _pad_geometry(_PADS, _PADS)

def _pads_state(geo: dict, seed: int) -> dict:
    shape = (geo["rows"], geo["cols"])
    return {
        "glow": np.zeros(shape), "heat": np.zeros(shape),
        "shows": [], "rng": np.random.default_rng(seed), "snares": 0, "wipes": 0,
        "last": 0.0, "count": 0, "last_beat": 0.0, "idle": 0.0,
        "hit_t": -9.0, "backstop_t": -9.0, "flux_t": -9.0, "beat_prev": 0.0,
        "flux_prev": 0.0, "beats": 0,
    }


def _pads_step(ctx: Ctx, st: dict, geo: dict) -> tuple:
    """Advance the pads a frame, every hit launching its show: front, phase, known, beating."""
    n_r, n_c = geo["rows"], geo["cols"]
    before = st["last"]
    phase, known, beating = _playhead(ctx, st)
    st["last"] = phase
    st["glow"] *= np.exp(-max(ctx.dt, 0.0) / _PAD_TAU)
    glow, heat, rng = st["glow"], st["heat"], st["rng"]
    front = np.zeros((n_r, n_c), bool)

    def paint(mask, amp, h):
        on = mask & (amp >= glow)
        glow[on] = amp
        heat[on] = h
        front[mask] = True

    def launch(kind, r, c, amp, h, delay=0.0):
        if len(st["shows"]) >= _SHOWS:
            st["shows"].pop(0)
        st["shows"].append((kind, r, c, ctx.t + delay, amp, h))

    heats = dict(_ROWS)
    merged = ctx.onsets and ctx.t - st["backstop_t"] < _BACKSTOP_MERGE
    if ctx.onsets:
        st["hit_t"] = ctx.t
    if ctx.onsets and not merged:
        amp = 0.55 + 0.45 * min(1.0, float(ctx.onset_strength))
        hit = named(ctx.drums or {})
        for name in hit or ["?"]:
            h = heats.get(name, 0.8)
            if name == "hat":
                n = 2 + int(2 * amp)
                mask = np.zeros((n_r, n_c), bool)
                mask.flat[rng.choice(n_r * n_c, n, replace=False)] = True
                paint(mask, amp, h)
                continue
            if name == "kick":
                kind, r, c = "ring", 0, 0
            elif name == "snare":
                kind = ("cross", "x")[st["snares"] % 2]
                st["snares"] += 1
                if n_r == n_c:
                    r, c = (int(v) for v in rng.integers(0, n_r, 2))
                else:
                    r, c = int(rng.integers(0, n_r)), int(rng.integers(0, n_c))
            else:
                kind = "wipe"
                r, c = geo["corners"][st["wipes"] % 4]
                st["wipes"] += 1
            launch(kind, r, c, amp, h)
            if amp >= _DOUBLE_AT:
                launch(kind, r, c, amp * 0.8, h, _DOUBLE_S)
    if beating and not ctx.silent and phase < before - 0.5:
        launch("square", 0, 0, 1.0, 1.0)

    wrapped = ctx.tempo_bpm > 0.0 and ctx.beat_phase < st["beat_prev"] - 0.5
    st["beat_prev"] = ctx.beat_phase
    if wrapped and not ctx.silent and ctx.t - st["hit_t"] > _BACKSTOP_GAP:
        st["beats"] += 1
        amp = _BACKSTOP_AMP + 0.3 * min(1.0, 2.0 * float(ctx.energy))
        count = ctx.beat_in_bar if ctx.beat_in_bar is not None else st["beats"]
        if count % 2:
            launch("ring", 0, 0, amp, heats["kick"])
        else:
            r, c = int(rng.integers(0, n_r)), int(rng.integers(0, n_c))
            launch(("cross", "x")[st["snares"] % 2], r, c, amp, heats["snare"])
            st["snares"] += 1
        st["backstop_t"] = ctx.t

    flux = float(ctx.flux)
    quiet_for = ctx.t - max(st["hit_t"], st["backstop_t"], st["flux_t"])
    if (not ctx.onsets and flux > _FLUX_HIT and flux > 1.4 * st["flux_prev"]
            and quiet_for > _FLUX_GAP):
        mask = np.zeros((n_r, n_c), bool)
        mask.flat[rng.choice(n_r * n_c, min(n_r * n_c, 1 + int(2 * flux)), replace=False)] = True
        paint(mask, 0.35 + 0.4 * flux, heats["hat"])
        st["flux_t"] = ctx.t
    st["flux_prev"] = flux

    if not ctx.silent:
        rings = np.array([ctx.range(k / 4, (k + 1) / 4) for k in range(4)])
        breath = rings[geo["ring_of"]] * _BREATH
        up = breath > glow
        glow[up] = breath[up]
        heat[up] = 0.25 + 0.35 * breath[up]

    alive = []
    for show in st["shows"]:
        kind, r, c, born, amp, h = show
        reach = (ctx.t - born) * _SHOW_SPEED
        if reach > geo["reach"][kind]:
            continue
        if reach >= 0.0:
            paint(_show_front(kind, r, c, reach, geo), amp, h)
        alive.append(show)
    st["shows"] = alive
    return front, phase, known, beating



@mode("JP Sequencer", group="jp",
      blurb="a grid of light-up pads: every drum plays its own light show across it")
def jp_sequencer(ctx: Ctx):
    """Eight by eight pads, and a light show for every hit."""
    rows, w = ctx.h, ctx.w
    gr, gc = _pad_gaps(rows, w)
    pad_h, pad_w = _pad_size(rows, w)
    if pad_h < 1 or pad_w < 1:
        return empty(w, rows)

    st = ctx.scratch("jp_pads", lambda: _pads_state(_GEO8, 8))
    front, phase, known, beating = _pads_step(ctx, st, _GEO8)
    glow, heat = st["glow"], st["heat"]

    codes = np.full((rows, w), SPACE, dtype=np.int32)
    recede = recede_index(ctx.palette)
    cidx = np.full((rows, w), recede, dtype=np.int32)
    hot = int(np.asarray(ctx.ramp(np.float32(1.0))))
    colour = np.asarray(ctx.ramp((heat * (0.35 + 0.65 * glow)).astype(np.float32)))
    rings = np.array([ctx.range(k / 4, (k + 1) / 4) for k in range(4)])
    ambient = (rings[_RING_OF] > _AMBIENT) & (not ctx.silent)
    grid_w = _PADS * pad_w + gc * (_PADS - 1)
    grid_h = _PADS * pad_h + gr * (_PADS - 1)
    x0 = (w - grid_w) // 2
    y0 = 2 + (rows - 2 - grid_h) // 2

    for r in range(_PADS):
        top = y0 + r * (pad_h + gr)
        for c in range(_PADS):
            left = x0 + c * (pad_w + gc)
            cells = (slice(top, top + pad_h), slice(left, left + pad_w))
            g = glow[r, c]
            if front[r, c] or g > 0.55:
                codes[cells] = _LED
            elif g > 0.25:
                codes[cells] = _PEAK
            elif g > 0.08:
                codes[top + pad_h - 1, left:left + pad_w] = _TRAIL
            elif ambient[r, c]:
                codes[top + pad_h - 1, left:left + pad_w] = _TRAIL
                continue
            else:
                codes[top + (pad_h - 1) // 2, left + pad_w // 2] = _OFF
                continue
            cidx[cells] = hot if front[r, c] else int(colour[r, c])

    eighth = int(phase * _PADS) % _PADS
    warm = int(np.asarray(ctx.ramp(np.float32(0.8))))
    for c in range(_PADS):
        mid = x0 + c * (pad_w + gc) + pad_w // 2
        here = c == eighth
        codes[y0 - 2, mid] = (_LED if beating else _TRAIL) if here else _OFF
        cidx[y0 - 2, mid] = (hot if c == 0 and known else warm) if here else recede
    return codes, cidx


_QUALITIES = (
    ("", (0, 4, 7)), ("m", (0, 3, 7)), ("5", (0, 7)),
    ("7", (0, 4, 7, 10)), ("m7", (0, 3, 7, 10)), ("maj7", (0, 4, 7, 11)),
    ("dim", (0, 3, 6)), ("sus4", (0, 5, 7)),
)


def _templates() -> tuple[np.ndarray, list[tuple[int, str]]]:
    rows, names = [], []
    for suffix, steps in _QUALITIES:
        for root in range(12):
            t = np.zeros(12, np.float32)
            t[[(root + s) % 12 for s in steps]] = 1.0
            rows.append(t / np.linalg.norm(t))
            names.append((root, suffix))
    return np.stack(rows), names


_CHORD_T, _CHORD_NAMES = _templates()

_CHORD_FIT = 0.75

_CHORD_HOLD_S = 0.35

_CHROMA_TAU = 0.2

_CHORD_MARGIN = 0.03

_CHORD_NEW_S = 0.25

_HISTORY = 4

_FONT = {
    "A": (".#.", "#.#", "###", "#.#", "#.#"),
    "B": ("##.", "#.#", "##.", "#.#", "##."),
    "C": (".##", "#..", "#..", "#..", ".##"),
    "D": ("##.", "#.#", "#.#", "#.#", "##."),
    "E": ("###", "#..", "##.", "#..", "###"),
    "F": ("###", "#..", "##.", "#..", "#.."),
    "G": (".##", "#..", "#.#", "#.#", ".##"),
    "N": ("#..#", "##.#", "#.##", "#..#", "#..#"),
    "#": ("#.#", "###", "#.#", "###", "#.#"),
    "m": (".....", ".....", "####.", "#.#.#", "#.#.#"),
    "a": ("...", "...", ".##", "#.#", ".##"),
    "j": ("..#", "...", "..#", "..#", "##."),
    "d": ("..#", "..#", ".##", "#.#", ".##"),
    "i": ("#", ".", "#", "#", "#"),
    "s": ("...", ".##", "#..", "..#", "##."),
    "u": ("...", "...", "#.#", "#.#", ".##"),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "##.", "..#", "##."),
    "7": ("###", "..#", ".#.", ".#.", ".#."),
    ".": (".", ".", ".", ".", "#"),
}

_WIDEST = "C#maj7"

_WHITE = (0, 2, 4, 5, 7, 9, 11)
_BLACK = {1: 0, 3: 1, 6: 3, 8: 4, 10: 5}


def _bitmap(text: str) -> np.ndarray:
    """``text`` in the display font, one pixel a cell, a pixel's gap between."""
    cols = []
    for i, ch in enumerate(text):
        g = np.array([[p == "#" for p in row] for row in _FONT[ch]], bool)
        if i:
            cols.append(np.zeros((5, 1), bool))
        cols.append(g)
    return np.hstack(cols) if cols else np.zeros((5, 0), bool)


def _half_blocks(bm: np.ndarray) -> np.ndarray:
    """A bitmap as half-block characters, two pixel rows to a screen row."""
    if bm.shape[0] % 2:
        bm = np.vstack((bm, np.zeros((1, bm.shape[1]), bool)))
    top, bot = bm[0::2], bm[1::2]
    out = np.full(top.shape, SPACE, np.int32)
    out[top & bot] = ord("█")
    out[top & ~bot] = ord("▀")
    out[~top & bot] = ord("▄")
    return out


def _chord_name(root: int, suffix: str) -> str:
    return _PITCHES[root] + suffix


@mode("JP Chords", group="jp", after="JP Sequencer",
      blurb="a synth's chord display: the chord it hears in big letters, lit on a keyboard, and the ones before it")
def jp_chords(ctx: Ctx):
    """The chord the music is playing, the way a synth's display shows it."""
    rows, w = ctx.h, ctx.w
    widest = _bitmap(_WIDEST).shape[1]
    kb_rows = 3 if rows >= 20 else 2
    room = rows - kb_rows - 6
    scale = max(1, min((w - 4) // widest, (room * 2) // 5))
    big = (5 * scale + 1) // 2
    kw = max(2, min(7, (w - 10) // 7))
    if room < 3 or w < widest + 4 or 7 * (kw + 1) - 1 > w:
        return empty(w, rows)

    st = ctx.scratch("jp_chords", lambda: {
        "chroma": np.zeros(12, np.float32), "chord": None, "since": 0.0,
        "cand": None, "hist": [], "hit": -99.0, "changed": -99.0,
    })
    dt = max(ctx.dt, 0.0)
    heard = np.zeros(12, np.float32) if ctx.silent else np.asarray(ctx.chroma, np.float32)
    k = 1.0 - np.exp(-dt / _CHROMA_TAU) if dt else 1.0
    st["chroma"] += (heard - st["chroma"]) * np.float32(k)
    c = st["chroma"]
    norm = float(np.linalg.norm(c))
    best = None
    if norm > 0.05:
        fit = _CHORD_T @ (c / norm)
        i = int(np.argmax(fit))
        if fit[i] >= _CHORD_FIT:
            best = _CHORD_NAMES[i]
            now = st["chord"]
            if now is not None and best != now \
                    and fit[i] < fit[_CHORD_NAMES.index(now)] + _CHORD_MARGIN:
                best = now
    if best != st["chord"]:
        if best != st["cand"]:
            st["cand"], st["since"] = best, ctx.t
        if ctx.t - st["since"] >= _CHORD_HOLD_S or st["chord"] is None:
            if st["chord"] is not None and st["hist"][-1:] != [st["chord"]]:
                st["hist"] = (st["hist"] + [st["chord"]])[-_HISTORY:]
            st["chord"] = best
            if best is not None:
                st["changed"] = ctx.t
    else:
        st["cand"] = best
    if ctx.onsets:
        st["hit"] = ctx.t

    codes = np.full((rows, w), SPACE, dtype=np.int32)
    recede = recede_index(ctx.palette)
    cidx = np.full((rows, w), recede, dtype=np.int32)
    hot = int(np.asarray(ctx.ramp(np.float32(1.0))))
    colours = [int(np.asarray(ctx.ramp(np.float32(_pitch_heat(p))))) for p in range(12)]
    kb_w = 7 * (kw + 1) - 1
    y = (rows - (big + kb_rows + 6)) // 2
    name_top = y
    line_row = name_top + big
    kb_top = line_row + 2
    labels, foot = kb_top + kb_rows, kb_top + kb_rows + 2
    kx = (w - kb_w) // 2

    chord = st["chord"]
    text = _chord_name(*chord) if chord else "N.C."
    bm = _bitmap(text).repeat(scale, axis=0).repeat(scale, axis=1)
    glyphs = _half_blocks(bm)
    gh, gw = glyphs.shape
    x = (w - gw) // 2
    ink = glyphs != SPACE
    codes[name_top:name_top + gh, x:x + gw][ink] = glyphs[ink]
    fresh = ctx.t - st["changed"] < _CHORD_NEW_S
    colour = recede if chord is None else (hot if fresh else colours[chord[0]])
    cidx[name_top:name_top + gh, x:x + gw][ink] = colour

    level = 0.0 if ctx.silent else min(1.0, float(ctx.range(0.0, 1.0)) * 1.6)
    half = round(level * kb_w / 2)
    if half:
        mid = kx + kb_w // 2
        codes[line_row, mid - half:mid + half] = ord("▔")
        out = np.abs(np.arange(-half, half) + 0.5) / (kb_w / 2)
        hit = ctx.t - st["hit"] < _FLASH_S * 2
        cidx[line_row, mid - half:mid + half] = hot if hit else np.asarray(
            ctx.ramp(zone(out)))

    tones = set()
    if chord:
        root, suffix = chord
        tones = {(root + s) % 12 for s in dict(_QUALITIES)[suffix]}
    upper = kb_rows - 1
    bw = max(1, kw // 2) | 1

    def key_ink(p: int, unlit: int) -> tuple[int, int]:
        if p in tones:
            return ord("█"), hot if p == chord[0] else colours[p]
        return unlit, recede

    centres = {}
    for i, p in enumerate(_WHITE):
        left = kx + i * (kw + 1)
        ch, col = key_ink(p, ord("░"))
        codes[kb_top:kb_top + kb_rows, left:left + kw] = ch
        cidx[kb_top:kb_top + kb_rows, left:left + kw] = col
        centres[p] = left + kw // 2
    for p, after in _BLACK.items():
        mid = kx + (after + 1) * (kw + 1) - 1
        left = mid - bw // 2
        ch, col = key_ink(p, SPACE)
        codes[kb_top:kb_top + upper, left:left + bw] = ch
        cidx[kb_top:kb_top + upper, left:left + bw] = col
        centres[p] = mid

    for p in sorted(tones, key=lambda p: centres[p]):
        _text(codes, cidx, labels, centres[p] - (len(_PITCHES[p]) - 1) // 2,
              _PITCHES[p], colours[p])

    key = f"key of {ctx.key}" if _tonic(ctx) is not None and ctx.key else ""
    names = [_chord_name(*h) for h in st["hist"]]
    line = "  ".join(names)
    while names and len(line) + len(key) + 3 > kb_w:
        names = names[1:]
        line = "  ".join(names)
    _text(codes, cidx, foot, kx, line, recede)
    _text(codes, cidx, foot, kx + kb_w - len(key), key, recede)
    return codes, cidx


_GROUP_HEAT = (0.3, 0.5, 0.7, 0.95)

_DRUM_LETTER = ("H", "S", "K")


@mode("JP Panel", group="jp", after="JP Chords",
      blurb="a drum machine's front panel: sixteen pads, a running light, and the drums lighting the pads they land on")
def jp_panel(ctx: Ctx):
    """One row of sixteen big pads, a light chasing across them once a bar."""
    rows, w = ctx.h, ctx.w
    gap = 1
    pad_w = (w - gap * (_STEPS - 1)) // _STEPS
    if rows < 8 or pad_w < 2:
        return empty(w, rows)
    pad_h = min(12, rows - 8) if rows >= 11 else rows - 6
    boxed = pad_w >= 3 and pad_h >= 3

    st = ctx.scratch("jp_panel", lambda: {
        "cur": np.zeros((len(_ROWS), _STEPS), np.float32),
        "prev": np.zeros((len(_ROWS), _STEPS), np.float32),
        "flash": np.full(_STEPS, -99.0),
        "last": 0.0, "count": 0, "last_beat": 0.0, "idle": 0.0,
    })
    phase, known, beating = _playhead(ctx, st)
    if phase < st["last"] - 0.5:
        st["prev"] = st["cur"].copy()
        st["cur"][:] = 0.0
    st["last"] = phase
    step = int(phase * _STEPS) % _STEPS

    if ctx.onsets:
        strength = 0.55 + 0.45 * min(1.0, float(ctx.onset_strength))
        hit = named(ctx.drums or {})
        for r, (name, _) in enumerate(_ROWS):
            if name in hit:
                st["cur"][r, step] = max(st["cur"][r, step], strength)
                st["flash"][step] = ctx.t

    codes = np.full((rows, w), SPACE, dtype=np.int32)
    recede = recede_index(ctx.palette)
    cidx = np.full((rows, w), recede, dtype=np.int32)
    hot = int(np.asarray(ctx.ramp(np.float32(1.0))))
    drum_c = [int(np.asarray(ctx.ramp(np.float32(heat)))) for _, heat in _ROWS]
    group_c = [int(np.asarray(ctx.ramp(np.float32(g)))) for g in _GROUP_HEAT]
    x0 = (w - (pad_w * _STEPS + gap * (_STEPS - 1))) // 2
    x1 = x0 + pad_w * _STEPS + gap * (_STEPS - 1)
    level = min(1.0, float(ctx.range(0.0, 1.0)))
    y = (rows - (6 + pad_h)) // 2
    disp, lamp, pad_top = y, y + 2, y + 3
    label, numbers = pad_top + pad_h, pad_top + pad_h + 1

    tempo = f"TEMPO {ctx.tempo_bpm:3.0f}" if ctx.tempo_bpm > 0.0 else "TEMPO ---"
    _text(codes, cidx, disp, x0, tempo, hot if beating else recede)
    if _tonic(ctx) is not None and ctx.key:
        key = ctx.key.upper()
        _text(codes, cidx, disp, (x0 + x1 - len(key)) // 2, key, group_c[2])
    beat = int(phase * 4) % 4
    for b in range(4):
        c = x1 - 1 - (3 - b) * 2
        on = beating and b == beat
        codes[disp, c] = _LED if on else _OFF
        cidx[disp, c] = (hot if b == 0 and known else group_c[b]) if on else recede

    for s in range(_STEPS):
        left = x0 + s * (pad_w + gap)
        right = left + pad_w - 1
        mid = left + pad_w // 2
        tab = group_c[s // 4]
        here = s == step

        codes[lamp, mid] = (_LED if beating else _TRAIL) if here else _OFF
        cidx[lamp, mid] = hot if here else recede

        foot = pad_top + pad_h - 1
        if boxed:
            codes[pad_top, left + 1:right] = ord("─")
            codes[foot, left + 1:right] = ord("─")
            codes[pad_top + 1:foot, left] = ord("│")
            codes[pad_top + 1:foot, right] = ord("│")
            codes[pad_top, left], codes[pad_top, right] = ord("┌"), ord("┐")
            codes[foot, left], codes[foot, right] = ord("└"), ord("┘")
            cidx[pad_top:foot, left:right + 1] = hot if here else recede
            r0, r1, c0, c1 = pad_top + 1, foot, left + 1, right
        else:
            codes[foot, left:right + 1] = ord("▔")
            r0, r1, c0, c1 = pad_top, foot, left, right + 1
        cidx[foot, left:right + 1] = tab

        written = [r for r in range(len(_ROWS)) if st["cur"][r, s] > 0.0]
        if written:
            flash = (ctx.t - st["flash"][s]) < _FLASH_S * 2
            span = r1 - r0
            for i, r in enumerate(written):
                a = r0 + span * i // len(written)
                b = r0 + span * (i + 1) // len(written)
                codes[a:b, c0:c1] = _LED
                cidx[a:b, c0:c1] = hot if flash else drum_c[r]
        else:
            last = [r for r in range(len(_ROWS)) if st["prev"][r, s] > 0.0]
            if last and r1 > r0:
                codes[r1 - 1, c0:c1] = _TRAIL
                cidx[r1 - 1, c0:c1] = drum_c[last[-1]]
            if here and level > _LEVEL_FLOOR and r1 > r0:
                up = max(1, round(level * (r1 - r0)))
                codes[r1 - up:r1, c0:c1] = _PEAK
                cidx[r1 - up:r1, c0:c1] = np.asarray(ctx.ramp(
                    np.linspace(min(1.0, 0.2 + 0.8 * level), 0.2, up, dtype=np.float32)))[:, None]

        letters = "".join(_DRUM_LETTER[r] for r in written)[:pad_w]
        for i, ch in enumerate(letters):
            _text(codes, cidx, label, mid - len(letters) // 2 + i, ch,
                  drum_c[_DRUM_LETTER.index(ch)])
        num = str(s + 1)
        _text(codes, cidx, numbers, mid - (len(num) - 1) // 2, num,
              tab if s % 4 == 0 else recede)
    return codes, cidx


_COLS_PER_BEAT = 8
_FREE_BPM = 120.0

_LANE_NAMES = ("HAT", "SNR", "KCK")


@mode("JP Tracker", group="jp", after="JP Panel",
      blurb="the song scrolling past like a tracker: the notes on top, the drums in their lanes, the beats marked")
def jp_tracker(ctx: Ctx):
    """A timeline running right to left, the present at the right edge."""
    rows, w = ctx.h, ctx.w
    gutter = 4 if w >= 40 else 0
    n = w - gutter
    lane_h = 2 if rows >= 24 else 1
    roll = rows - (3 * lane_h + 2) - 1
    if n < 8 or roll < 6:
        return empty(w, rows)

    st = ctx.scratch("jp_tracker", lambda: {
        "notes": np.zeros((12, n), np.float32),
        "drums": np.zeros((len(_ROWS), n), np.float32),
        "grid": np.zeros(n, np.int8),
        "acc": 0.0, "beat": 0.0, "bar": 0.0,
    })
    bpm = ctx.tempo_bpm if ctx.tempo_bpm > 0.0 else _FREE_BPM
    st["acc"] += max(ctx.dt, 0.0) * bpm / 60.0 * _COLS_PER_BEAT
    k = min(int(st["acc"]), n)
    st["acc"] -= int(st["acc"])
    if k:
        for key in ("notes", "drums", "grid"):
            st[key] = np.roll(st[key], -k, axis=-1)
            st[key][..., -k:] = 0

    level = min(1.0, 0.45 + 1.5 * float(ctx.energy))
    for i, p in enumerate(_notes(ctx)):
        st["notes"][p, -1] = max(st["notes"][p, -1], level * (1.0 if i == 0 else 0.7))
    if ctx.onsets:
        strength = 0.55 + 0.45 * min(1.0, float(ctx.onset_strength))
        hit = named(ctx.drums or {})
        for r, (name, _) in enumerate(_ROWS):
            if name in hit:
                st["drums"][r, -1] = max(st["drums"][r, -1], strength)
    if ctx.tempo_bpm > 0.0:
        if ctx.beat_phase < st["beat"] - 0.5:
            st["grid"][-1] = max(st["grid"][-1], 1)
        if ctx.bar_confidence >= _SURE and ctx.bar_phase < st["bar"] - 0.5:
            st["grid"][-1] = 2
    st["beat"], st["bar"] = float(ctx.beat_phase), float(ctx.bar_phase)

    codes = np.full((rows, w), SPACE, dtype=np.int32)
    recede = recede_index(ctx.palette)
    cidx = np.full((rows, w), recede, dtype=np.int32)
    body_c = codes[:, gutter:]
    body_i = cidx[:, gutter:]
    beat_cols = st["grid"] == 1
    bar_cols = st["grid"] == 2

    tonic = _tonic(ctx)
    for p in range(12):
        line = round((11 - p) * (roll - 1) / 11)
        colour = int(np.asarray(ctx.ramp(np.float32(_pitch_heat(p)))))
        v = st["notes"][p]
        body_c[line, beat_cols] = _OFF
        body_c[line, v > 0.2] = _PEAK
        body_c[line, v > 0.5] = _LED
        body_i[line, v > 0.2] = colour
        if gutter:
            _text(codes, cidx, line, 0, _PITCHES[p], colour if p == tonic else recede)

    for r, (_, heat) in enumerate(_ROWS):
        top = roll + 1 + r * (lane_h + 1)
        colour = int(np.asarray(ctx.ramp(np.float32(heat))))
        v = st["drums"][r]
        shown = np.maximum(v, np.concatenate((v[1:], [0.0]))) > 0.0
        body_c[top + lane_h - 1, beat_cols] = _OFF
        body_c[top:top + lane_h, shown] = _LED
        body_i[top:top + lane_h, shown] = colour
        if gutter:
            _text(codes, cidx, top + lane_h - 1, 0, _LANE_NAMES[r], recede)

    body_c[(body_c == SPACE) & bar_cols[None, :]] = ord("│")
    return codes, cidx


_WALL_MIN_W = 8
_WALL_MIN_H = 5

#: An LED at or under this glow is off: the hardware is dark, not black. The
#: field is read against it, so this is also how much of the wall is lit.
_WALL_DOT = 0.05
#: How much of the spectrum the wall shows between shows, and the floor under
#: it: a wall with the music on is lit from the foot up as far as the spectrum
#: reaches, and never entirely out.
_WALL_BREATH = 1.0
_WALL_FLOOR_LIT = 0.06
#: The slow wave through the field, as a share of the field it rides on: enough
#: to read as a wave crossing the wall, not enough to put the wall out.
_WALL_WAVE_LIT = 0.3
#: What the wall keeps lit behind a show's front, as a share of it, and the
#: colour it keeps there as a share of the front's.
_WALL_WASH = 0.5
_WALL_WASH_HEAT = 0.75
#: How a show dims as it travels: the exponent on the life it has left.
_WALL_FADE = 0.5
#: Half a travelling show's rim, in LED pitches.
_WALL_BAND = 1.5
#: Half a wipe's bar, in LED rows or columns.
_WALL_LINE = 1.2
#: Half the cross's arms, in LEDs.
_WALL_ARM = 1.5
#: Spokes in a spokes show, and how many LEDs the twinkle keeps in three.
_WALL_ARMS = 8
_WALL_TWINKLE = 3
#: The checker's blocks, in LEDs a side.
_WALL_CHECK = 2
#: One LED in this many is lit while the music is off: the idle lattice.
_WALL_IDLE = 4
_WALL_IDLE_HEAT = 0.25

#: Where the wall's own colour sits on the ramp: a floor, the span the spectrum
#: covers across it, how far the section's mood pushes it, and how far the slow
#: wave moves each row's colour. A show always sits above all of this, which is
#: what makes it read as a show on the wall rather than as more wall.
_WALL_LOW = 0.03
_WALL_SPAN = 0.46
_WALL_TINT = {"calm": -0.08, "build": 0.0, "hit": 0.0, "peak": 0.06, "break": -0.10}
_WALL_TWINKLE_HEAT = 0.07

#: The playhead along the top edge: how bright, and how wide a share of the
#: wall its light is.
_WALL_LAMP = 0.8
_WALL_LAMP_W = 0.06

#: A show's life with no tempo to pace it to, in seconds, and the bounds on a
#: paced one: a 300 BPM beat is 0.2 s, and past about 54 BPM a show is over
#: long before the next beat arrives.
_WALL_LIFE_S = 0.5
_WALL_MIN_LIFE_S = 0.2
_WALL_MAX_LIFE_S = 0.9
#: A flash lives this long: it is a hit, not a wave.
_WALL_FLASH_S = 0.2
#: Two events this close are the same beat (the detector reports accents tens
#: of milliseconds late), and do not start two shows.
_WALL_MERGE_S = 0.15
#: The onset strength, as the hit strength the rest of the family uses, at
#: which a hit plays the whole wall rather than a share of it.
_WALL_FULL = 0.8
#: How much of the wall a soft hit's show crosses, and how bright and how long
#: it is as a share of a full one.
_WALL_SMALL = 0.45
_WALL_SOFT = 0.55
#: A build fills the wall as it goes: this share at its start, and the seconds
#: it takes to reach the whole thing. Its shows also cross in less time, so
#: the wall both widens and quickens.
_WALL_BUILD_S = 12.0
_WALL_RUSH = 0.6

#: The director's slow features: how far back the two levels lean, in seconds,
#: and the window the onset rate is counted over.
_WALL_SLOW_S = 8.0
_WALL_FAST_S = 1.0
_WALL_RATE_S = 4.0
#: Onsets a second, at the top of the rate scale; and the rates a quiet
#: passage has to stay under to count as calm.
_WALL_RATE_PEAK = 1.2
_WALL_RATE_CALM = 0.4
#: A section holds this long before the next can take it, so the wall never
#: flickers between two readings of the same stretch.
_WALL_DWELL_S = 3.0
#: Energy below this, with few onsets, is a calm passage; above this, with
#: plenty, is a peak.
_WALL_CALM = 0.1
_WALL_PEAK = 0.3
#: The fast level over the slow one by this much is a build, and under it by
#: this much, from a stretch that was loud, is a break.
_WALL_RISE = 1.18
_WALL_FALL = 0.6
_WALL_LOUD = 0.16
#: How sure the key has to be before it nudges the wall's colour, how far it
#: can nudge it, and how slowly it moves there.
_WALL_KEY_SURE = 0.7
_WALL_KEY_SPAN = 0.18
_WALL_KEY_S = 8.0

#: Where a show's own colour sits on the ramp, per section, and how many
#: seconds the slow shimmer takes to cross the wall in each: a calm passage
#: breathes about as slowly as a bar, a peak several times over.
_WALL_HEAT = {"calm": 0.42, "build": 0.62, "hit": 0.70, "peak": 0.95, "break": 0.30}
_WALL_PACE = {"calm": 8.0, "build": 4.0, "hit": 2.5, "peak": 1.4, "break": 6.0}

#: The show vocabulary. A bare beat plays the section's own list; the first
#: beat of the bar, where the bar is known, plays the downbeat list instead;
#: a hit the drums can name plays the drum's. Nothing is listed twice running
#: more than twice, which :func:`_wall_pick` enforces across all of them.
_WALL_BEATS = {
    "calm": ("ring", "ring_corner"),
    "build": ("ring", "ring_corner", "spokes", "h_wipe"),
    "hit": ("ring", "ring", "square"),
    "peak": ("ring", "square", "spokes", "cross", "ring_corner"),
    # a break is sparse: nothing plays on the beat, and only the hats, on the
    # twinkle, for as long as the section lasts.
    "break": (),
}
_WALL_DOWNS = {
    "calm": (),
    "build": ("ring", "spokes"),
    "hit": ("ring", "square"),
    "peak": ("checker", "pulse", "checker"),
    "break": (),
}
_WALL_DRUMS = {
    "kick": ("ring", "pulse"),
    "snare": ("h_wipe", "cross", "v_wipe"),
    "hat": ("sparkle",),
}
_WALL_FLASHES = ("checker", "pulse")


def _wall_layout(h: int, w: int) -> dict:
    """The wall's LED grid, one LED every second subcell, and each show's shape on it."""
    n_r, n_c = 2 * h - 1, w - 1
    rr, cc = np.arange(n_r, dtype=np.float32), np.arange(n_c, dtype=np.float32)
    row, col = rr[:, None], cc[None, :]
    mr, mc = (n_r - 1) / 2.0, (n_c - 1) / 2.0
    dr, dc = row - mr, col - mc
    # the three distance families a show reaches along: from the middle, from
    # the top-left corner, and out to the wall's edge as a square. A text cell
    # is twice as tall as it is wide and the wall puts two LED rows and one LED
    # column in a cell, so an LED pitch is square on screen and the distances
    # are plain.
    d = np.hypot(dc, dr)
    corner = np.hypot(row, col)
    sq = np.maximum(np.abs(dc), np.abs(dr))
    # the arms of a spokes show, as a share of each sector it is cut into
    u = (_WALL_ARMS * (np.arctan2(dr, dc) + np.pi) / (2 * np.pi)) % 1.0
    reach = {
        "ring": (float(d.min()), float(d.max())),
        "sparkle": (float(d.min()), float(d.max())),
        "ring_corner": (float(corner.min()), float(corner.max())),
        "square": (float(sq.min()), float(sq.max())),
        "spokes": (float(sq.min()), float(sq.max())),
        "cross": (float(sq.min()), float(sq.max())),
        "h_wipe": (0.0, float(n_r - 1)),
        "v_wipe": (0.0, float(n_c - 1)),
        # the flashes have no reach: they light the whole wall at once
        "pulse": (0.0, 1.0),
        "checker": (0.0, 1.0),
    }
    return {
        "rows": n_r, "cols": n_c, "row": row, "col": col, "dr": dr, "dc": dc,
        "d": d, "sq": sq, "corner": corner, "reach": reach,
        # the wall a shade brighter in the middle than at its corners
        "bowl": 0.7 + 0.3 * (1.0 - (d / d.max()) ** 2),
        # one LED in three of a ring, the checker's blocks, and the idle lattice
        "twinkle": (rr.astype(int)[:, None] + cc.astype(int)[None, :]) % _WALL_TWINKLE == 0,
        "checker": ((rr.astype(int)[:, None] // _WALL_CHECK)
                    + (cc.astype(int)[None, :] // _WALL_CHECK)) % 2 == 0,
        "rays": np.minimum(u, 1.0 - u) < 0.08 / _WALL_ARMS,
        "lamp_w": max(3.0, n_c * _WALL_LAMP_W),
    }


def _wall_state() -> dict:
    """The director's slow features and the section it is in, and the show in flight."""
    return {
        "slow": 0.0, "fast": 0.0, "hits": [], "section": "hit", "held": _WALL_DWELL_S,
        "hue": 0.0, "wave": 0.0, "beats": 0, "beat_prev": 0.0,
        "age": -1.0, "life": 1.0, "kind": "ring", "size": 0.0, "amp": 0.0,
        "heat": 0.0, "dir": 1, "gap": 9.0, "last": "", "run": 0,
        "last_beat": 0.0, "count": 0, "idle": 0.0,
    }


def _wall_section(ctx: Ctx, st: dict) -> str:
    """Which part of the song the wall is in, from its slow level, fast level and onset rate."""
    dt = max(ctx.dt, 0.0)
    heard = 0.0 if ctx.silent else float(ctx.energy)
    st["slow"] += (heard - st["slow"]) * (1.0 - np.exp(-dt / _WALL_SLOW_S))
    st["fast"] += (heard - st["fast"]) * (1.0 - np.exp(-dt / _WALL_FAST_S))
    st["hits"] = [t for t in st["hits"] if t > ctx.t - _WALL_RATE_S]
    if ctx.onsets:
        st["hits"].append(ctx.t)
    rate = len(st["hits"]) / _WALL_RATE_S
    slow, fast, loud = st["slow"], st["fast"], max(st["slow"], st["fast"])

    if st["section"] in ("hit", "peak", "break") and slow > _WALL_LOUD \
            and fast < slow * _WALL_FALL:
        want = "break"                      # the floor fell out of a loud stretch
    elif loud > _WALL_CALM and fast > slow * _WALL_RISE:
        want = "build"                      # the last few seconds have been rising
    elif loud > _WALL_PEAK and rate > _WALL_RATE_PEAK:
        want = "peak"
    elif loud < _WALL_CALM and rate < _WALL_RATE_CALM:
        want = "calm"
    else:
        want = "hit"                        # a steady groove
    st["held"] += dt
    if want != st["section"] and st["held"] >= _WALL_DWELL_S:
        st["section"], st["held"] = want, 0.0
    return st["section"]


def _wall_pick(st: dict, pool: tuple[str, ...]) -> str:
    """The next show from ``pool``: never the same one three times running."""
    banned = st["last"] if st["run"] > 1 and len(pool) > 1 else None
    kind = pool[0] if banned is None else next(k for k in pool if k != banned)
    st["run"] = st["run"] + 1 if kind == st["last"] else 1
    st["last"] = kind
    return kind


def _wall_show(ctx: Ctx, st: dict, lay: dict, section: str) -> None:
    """Time the show in flight, and start the next on a beat or on an accented hit."""
    dt = max(ctx.dt, 0.0)
    st["gap"] += dt
    if st["age"] >= 0.0:
        st["age"] += dt
        if st["age"] >= st["life"]:
            st["age"] = -1.0
    # the per-beat show is timed off the beat clock, not off the onsets: the
    # detector reports a beat late, and often misses one altogether.
    beat = ctx.tempo_bpm > 0.0 and ctx.beat_phase < st["beat_prev"] - 0.5
    st["beat_prev"] = float(ctx.beat_phase)
    if beat:
        st["beats"] += 1
    if ctx.silent or (not beat and not ctx.onsets):
        return

    drum = None
    if beat:
        down = ctx.beat_in_bar == 0 if ctx.beat_in_bar is not None else st["beats"] % 4 == 1
        pool = (_WALL_DOWNS[section] if down else ()) or _WALL_BEATS[section]
        size, amp = 1.0, 1.0
    else:
        hit = named(ctx.drums or {})
        if hit and hit[0] in _WALL_DRUMS:
            pool, drum = _WALL_DRUMS[hit[0]], hit[0]
        else:
            pool = _WALL_BEATS[section]
        amp = 0.55 + 0.45 * min(1.0, float(ctx.onset_strength))
        size = 1.0 if amp >= _WALL_FULL or ctx.tempo_bpm <= 0.0 else _WALL_SMALL
    if not pool or st["gap"] < _WALL_MERGE_S or (size < 1.0 and st["age"] >= 0.0):
        return

    kind = _wall_pick(st, pool)
    if kind in _WALL_FLASHES:
        life = _WALL_FLASH_S
    elif ctx.tempo_bpm > 0.0:
        life = min(_WALL_MAX_LIFE_S, max(_WALL_MIN_LIFE_S, 60.0 / ctx.tempo_bpm))
    else:
        life = _WALL_LIFE_S
    if section == "build":
        size = min(size, 0.35 + 0.65 * min(1.0, st["held"] / _WALL_BUILD_S))
        life *= _WALL_RUSH
    base = _WALL_HEAT[section]
    st.update(kind=kind, age=0.0, life=life, size=size, amp=amp, gap=0.0,
              dir=-st["dir"], heat=base if drum is None
              else 0.4 * base + 0.6 * dict(_ROWS)[drum])


def _wall_front(kind: str, reach: float, lay: dict, direction: int) -> tuple:
    """The LEDs a show lights at ``reach`` from where it began, and the ones it has passed."""
    d, sq = lay["d"], lay["sq"]
    if kind == "ring":
        front, wash = np.abs(d - reach) < _WALL_BAND, d < reach
    elif kind == "sparkle":
        # a broken ring, and a broken field behind it: the twinkle is the show,
        # so nothing it lights is whole
        front = lay["twinkle"] & (np.abs(d - reach) < _WALL_BAND)
        wash = lay["twinkle"] & (d < reach)
    elif kind == "ring_corner":
        front, wash = np.abs(lay["corner"] - reach) < _WALL_BAND, lay["corner"] < reach
    elif kind == "square":
        front, wash = np.abs(sq - reach) < _WALL_BAND, sq < reach
    elif kind == "spokes":
        front = wash = lay["rays"] & (sq <= reach)
    elif kind == "cross":
        arms = (np.abs(lay["dc"]) < _WALL_ARM) | (np.abs(lay["dr"]) < _WALL_ARM)
        front = wash = arms & (sq <= reach)
    elif kind == "h_wipe":
        y = reach if direction > 0 else lay["rows"] - 1 - reach
        front, wash = np.abs(lay["row"] - y) < _WALL_LINE, lay["row"] < y
    elif kind == "v_wipe":
        x = reach if direction > 0 else lay["cols"] - 1 - reach
        front, wash = np.abs(lay["col"] - x) < _WALL_LINE, lay["col"] < x
    elif kind == "checker":
        front = wash = lay["checker"] if direction > 0 else ~lay["checker"]
    else:                                             # a pulse: the whole wall
        front = wash = np.ones(lay["d"].shape, bool)
    # a wipe's masks are one row or one column tall; the wall is always read
    # whole, so they are spread back over it here
    return (np.broadcast_to(front, lay["d"].shape),
            np.broadcast_to(wash, lay["d"].shape))


def _wall_light(ctx: Ctx, st: dict, lay: dict, section: str, phase: float) -> tuple:
    """How lit every LED is and how hot: the show in flight, and the spectrum under it."""
    n_r, n_c = lay["rows"], lay["cols"]
    dt = max(ctx.dt, 0.0)
    if ctx.silent:
        glow = np.zeros((n_r, n_c), np.float32)
        heat = np.zeros((n_r, n_c), np.float32)
        idle = (slice(None, None, _WALL_IDLE), slice(None, None, _WALL_IDLE))
        glow[idle] = _WALL_DOT * 2.0
        heat[idle] = _WALL_IDLE_HEAT
    else:
        # the slow shimmer, quickening through a build
        rush = 1.0 + min(1.0, st["held"] / _WALL_BUILD_S)
        st["wave"] = (st["wave"] + dt / (_WALL_PACE[section] / rush)) % 1.0
        # the key nudges the wall along the ramp, and does it slowly
        if ctx.key_confidence >= _WALL_KEY_SURE:
            tonic = _tonic(ctx)
            if tonic is not None:
                st["hue"] += ((tonic / 11.0) - st["hue"]) * min(1.0, dt / _WALL_KEY_S)
        # one band a row, the bass at the foot, and a wave crossing the wall
        level = np.asarray(ctx.display_bands(n_r), np.float32)[::-1][:, None]
        shimmer = np.cos((np.arange(n_r, dtype=np.float32) / max(n_r - 1, 1)
                          + st["wave"])[:, None] * 2 * np.pi)
        glow = ((_WALL_FLOOR_LIT + (1.0 - _WALL_FLOOR_LIT) * level)
                * (1.0 - _WALL_WAVE_LIT + _WALL_WAVE_LIT * shimmer)
                * lay["bowl"] * _WALL_BREATH)
        tint = (_WALL_LOW + _WALL_SPAN * level + _WALL_TINT[section]
                + _WALL_TWINKLE_HEAT * shimmer + _WALL_KEY_SPAN * st["hue"])
        heat = None
        if st["age"] >= 0.0:
            p = min(1.0, st["age"] / st["life"])
            near, far = lay["reach"][st["kind"]]
            reach = near + (far - near) * st["size"] * p
            fade = st["amp"] * (1.0 - p) ** _WALL_FADE
            front, wash = _wall_front(st["kind"], reach, lay, st["dir"])
            lit = np.where(front, fade, np.where(wash, fade * _WALL_WASH, 0.0))
            hot = np.where(front, st["heat"], st["heat"] * _WALL_WASH_HEAT)
            over = lit > glow
            glow = np.where(over, lit, glow)
            heat = np.where(over, hot, np.broadcast_to(tint, (n_r, n_c)))

    # the playhead, running the bar along the wall's own top row of LEDs
    chase = np.clip(1.0 - np.abs(lay["col"][0] - phase * n_c) / lay["lamp_w"], 0.0, 1.0)
    lamp = _WALL_LAMP * chase
    over = lamp > glow[0]
    glow[0] = np.maximum(glow[0], lamp)
    if heat is None:
        heat = np.broadcast_to(tint, (n_r, n_c)).copy()
    heat[0] = np.where(over, _WALL_HEAT[section], heat[0])
    return glow, heat


# Withheld from 0.6.5: no @mode line, so it is in no picker, no catalogue and no count.
# Everything below still works and is tested by calling the function directly. To bring
# it back after a redesign, restore the decorator:
#   @mode("JP LED Wall", group="jp", after="JP Sequencer",
#         blurb="a wall of small LEDs: a show crosses it on every beat, and the wall changes with the song")
def jp_led_wall(ctx: Ctx):
    """A wall of small LEDs, a show on every beat, and a director that changes what the wall does."""
    w, h = ctx.w, ctx.h
    if w < _WALL_MIN_W or h < _WALL_MIN_H:
        return empty(w, h)
    lay = ctx.scratch("jp_wall_layout", lambda: _wall_layout(h, w))
    st = ctx.scratch("jp_wall", _wall_state)
    phase, _, _ = _playhead(ctx, st)
    section = _wall_section(ctx, st)
    _wall_show(ctx, st, lay, section)
    glow, heat = _wall_light(ctx, st, lay, section, phase)

    n_c = lay["cols"]
    lit = glow > _WALL_DOT
    sub = np.zeros((h * 4, w * 2), bool)
    sub[1:h * 4 - 1:2, 1:w * 2 - 1:2] = lit
    # a text cell holds LED rows 2r and 2r+1 and one LED column, and takes the
    # brighter of the two, so it is lit if either of them is; the last cell
    # holds one row, and the right-hand column is the wall's margin
    on = lit[0::2].copy()
    on[:-1] |= lit[1::2]
    hot = heat[0::2].copy()
    hot[:-1] = np.maximum(hot[:-1], heat[1::2])
    recede = recede_index(ctx.palette)
    cidx = ctx.ramp(hot)
    cidx[~on] = recede
    out = np.full((h, w), recede, dtype=np.int32)
    out[:, :n_c] = cidx
    return pack_octant_bits(sub), out
