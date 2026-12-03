"""The JP family's music machines: five pieces of hardware the song plays."""
from __future__ import annotations

import numpy as np

from ..audio.drums import named
from ..render import SPACE
from . import Ctx, empty, mode
from .jp import _LED, _OFF, _PEAK, _TRAIL, channel_levels, recede_index, stamp_meter, zone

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



#: A pad's state on the JP Sequencer, as the glyphs show it: the unlit dot, a bar along its foot
#: (fading glow, or the room's own sound), half lit, fully lit.
PAD_DOT, PAD_FOOT, PAD_HALF, PAD_FULL = 0, 1, 2, 3


def _jp_sequencer_state(ctx: Ctx):
    """One frame of the Sequencer: each pad's state (``PAD_*``) and colour, the playhead's eight
    lamps (state and colour), and the layout. None when too small. The glyphs and the tablet's GPU
    (``jp_sequencer_gpu``) both draw from this."""
    rows, w = ctx.h, ctx.w
    gr, gc = _pad_gaps(rows, w)
    pad_h, pad_w = _pad_size(rows, w)
    if pad_h < 1 or pad_w < 1:
        return None

    st = ctx.scratch("jp_pads", lambda: _pads_state(_GEO8, 8))
    front, phase, known, beating = _pads_step(ctx, st, _GEO8)
    glow, heat = st["glow"], st["heat"]

    recede = recede_index(ctx.palette)
    hot = int(np.asarray(ctx.ramp(np.float32(1.0))))
    colour = np.asarray(ctx.ramp((heat * (0.35 + 0.65 * glow)).astype(np.float32)))
    rings = np.array([ctx.range(k / 4, (k + 1) / 4) for k in range(4)])
    ambient = (rings[_RING_OF] > _AMBIENT) & (not ctx.silent)

    kind = np.full((_PADS, _PADS), PAD_DOT, np.int32)
    tint = np.full((_PADS, _PADS), recede, np.int32)
    full = front | (glow > 0.55)
    half = ~full & (glow > 0.25)
    foot = ~full & ~half & (glow > 0.08)
    kind[full], kind[half], kind[foot] = PAD_FULL, PAD_HALF, PAD_FOOT
    lit = full | half | foot
    tint[lit] = np.where(front, hot, colour)[lit]
    calm = ~lit & ambient
    kind[calm] = PAD_FOOT      # the room's own sound: a foot in the unlit colour

    eighth = int(phase * _PADS) % _PADS
    warm = int(np.asarray(ctx.ramp(np.float32(0.8))))
    lamp = np.full(_PADS, PAD_DOT, np.int32)
    lamp_c = np.full(_PADS, recede, np.int32)
    lamp[eighth] = PAD_FULL if beating else PAD_FOOT
    lamp_c[eighth] = hot if eighth == 0 and known else warm

    grid_w = _PADS * pad_w + gc * (_PADS - 1)
    grid_h = _PADS * pad_h + gr * (_PADS - 1)
    return {"rows": rows, "w": w, "gr": gr, "gc": gc, "pad_h": pad_h, "pad_w": pad_w,
            "x0": (w - grid_w) // 2, "y0": 2 + (rows - 2 - grid_h) // 2,
            "kind": kind, "tint": tint, "lamp": lamp, "lamp_c": lamp_c, "recede": recede}


#: Floats in a ``jp_sequencer_gpu`` frame: the head (16), each pad's state and colour (64 each),
#: the playhead's eight lamps (state and colour).
JP_SEQ_GPU_FLOATS = 16 + 64 + 64 + 8 + 8


def jp_sequencer_gpu(ctx: Ctx):
    """JP Sequencer for a GPU (the Android app): the pads advanced exactly as for the glyphs, then
    ``JP_SEQ_GPU_FLOATS`` float32; the shader draws them as lit pads at the screen's own detail.
    Head: grid width and height in cells, the pad's height and width, the gutters down and across,
    the grid's left and top, the unlit colour, 0s. Then the pads' states and colours, row by row,
    and the playhead's."""
    m = _jp_sequencer_state(ctx)
    if m is None:
        return None
    out = np.zeros(JP_SEQ_GPU_FLOATS, dtype=np.float64)
    out[:9] = (m["w"], m["rows"], m["pad_h"], m["pad_w"], m["gr"], m["gc"], m["x0"], m["y0"], m["recede"])
    out[16:80] = m["kind"].ravel()
    out[80:144] = m["tint"].ravel()
    out[144:152] = m["lamp"]
    out[152:160] = m["lamp_c"]
    return out.astype(np.float32)


@mode("JP Sequencer", group="jp",
      blurb="a grid of light-up pads: every drum plays its own light show across it")
def jp_sequencer(ctx: Ctx):
    """Eight by eight pads, and a light show for every hit."""
    rows, w = ctx.h, ctx.w
    m = _jp_sequencer_state(ctx)
    if m is None:
        return empty(w, rows)
    gr, gc, pad_h, pad_w, x0, y0 = m["gr"], m["gc"], m["pad_h"], m["pad_w"], m["x0"], m["y0"]
    kind, tint, recede = m["kind"], m["tint"], m["recede"]

    codes = np.full((rows, w), SPACE, dtype=np.int32)
    cidx = np.full((rows, w), recede, dtype=np.int32)
    for r in range(_PADS):
        top = y0 + r * (pad_h + gr)
        for c in range(_PADS):
            left = x0 + c * (pad_w + gc)
            cells = (slice(top, top + pad_h), slice(left, left + pad_w))
            k = kind[r, c]
            if k == PAD_FULL:
                codes[cells] = _LED
            elif k == PAD_HALF:
                codes[cells] = _PEAK
            elif k == PAD_FOOT:
                codes[top + pad_h - 1, left:left + pad_w] = _TRAIL
                if tint[r, c] == recede:
                    continue
            else:
                codes[top + (pad_h - 1) // 2, left + pad_w // 2] = _OFF
                continue
            cidx[cells] = tint[r, c]

    for c in range(_PADS):
        mid = x0 + c * (pad_w + gc) + pad_w // 2
        lamp = m["lamp"][c]
        codes[y0 - 2, mid] = _LED if lamp == PAD_FULL else _TRAIL if lamp == PAD_FOOT else _OFF
        cidx[y0 - 2, mid] = m["lamp_c"][c]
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
        "last": 0.0, "count": 0, "last_beat": 0.0, "idle": 0.0, "bars": 0,
        "metered": False, "lv": 0.0, "rv": 0.0,
    })
    phase, known, beating = _playhead(ctx, st)
    if phase < st["last"] - 0.5:
        st["prev"] = st["cur"].copy()
        st["cur"][:] = 0.0
        if known:
            st["bars"] += 1
    st["last"] = phase
    step = int(phase * _STEPS) % _STEPS

    ph = float(ctx.beat_phase) % 1.0
    near_beat = min(ph, 1.0 - ph) < 0.16
    if not st["metered"] or (ctx.onsets and (ctx.tempo_bpm <= 0.0 or near_beat)):
        st["lv"], st["rv"] = channel_levels(ctx)
        st["metered"] = True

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

    bar_row = disp + 1
    _text(codes, cidx, bar_row, x0, "L", recede)
    stamp_meter(ctx, codes, cidx, bar_row, x0 + 1, st["lv"], 8)
    _text(codes, cidx, bar_row, x0 + 10, "R", recede)
    stamp_meter(ctx, codes, cidx, bar_row, x0 + 11, st["rv"], 8)
    count = f"BAR {st['bars'] + 1:03d}" if known else "BAR ---"
    _text(codes, cidx, bar_row, x1 - len(count), count, group_c[2] if known else recede)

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


# --- The styled cells: JP Panel, JP Chords and JP Tracker on a GPU --------------------------------

#: What a cell is to the GPU's styled-cells shader: its glyph's shape, drawn at the screen's own
#: detail. ``CELL_TEXT`` cells (letters, digits, signs) are drawn by the app's own font on top.
CELL_SPACE, CELL_LAMP, CELL_LOW, CELL_FOOT, CELL_TOP, CELL_DOT = 0, 1, 2, 3, 4, 5
CELL_LINE_H, CELL_LINE_V, CELL_TL, CELL_TR, CELL_BL, CELL_BR = 6, 7, 8, 9, 10, 11
CELL_FULL, CELL_SHADE, CELL_TEXT = 12, 13, 255

_CELL_OF = {
    SPACE: CELL_SPACE, _LED: CELL_LAMP, _PEAK: CELL_LOW, _TRAIL: CELL_FOOT, ord("▔"): CELL_TOP,
    _OFF: CELL_DOT, ord("─"): CELL_LINE_H, ord("│"): CELL_LINE_V, ord("┌"): CELL_TL,
    ord("┐"): CELL_TR, ord("└"): CELL_BL, ord("┘"): CELL_BR, ord("█"): CELL_FULL, ord("░"): CELL_SHADE,
}

#: Floats in a styled-cells frame: the grid's width and height, 0s.
STYLED_GPU_FLOATS = 8


def styled_cells(ctx: Ctx, drawn, key: str):
    """A glyph mode's frame for the GPU's styled-cells shader: the mode draws exactly as for the
    terminal, and each cell goes as its shape (``CELL_*``), its colour, and its character when it is
    text. Bytes, row by row from the top: shape and colour interleaved (two bytes a cell), then
    each cell's character (uint16, 0 for none). The terminal's glyphs are all there, unchanged."""
    codes = np.asarray(drawn[0], dtype=np.int32)
    cidx = np.asarray(drawn[1], dtype=np.int32)
    h, w = codes.shape
    shape = np.full(codes.shape, CELL_TEXT, np.uint8)
    for code, k in _CELL_OF.items():
        shape[codes == code] = k
    text = (shape == CELL_TEXT) & (codes > 32)
    shape[(shape == CELL_TEXT) & ~text] = CELL_SPACE
    pair = np.stack([shape, np.clip(cidx, 0, 255).astype(np.uint8)], axis=-1)
    chars = np.where(text, codes, 0).astype("<u2")
    ctx.scratch(key, dict)["gpu_bytes"] = pair.tobytes() + chars.tobytes()
    out = np.zeros(STYLED_GPU_FLOATS, dtype=np.float32)
    out[:2] = (w, h)
    return out


def _styled_bytes(ctx: Ctx, key: str) -> bytes:
    st = ctx.state.get((key, ctx.w, ctx.h))
    return b"" if st is None else st.get("gpu_bytes", b"")


def jp_panel_gpu(ctx: Ctx):
    """JP Panel for a GPU (the Android app): drawn exactly as for the terminal, sent as styled
    cells: the pads, lamps and boxes as shapes, the words in the app's font."""
    return styled_cells(ctx, jp_panel(ctx), "jp_panel_gpu")


def jp_panel_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    return _styled_bytes(ctx, "jp_panel_gpu")


def jp_chords_gpu(ctx: Ctx):
    """JP Chords for a GPU: drawn exactly as for the terminal, sent as styled cells."""
    return styled_cells(ctx, jp_chords(ctx), "jp_chords_gpu")


def jp_chords_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    return _styled_bytes(ctx, "jp_chords_gpu")


def jp_tracker_gpu(ctx: Ctx):
    """JP Tracker for a GPU: drawn exactly as for the terminal, sent as styled cells."""
    return styled_cells(ctx, jp_tracker(ctx), "jp_tracker_gpu")


def jp_tracker_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    return _styled_bytes(ctx, "jp_tracker_gpu")
