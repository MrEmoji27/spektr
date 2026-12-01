"""Accelerando: a plain under a turning sky, where the music is the clock.

Time runs at a pace set by the tempo (user, 2026-12-01): ordinary music turns the sky a day a
minute, smoothly; from 120 BPM it speeds up on a square, eight times at 180 and over, so fast music
drives it crazy, like the wild modes without their slam. A build hurries it and a drop sends days
racing past, but only on fast music (``wild``); when a rush is spent time settles on a new dawn.
The sundial's shadow sweeps round like a clock hand. Each frame is a short exposure (``EXPO_S``): a slow sky leaves a short smear, a racing
sun draws its whole arc and the stars draw rings round the pole. Light is the exposure's average,
so the sky never flashes however fast the days go. The chord warms the horizon; in silence time
stops."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block, speck_grid
from .conductor import conduct
from .lanterns import _hear

TAU = 2.0 * math.pi
#: Where the ground starts, as a share of the height.
HORIZON = 0.62
#: The clock's pace, in days a second, set by the tempo (user, 2026-12-01: "tied to the bpm so high
#: bpm songs will drive it crazy ... at usual music it will go at a smooth pace"; it ran a day in
#: 8-36 s on instrumentals, a step a beat grew with every BPM and with the loudness). PACE_CALM up
#: to PACE_FROM_BPM, growing on a square up to PACE_WILD times at PACE_TO_BPM and over.
PACE_CALM = 1.0 / 60.0          # a day a minute
PACE_FROM_BPM, PACE_TO_BPM = 120.0, 180.0
PACE_WILD = 8.0
#: How much the music's intensity bends the pace, either way (0.85x calm, 1.15x at its peak).
PACE_SWAY = 0.15
#: A beat's step is eased in this long (seconds), as Retro's.
STEP_S = 0.07
#: Each frame shows where things were over the last EXPO_S seconds.
EXPO_S = 0.35
#: The rush (0 to 1) hurries every step and adds a flow of FLOW_MAX days a second at 1.
FLOW_MAX = 1.2
RUSH_UP_S = 1.2
RUSH_DOWN_S = 2.5
RUSH_OF = {"calm": 0.0, "break": 0.0, "groove": 0.06, "peak": 0.35}
#: A build hurries time from BUILD_FROM to BUILD_TO over BUILD_S seconds.
BUILD_FROM, BUILD_TO, BUILD_S = 0.12, 0.6, 8.0
#: After a rush past RUSH_HIGH falls under RUSH_LOW, time runs on to the next dawn, eased this long.
RUSH_HIGH, RUSH_LOW = 0.7, 0.3
SETTLE_S = 0.9
#: The time of day the sun rises (a day is 1.0; noon at 0.5).
DAWN = 0.25


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    """Everything that depends only on the size: the sun's path, the pole's stars, the pillar, the ground."""
    rng = np.random.default_rng(97)
    sh = scene_height(dr, dc, aspect)
    yh = int(dr * HORIZON)
    cx = dc * 0.5
    y = np.arange(dr, dtype=np.float32)[:, None]
    x = np.arange(dc, dtype=np.float32)[None, :]

    # The sun's path: half an ellipse over the plain, rising on the left. Worked in columns: a
    # row is ``aspect`` columns tall. Only a band round the path is ever lit.
    a = dc * 0.42
    b = max(1.0, (yh - dr * 0.08) * aspect)
    rs = max(2.0, sh * 0.055)
    X = np.broadcast_to(x - cx, (yh, dc))
    Y = np.broadcast_to((yh - y[:yh]) * aspect, (yh, dc))
    phi = np.arctan2(Y / b, -X / a)
    rho = np.sqrt((X / a) ** 2 + (Y / b) ** 2)
    speed = np.sqrt((a * np.sin(phi)) ** 2 + (b * np.cos(phi)) ** 2)
    off = (rho - 1.0) * a * b / np.maximum(speed, 1e-6)

    def lane(reach: float) -> dict:
        """The dots within ``reach`` of the path, sorted by where along it they lie, so a frame
        takes only the stretch it lights."""
        at = np.flatnonzero(np.abs(off) < reach)
        at = at[np.argsort(phi.reshape(-1)[at], kind="stable")]
        return {"at": at, "phi": phi.reshape(-1)[at].astype(np.float32),
                "off": off.reshape(-1)[at].astype(np.float32), "speed": speed.reshape(-1)[at].astype(np.float32),
                "x": X.reshape(-1)[at].astype(np.float32), "y": Y.reshape(-1)[at].astype(np.float32)}

    wide = lane(rs * 2.2 + 2.0)          # the disc and its halo
    narrow = lane(rs * 0.35 + 2.0)       # the streak

    # The pillar: a tapered shaft and a pointed cap, standing on the plain.
    yb = int(yh + (dr - yh) * 0.38)
    wb = max(1.5, sh * 0.035)
    tall = sh * 0.5
    top = yb - tall
    cap = max(2.0, 2.2 * wb / aspect)
    climb = np.clip((yb - y) / max(1.0, tall), 0.0, 1.0)
    half = np.where(y < top + cap, 0.62 * wb * np.clip((y - (top - 0.0)) / cap, 0.0, 1.0),
                    wb * (1.0 - 0.38 * climb))
    dx = np.abs(x - cx)
    pillar = (y >= top) & (y < yb) & (dx <= half)
    edge = pillar & (dx > half - 1.0)
    left = edge & (x < cx)

    # The ground: the dial, a flat ring round the pillar's foot, hatched so a shadow has something
    # to darken, its rim and twelve hour marks; a few furrows out to the horizon.
    rx = dc * 0.27
    ry = float(max(3, min(yb - yh - 3, dr - 2 - yb)))
    e = np.sqrt(((x - cx) / rx) ** 2 + ((y - yb) / ry) ** 2)
    plate = (e < 1.0) & (np.arange(dr)[:, None] % 2 == 0) & ~pillar
    rim = (np.abs(e - 1.0) * min(rx, ry * aspect) < 0.7) & ~pillar
    ang = np.arctan2((y - yb) / ry, (x - cx) / rx)
    marks = (e > 0.82) & (e < 1.0) & (np.abs(((ang / (TAU / 12)) + 0.5) % 1.0 - 0.5) * (TAU / 12) * e * min(rx, ry * aspect) < 0.6)
    rows = np.arange(dr)
    z = (dr - yh) / (np.maximum(rows - yh, 0) + 0.5)
    k = np.floor(z * 0.9)
    across = np.zeros(dr, dtype=bool)
    across[yh + 1:-1] = (k[yh + 1:-1] != k[yh + 2:]) & (z[yh + 1:-1] < 4.5)
    furrows = np.broadcast_to(across[:, None], (dr, dc)) & (e > 1.08) & ~pillar
    ground_lit = np.maximum(np.where(rim | (marks & ~pillar), 1.6, 0.0), furrows * 0.8).astype(np.float32)
    ground_lit[:yh + 1] = 0.0
    ground_at = np.flatnonzero(ground_lit)
    plate_at = np.flatnonzero(plate & (ground_lit == 0.0) & (y > yh))

    # The pole the stars turn round, high on the left; stars a block each, scattered over every
    # place the turning can bring into the sky.
    s = speck_block(sh)
    br, bc, blocks = speck_grid(dr, dc, s)
    px, py = dc * 0.16, yh * 0.1
    r_max = math.hypot(max(px, dc - px), max(py, yh - py) * aspect) + s
    n = int(0.0014 * math.pi * r_max * r_max / (s * s))
    star_r = np.sqrt(rng.random(n)) * r_max
    star_a = rng.random(n) * TAU

    glow = np.exp(-np.maximum(yh - y, 0.0) / (sh * 0.045)).astype(np.float32) * (y < yh)
    return {
        "yh": yh, "cx": cx, "a": a, "b": b, "rs": rs, "aspect": aspect, "rx": rx, "ry": ry,
        "wide": wide, "narrow": narrow, "slow": float(min(a, b)),
        "pillar": pillar, "pillar_at": np.flatnonzero(pillar), "edge_l_at": np.flatnonzero(left),
        "edge_r_at": np.flatnonzero(edge & ~left), "yb": yb, "wb": wb, "tall": tall,
        "glow_from": int(max(0, yh - sh * 0.045 * 7)),
        "ground_at": ground_at, "ground_val": ground_lit.reshape(-1)[ground_at], "plate_at": plate_at, "glow": np.broadcast_to(glow, (dr, dc)).astype(np.float32) * ~pillar,
        "s": s, "br": br, "bc": bc, "pole": (px, py), "r_max": r_max,
        "star_r": star_r.astype(np.float32), "star_a": star_a.astype(np.float32),
        "grain": rng.random((dr, dc)).astype(np.float32),
        "grain_b": rng.random((br, bc)).astype(np.float32),
    }


def pace(bpm: float) -> float:
    """Days a second at ``bpm`` before the rush: a day a minute for ordinary music, racing on fast."""
    if bpm <= 0.0:
        return PACE_CALM
    k = min(1.0, max(0.0, (bpm - PACE_FROM_BPM) / (PACE_TO_BPM - PACE_FROM_BPM)))
    return PACE_CALM * (1.0 + (PACE_WILD - 1.0) * k * k)


def wild(bpm: float) -> float:
    """0 at PACE_FROM_BPM and under, 1 at PACE_TO_BPM and over, on a square: how far a song may
    drive the clock crazy. The rush (builds, drops) is scaled by it: on a laid-back instrumental read at 137 BPM
    the section reading still found builds and a drop, and the sky ran five days in 15 s."""
    k = min(1.0, max(0.0, (bpm - PACE_FROM_BPM) / (PACE_TO_BPM - PACE_FROM_BPM)))
    return k * k


#: The clock, shared by the copies of the mode's state one widget keeps (a detail each: plain,
#: double, fine; and the banner's small picture), by the owner the widget writes in each
#: (``state["_owner"]``). A mode moved to another detail "starts over" there: on a resume after a
#: pause the sky jumped back to dawn (user, 2026-12-01). It moves once a frame. A state with no
#: owner (tests, the audit's quiet and loud copies) keeps its own.
CLOCK_KEYS = ("day", "day_to", "rush", "high", "settle", "build_t", "seen_drops", "hist")
_CLOCKS: dict = {}


def _take_clock(ctx: Ctx, st: dict) -> bool:
    """Bring ``st`` up to its owner's clock if another copy moved it later. True when this
    frame's move is made already: then this copy only draws."""
    c = _CLOCKS.get(ctx.state.get("_owner"))
    if c is None or not 0.0 <= float(ctx.t) - c["t"] < 5.0:
        return False
    if st.get("clock_t") != c["t"]:
        for k in CLOCK_KEYS:
            st[k] = list(c[k]) if k == "hist" else c[k]
        st["clock_t"] = c["t"]
    return c["frame"] == ctx.frame


def _give_clock(ctx: Ctx, st: dict) -> None:
    owner = ctx.state.get("_owner")
    if owner is None:
        return
    c = _CLOCKS.setdefault(owner, {})
    for k in CLOCK_KEYS:
        c[k] = list(st[k]) if k == "hist" else st[k]
    c["frame"], c["t"] = ctx.frame, float(ctx.t)
    st["clock_t"] = c["t"]


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("accelerando")
    if st is None:
        st = ctx.state["accelerando"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0,
            "glow": 0.0, "day": DAWN + 0.12, "day_to": DAWN + 0.12, "rush": 0.0, "high": False,
            "settle": 0.0, "build_t": 0.0, "seen_drops": ctx.drops, "hist": [], "size": None, "scene": None,
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["scene"] = _scenery(dr, dc, float(ctx.dot_aspect))
    return st


def _advance(ctx: Ctx, st: dict) -> float:
    """One frame of the music into the clock. Returns how far back, in days, this frame's exposure reaches."""
    dt = min(max(ctx.dt, 0.0), 0.1)
    t = float(ctx.t)
    _, _, chord = _hear(ctx, st)
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.8))
    m = conduct(ctx, st)
    if _take_clock(ctx, st):                         # each copy hears the music; the clock is shared
        return _exposure(st, t)

    # The rush: how hurried time is.
    drop = m.drop or ctx.drops != st["seen_drops"]
    st["seen_drops"] = ctx.drops
    st["build_t"] = st["build_t"] + dt if m.section == "build" else 0.0
    if ctx.silent:
        want = 0.0
    elif m.section == "build":
        want = BUILD_FROM + (BUILD_TO - BUILD_FROM) * min(1.0, st["build_t"] / BUILD_S)
    else:
        want = RUSH_OF.get(m.section, 0.0)
    if drop and not ctx.silent and wild(float(ctx.tempo_bpm)) > 0.0:
        st["rush"] = max(st["rush"], wild(float(ctx.tempo_bpm)))
    want *= wild(float(ctx.tempo_bpm))
    tau = RUSH_UP_S if want > st["rush"] else RUSH_DOWN_S
    st["rush"] += (want - st["rush"]) * (1.0 - math.exp(-dt / tau))
    rush = st["rush"]

    # The clock: the tempo's pace, run smoothly (with no tempo, the calm pace); the music's
    # intensity bends it a little; the rush's flow on top; a new dawn when a rush is spent.
    if not ctx.silent:
        sway = 1.0 + PACE_SWAY * (2.0 * float(m.intensity) - 1.0)
        st["day_to"] += pace(float(ctx.tempo_bpm)) * sway * (1.0 + 3.0 * rush) * dt
        flow = FLOW_MAX * rush * rush * dt
        st["day"] += flow
        st["day_to"] += flow
        if rush > RUSH_HIGH:
            st["high"] = True
        elif st["high"] and rush < RUSH_LOW:
            st["high"] = False
            dawn = math.floor(st["day_to"]) + DAWN
            st["day_to"] = dawn if dawn > st["day_to"] + 0.05 else dawn + 1.0
            st["settle"] = SETTLE_S * 1.5
    else:
        st["day_to"] = st["day"]                     # silence: time stops where it stands
    st["settle"] = max(0.0, st["settle"] - dt)
    ease = SETTLE_S if st["settle"] > 0.0 else STEP_S
    st["day"] += (st["day_to"] - st["day"]) * (1.0 - math.exp(-dt / ease)) if dt > 0 else 0.0

    st["hist"].append((t, st["day"]))
    _give_clock(ctx, st)
    return _exposure(st, t)


def _exposure(st: dict, t: float) -> float:
    """How far back, in days, this frame's exposure reaches: where the clock stood EXPO_S ago."""
    hist = st["hist"]
    while len(hist) > 2 and hist[1][0] <= t - EXPO_S:
        hist.pop(0)
    t0, d0 = hist[0]
    if len(hist) > 1 and t0 < t - EXPO_S:
        t1, d1 = hist[1]
        d0 = d0 + (d1 - d0) * ((t - EXPO_S - t0) / max(t1 - t0, 1e-6))
    return max(0.0, st["day"] - d0)


def _stretch(ln: dict, lo: float, hi: float) -> np.ndarray | slice:
    """A lane's dots whose place along the path is between ``lo`` and ``hi`` (radians, any turn)."""
    if hi - lo >= TAU:
        return slice(None)
    phi = ln["phi"]
    a, b = lo % TAU, hi % TAU
    i, j = np.searchsorted(phi, a), np.searchsorted(phi, b, side="right")
    if a <= b:
        return slice(i, j)
    return np.r_[0:j, i:phi.size]


def _body(heat: np.ndarray, sc: dict, head: float, span: float, radius: float, light: float) -> None:
    """A sun or a moon on the path: a disc at ``head`` and, over the exposure (``span`` radians
    back), a streak a third as wide and dimmer."""
    flat = heat.reshape(-1)
    thin = radius * 0.35
    if span * sc["slow"] > 0.5:
        ln = sc["narrow"]
        part = _stretch(ln, head - span - thin / sc["slow"], head)
        behind = np.mod(head - ln["phi"][part], TAU)
        along = np.where(behind <= span, 0.0, np.minimum(behind - span, TAU - behind) * ln["speed"][part])
        off = ln["off"][part]
        streak = np.clip(thin + 0.5 - np.sqrt(off * off + along * along), 0.0, 1.0) * np.float32(0.7 * light)
        at = ln["at"][part]
        flat[at] = np.maximum(flat[at], streak.astype(np.float32))
    ln = sc["wide"]
    margin = 2.6 * radius / sc["slow"]
    part = _stretch(ln, head - margin, head + margin)
    hx, hy = -sc["a"] * math.cos(head), sc["b"] * math.sin(head)
    disc = np.sqrt((ln["x"][part] - np.float32(hx)) ** 2 + (ln["y"][part] - np.float32(hy)) ** 2)
    core = np.clip(radius + 0.5 - disc, 0.0, 1.0) * 0.95
    halo = np.exp(-np.maximum(disc - radius, 0.0) / (radius * 0.6)) * 0.12 * (disc > radius)
    at = ln["at"][part]
    flat[at] = np.maximum(flat[at], (np.maximum(core, halo) * light).astype(np.float32))


def _shadows(heat: np.ndarray, sc: dict, head: float, span: float) -> None:
    """Cut the pillar's shadow out of the dial's light: one shadow for a tick, a soft fan for a rush."""
    dr, dc = heat.shape
    yh, yb, cx, wb = sc["yh"], sc["yb"], sc["cx"], sc["wb"]
    rx, ry, asp = sc["rx"], sc["ry"], sc["aspect"]
    n = 1 if span < 0.15 else min(6, int(math.ceil(span / 0.15)))
    # Only the dial's box can be shaded.
    y0, y1 = max(yh, int(yb - 1)), min(dr, int(yb + ry + 2))
    x0, x1 = max(0, int(cx - rx - 2)), min(dc, int(cx + rx + 3))
    yy = np.arange(y0, y1, dtype=np.float32)[:, None]
    xx = np.arange(x0, x1, dtype=np.float32)[None, :]
    box = np.zeros((y1 - y0, x1 - x0), dtype=np.float32)
    for i in range(n):
        p = head - span * (i / max(1, n - 1)) if n > 1 else head
        alt = math.sin(p)
        if alt < 0.06:
            continue
        # Away from the sun across the dial: right in the morning, towards us at noon, left at
        # evening; long when the sun is low.
        reach = min(1.0, 0.35 + 0.65 * (1.0 - alt))
        sx, sy = rx * reach * math.cos(p), ry * reach * alt
        ln2 = sx * sx + sy * sy
        if ln2 < 1.0:
            continue
        u = np.clip(((xx - cx) * sx + (yy - yb) * sy) / ln2, 0.0, 1.0)
        width = wb * (0.9 - 0.4 * u)
        box += ((xx - cx - u * sx) ** 2 + ((yy - yb - u * sy) * asp) ** 2 < width * width)
    heat[y0:y1, x0:x1] *= np.clip(1.0 - (0.95 / n) * box, 0.0, 1.0)


def _heat(ctx: Ctx, st: dict, back: float) -> tuple[np.ndarray, tuple | None]:
    """The light of every dot but the stars'; and the stars, a block each lit whole: their dots,
    their light, and the dots lit."""
    sc = st["scene"]
    dr, dc = ctx.dot_rows, ctx.dot_cols
    yh = sc["yh"]
    day = st["day"]
    head = TAU * (day - DAWN)
    span = min(TAU, TAU * back)
    samples = head - span * np.linspace(0.0, 1.0, 16)
    daylight = float(np.clip(np.sin(samples) * 2.5, 0.0, 1.0).mean())
    moonlight = float(np.clip(-np.sin(samples) * 2.5, 0.0, 1.0).mean())

    heat = np.zeros((dr, dc), dtype=np.float32)
    g0 = sc["glow_from"]
    np.multiply(sc["glow"][g0:yh], np.float32(0.02 + 0.1 * daylight + 0.2 * st["glow"]), out=heat[g0:yh])
    _body(heat, sc, head + math.pi, span, sc["rs"] * 0.75, 0.8)
    _body(heat, sc, head, span, sc["rs"], 1.0)
    # The pillar hides what is behind it; its edge catches the sun's side.
    flat = heat.reshape(-1)
    flat[sc["pillar_at"]] = 0.0
    sun_left = math.cos(head) > 0.0
    lit_edge = np.float32(0.35 + 0.55 * daylight)
    flat[sc["edge_l_at"]] = lit_edge if sun_left else 0.3
    flat[sc["edge_r_at"]] = 0.3 if sun_left else lit_edge
    heat[yh, :] = np.maximum(heat[yh, :], 0.25 + 0.2 * daylight)

    # The ground's few lit dots, written directly. The dial's hatching is the day on the ground:
    # it fades out with the light, the rim and the furrows stay.
    flat[sc["ground_at"]] = sc["ground_val"] * np.float32(0.14 + 0.4 * daylight + 0.06 * moonlight)
    if daylight > 0.0:
        flat[sc["plate_at"]] = np.float32(0.62 * daylight)
        _shadows(heat, sc, head, span)

    # The stars, turning round the pole once a day, each drawn back over the exposure.
    night = 1.0 - daylight
    stars = None
    if night > 0.02:
        s, br, bc = sc["s"], sc["br"], sc["bc"]
        px, py = sc["pole"]
        asp = sc["aspect"]
        turn = -TAU * day
        k = int(min(48, max(1, math.ceil(span * sc["r_max"] / (2 * s)))))
        lag = np.linspace(0.0, span, k, dtype=np.float32)[None, :] if k > 1 else np.zeros((1, 1), np.float32)
        ang = sc["star_a"][:, None] + np.float32(turn) + lag
        r = sc["star_r"][:, None]
        bx = ((px + r * np.cos(ang)) / s).astype(np.int32)
        by = ((py + r * np.sin(ang) / asp) / s).astype(np.int32)
        ok = (bx >= 0) & (bx < bc) & (by >= 0) & (by * s < yh - 2)
        level = np.zeros(br * bc, dtype=np.float32)
        tail = ok.copy()
        tail[:, 0] = False
        level[by[tail] * bc + bx[tail]] = 0.45 * night
        level[by[ok[:, 0], 0] * bc + bx[ok[:, 0], 0]] = 0.6 * night
        # Each lit block's dots, written directly: no full-frame spreading of block arrays.
        on = np.flatnonzero(level)
        value = level[on]
        lit = sc["grain_b"].reshape(-1)[on] < value * np.float32(1.7)
        oy, ox = np.divmod(np.arange(s * s), s)
        dy = ((on // bc) * s)[:, None] + oy[None, :]
        dx = ((on % bc) * s)[:, None] + ox[None, :]
        keep = (dy < yh) & (dx < dc)
        at = (dy * dc + dx)[keep]
        val = np.broadcast_to(value[:, None], dy.shape)[keep]
        lit = np.broadcast_to(lit[:, None], dy.shape)[keep]
        free = ~sc["pillar"].reshape(-1)[at]
        stars = (at[free], val[free], at[free][lit[free]])
    return heat, stars


GPU_HEAD = 32
GPU_FLOATS = GPU_HEAD + 17


def _lights(st: dict, back: float) -> tuple[float, float, float, float]:
    """The sun's place on its path (radians), the exposure's span, and the day- and moonlight:
    as ``_heat`` works them out."""
    head = TAU * (st["day"] - DAWN)
    span = min(TAU, TAU * back)
    samples = head - span * np.linspace(0.0, 1.0, 16)
    daylight = float(np.clip(np.sin(samples) * 2.5, 0.0, 1.0).mean())
    moonlight = float(np.clip(-np.sin(samples) * 2.5, 0.0, 1.0).mean())
    return head, span, daylight, moonlight


def accelerando_gpu(ctx: Ctx) -> np.ndarray | None:
    """Accelerando for a GPU (the Android app): the clock advanced exactly as for the dots, then
    ``GPU_FLOATS`` float32. The shader draws the sky's glow, the sun and moon with their streaks,
    the pillar, the dial with its shadow fan, the furrows and the turning stars at the screen's own
    detail, from ``_scenery`` and ``_heat``'s formulas; the stars come once per size in
    ``accelerando_gpu_bytes``. ``tests/test_accelerando_gpu.py`` holds the two to each other.

    Head: design width and height, the scene height, the dot aspect, the horizon row, the centre
    column, the path's half width and height (columns), the sun's radius, the sun's place, the
    exposure's span, daylight, moonlight, the glow's weight, the pillar's foot row, half width,
    top row and cap, the dial's radii, the pole's x and y, the speck size, the stars' turn, the
    night, the path's slower radius, how many stars, how many radius buckets. Then the 17 colours."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 20 or dc < 24:
        return None
    st = _state(ctx, dr, dc)
    back = _advance(ctx, st)
    sc = st["scene"]
    head, span, daylight, moonlight = _lights(st, back)
    px, py = sc["pole"]
    nb = int(math.ceil(sc["r_max"])) + 2
    out = np.zeros(GPU_FLOATS, dtype=np.float64)
    out[:29] = (dc, dr, scene_height(dr, dc, sc["aspect"]), sc["aspect"], sc["yh"], sc["cx"], sc["a"], sc["b"],
                sc["rs"], head, span, daylight, moonlight, 0.02 + 0.1 * daylight + 0.2 * st["glow"],
                sc["yb"], sc["wb"], sc["yb"] - sc["tall"], max(2.0, 2.2 * sc["wb"] / sc["aspect"]), sc["rx"],
                sc["ry"], px, py, sc["s"], -TAU * st["day"], 1.0 - daylight, sc["slow"],
                sc["star_r"].size, nb, sc["glow_from"])
    out[GPU_HEAD:] = ctx.ramp(0.4 + 0.6 * np.arange(17, dtype=np.float32) / 16.0)
    return out.astype(np.float32)


def accelerando_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``accelerando_gpu``, when the size is new: the stars sorted by their distance from the
    pole, as a table the shader can look one ring up in. First, per whole column of distance (the
    buckets, ``ceil(r_max) + 2``), the index of its first star; then each star's distance and angle."""
    if not town:
        return b""
    st = ctx.state.get("accelerando")
    if st is None or st.get("scene") is None:
        return b""
    sc = st["scene"]
    order = np.argsort(sc["star_r"], kind="stable")
    r, a = sc["star_r"][order], sc["star_a"][order]
    nb = int(math.ceil(sc["r_max"])) + 2
    first = np.searchsorted(r, np.arange(nb + 1, dtype=np.float64))
    table = np.concatenate([first.astype(np.float64), np.stack([r, a], 1).reshape(-1)])
    return np.asarray(table, dtype="<f4").tobytes()


@mode("Accelerando", group="lofi", after="Breakers",
      blurb="a plain under a turning sky: a day a minute to ordinary music, racing on fast songs, the sundial's shadow sweeping like a clock hand")
def accelerando(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 20 or dc < 24:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    back = _advance(ctx, st)
    heat, stars = _heat(ctx, st, back)
    sc = st["scene"]

    lit = sc["grain"] < heat * np.float32(1.7)
    shade = np.clip(heat, 0.0, 1.0)
    if stars is not None:
        # A star's block lights whole, by its own grain; its light counts for the cell's colour.
        at, val, on = stars
        lit.reshape(-1)[on] = True
        flat = shade.reshape(-1)
        flat[at] = np.maximum(flat[at], val)
    codes = pack_braille(lit)
    cidx = ctx.ramp(0.4 + 0.6 * np.round(cell_max(shade) * 16.0) * (1.0 / 16.0))
    return codes, cidx
