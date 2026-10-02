"""Tetris Wide: a Tetris board as big as the window, its pieces landing on the groove."""
from __future__ import annotations

import numpy as np

from ..audio.drums import named
from . import Ctx, empty, mode
from . import tetris as T

_TICKS = 8
_VOICES = ("kick", "snare", "hat")
_HEARD, _DECAY, _NEED = 0.6, 0.6, 0.5
_SPARKS = 320
_LAND = 0.35
_KEEP = 8
_BIAS = np.array([0.0, -1e-3, -2e-3])


def _state(geo: dict) -> dict:
    st = T._state(geo["rows"], geo["cols"], _SPARKS)
    st.update({"pieces": [], "mem": np.zeros((_TICKS, len(_VOICES))), "count": 0, "bt": 0.0,
               "tick": None, "closed": None})
    return st


def _beat_time(ctx: Ctx, st: dict, dt: float) -> None:
    """``st["bt"]``: beats since the start, from the beat clock, or from a timer with no tempo."""
    if ctx.tempo_bpm > 0.0:
        if ctx.beat_phase < st["prev"] - 0.5:
            st["count"] += 1
        st["prev"] = ctx.beat_phase
        if not ctx.silent:
            st["bt"] = st["count"] + float(np.clip(ctx.beat_phase, 0.0, 1.0))
    elif not ctx.silent:
        st["bt"] += dt / T._PERIOD_FREE_S


def _voice(mem: np.ndarray, slot: int, cols: int) -> tuple[str | None, int]:
    """Which drum owned this half-beat a bar ago, and how many pieces it earns on this board."""
    m = mem[slot]
    if m.max() < _NEED:
        return None, 0
    voice = _VOICES[int(np.argmax(m + _BIAS))]
    return voice, {"kick": max(1, cols // 14), "snare": max(1, cols // 20), "hat": 1}[voice]


def _listen(ctx: Ctx, st: dict) -> None:
    """Remember which drum sounded on which half-beat of the bar, and let old habits fade."""
    tk = st["bt"] * 2.0
    if st["closed"] is None:
        st["closed"] = int(np.floor(tk)) - 1
    while st["closed"] + 1.5 <= tk:
        st["closed"] += 1
        st["mem"][st["closed"] % _TICKS] *= _DECAY
    if ctx.onsets and ctx.drums:
        for name in named(ctx.drums):
            if name in _VOICES:
                slot = int(round(tk)) % _TICKS
                i = _VOICES.index(name)
                st["mem"][slot, i] = min(1.0, st["mem"][slot, i] + _HEARD)
                break


def _below(st: dict) -> np.ndarray:
    """The board as it will be once every piece in the air has landed."""
    pred = st["board"].copy()
    for p in st["pieces"]:
        cells = T._ROTS[p["kind"]][p["turn"]]
        pred[cells[:, 0] + p["row_t"], cells[:, 1] + p["col"]] = 1
    return pred


def _schedule(ctx: Ctx, st: dict, k: int) -> None:
    """At half-beat ``k``, send the pieces that will land one beat later."""
    if st["over"] is not None:
        return
    if st["board"][:T._TOP_FREE].any():
        T._game_over(st)
        st["pieces"].clear()
        return
    voice, n = _voice(st["mem"], (k + 2) % _TICKS, st["cols"])
    if voice is None:
        if st["mem"].sum() >= _NEED or k % 2:
            return
        voice, n = None, 1
    pred = _below(st)
    for _ in range(n):
        kind = str(st["rng"].choice(list(T._BY_DRUM[voice]))) if voice else T._from_bag(st)
        plan = T._plan(pred, kind, keep=_KEEP)
        if plan is None:
            break
        turn, col, row = plan
        cells = T._ROTS[kind][turn]
        pred[cells[:, 0] + row, cells[:, 1] + col] = 1
        st["pieces"].append({"kind": kind, "turn": turn, "col": col, "row": float(row), "row_t": row,
                             "row_f": float(row), "u": 0.0, "u_end": 0.5, "straight": True,
                             "bt0": k / 2.0, "bt1": (k + 2) / 2.0})


def _aim(st: dict, dt: float) -> None:
    """Re-find where each piece will land, in landing order, and ease toward it."""
    board = st["board"].copy()
    keep = []
    for p in st["pieces"]:
        cells = T._ROTS[p["kind"]][p["turn"]]
        r = T._landing(T._tops(board), cells, p["col"])
        if r is None:
            continue
        p["row_t"] = r
        p["row_f"] += (r - p["row_f"]) * min(1.0, dt * 14.0)
        p["row"] = p["row_f"]
        board[cells[:, 0] + r, cells[:, 1] + p["col"]] = 1
        keep.append(p)
    st["pieces"][:] = keep


def _land(st: dict, geo: dict, period: float) -> None:
    for p in list(st["pieces"]):
        if st["bt"] < p["bt1"]:
            break
        st["pieces"].remove(p)
        cells = T._ROTS[p["kind"]][p["turn"]]
        r = T._landing(T._tops(st["board"]), cells, p["col"])
        if r is not None:
            T._commit(st, geo, period, p["kind"], p["turn"], p["col"], r, _LAND)


def _step(ctx: Ctx, st: dict, geo: dict) -> None:
    dt = 0.0 if ctx.silent else max(ctx.dt, 0.0)
    tempo = ctx.tempo_bpm > 0.0
    period = min(T._PERIOD[1], max(T._PERIOD[0], 60.0 / ctx.tempo_bpm)) if tempo else T._PERIOD_FREE_S
    before = st["bt"]
    _beat_time(ctx, st, dt)
    if st["bt"] - before > 2.0 and before > 0.0:
        st["pieces"].clear()
        st["tick"] = st["closed"] = None
    T._advance(st, geo, dt)
    if ctx.silent:
        return
    _listen(ctx, st)
    tk = int(np.floor(st["bt"] * 2.0))
    if st["tick"] is None:
        st["tick"] = tk - 1
    for k in range(st["tick"] + 1, tk + 1):
        _schedule(ctx, st, k)
    st["tick"] = tk
    _aim(st, dt)
    _land(st, geo, period)
    for p in st["pieces"]:
        p["u"] = float(np.clip((st["bt"] - p["bt0"]) / (p["bt1"] - p["bt0"]), 0.0, 1.0))


@mode("Tetris Wide", group="wild", after="Tetris",
      blurb="a Tetris board as big as the window: kicks, snares and hats each land pieces on their own beats")
def tetris_wide(ctx: Ctx):
    """A self-playing Tetris board that fills the window, with the drums choosing when pieces land."""
    geo = T._geometry(ctx.w, ctx.h, wide=True)
    if geo is None:
        return empty(ctx.w, ctx.h)
    st = ctx.scratch("tetris_wide", lambda: _state(geo))
    if (st["rows"], st["cols"]) != (geo["rows"], geo["cols"]):
        st.update(_state(geo))
    _step(ctx, st, geo)
    return T.render(ctx, st, geo, st["pieces"], ghost=False)
