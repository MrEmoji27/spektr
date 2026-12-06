"""Night Train on the GPU: a numpy copy of NIGHT_TRAIN_FS (android GridRenderer.kt), line for
line, held against the Python picture (train._heat) at the design dots.

The shader reads the skylines between columns and moves them smoothly, so a ridge or a fir lands
up to a dot off the terminal's, which steps them to whole dots: about 2% of dots differ, all on
edges. Stars are left out on both sides (a hash there, numpy's random numbers here)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spektr_audio.modes import train as T  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHADER = ROOT / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _loop(table, off, n, u):
    u = np.mod(u, n)
    i0 = np.floor(u).astype(np.int64)
    f = u - i0
    i1 = (i0 + 1) % n
    return table[off + i0] * (1 - f) + table[off + i1] * f


def _inside(P, X, Y):
    dc, dr, asp = P[0], P[1], P[3]
    mx, my, rc = P[12], P[13], P[14]
    ix = np.maximum(np.maximum(mx + rc - X, X - (dc - 1 - mx - rc)), 0.0)
    iy = np.maximum(np.maximum(my + rc / asp - Y, Y - (dr - 1 - my - rc / asp)), 0.0) * asp
    return (np.sqrt(ix * ix + iy * iy) <= rc - 1e-3) & (X >= mx) & (X < dc - mx) & (Y >= my) & (Y < dr - my)


def _layer(heat, Ys, top, lo, floor_row, edge, hw=0.5):
    """A skyline: dark under ``top`` down to ``floor_row``, its edge lit."""
    under = (Ys >= top - hw) & (Ys < floor_row)
    heat = np.where(under, 0.0, heat)
    rim = (Ys >= lo - hw) & (Ys <= top + hw) & (Ys < floor_row)
    return np.where(rim, edge, heat)


def _blue(table, boff, s, row, wcol):
    """The blue-noise stipple at a dot row and world column, in speck blocks (shader ``blue``)."""
    r = np.mod(np.floor(row / s), 64).astype(np.int64)
    c = np.mod(np.floor(wcol / s), 64).astype(np.int64)
    return table[boff + r * 64 + c]


def _moonlit(heat, rr, depth, face, rank, light, fall, sh, yg, level):
    """A layer's moonlit stipple (shader ``moonlit``, train._moonlit)."""
    density = light * face * np.exp(-depth / max(1.0, fall * sh))
    dots = (depth > 1.0) & (rr < yg) & (rank < density)
    return np.where(dots, np.maximum(heat, level), heat)


def _carriage(X, rr, front, top_y, H, dc, table, hoff):
    """The passing train (shader ``carriage``): (heat, covered), rule after rule."""
    ua = (X - front) / dc
    car = np.floor(ua)
    u = ua - car
    v = (rr - top_y) / H
    px, py = 1.0 / dc, 1.0 / H
    engine, coach = car == 0, car > 0
    end = np.minimum(u, 1.0 - u)
    gap = end < 0.006
    roof = 0.05 * np.clip(1.0 - end / 0.025, 0.0, 1.0) ** 2
    roof = np.where(engine, np.maximum(roof, np.clip(1.0 - u / 0.11, 0.0, 1.0) * 0.4), roof)
    body = (v >= roof) & (v <= 1.0) & ~gap
    cover = body.copy()
    val = np.zeros(np.broadcast(X, rr).shape)

    def put(where, value):
        np.copyto(val, value, where=where)

    put(body & (v < roof + py * 1.2), 0.6)
    for c0, c1 in ((0.22, 0.32), (0.68, 0.78)):
        kit = coach & (u > c0) & (u < c1) & (v < 0.0) & (v > -0.07)
        cover |= kit
        put(kit & ((v < -0.07 + py * 1.2) | (np.abs(u - c0) < px * 1.5) | (np.abs(u - c1) < px * 1.5)), 0.6)
    zig = np.abs(np.abs((u - 0.4) * 6.0) - (v + 0.075) / 0.075 * 0.6) < px * 8.0
    pan = engine & (u > 0.3) & (u < 0.5) & (v < 0.0) & (v > -0.075) & zig
    cover |= pan
    put(pan, 0.6)
    slot = u * T.CAR_WINDOWS
    w_at = np.floor(slot)
    w_in = slot - w_at
    glass = coach & (v > 0.2) & (v < 0.36) & (w_in > 0.12) & (w_in < 0.88) & (u > 0.12) & (u < 0.88)
    put(glass, 0.78)
    hv = table[hoff + np.mod(car * T.CAR_WINDOWS + w_at, 64).astype(np.int64)]
    hx = (w_in - (0.35 + 0.3 * hv)) * (dc / T.CAR_WINDOWS) / max(1.0, H * 0.06)
    hy = (v - 0.315) / 0.06
    put(glass & (hv > 0.45) & ((hx * hx + hy * hy * 0.8 < 1.0) | ((v > 0.33) & (np.abs(hx) < 1.8))), 0.0)
    cab = engine & (v > roof + 0.05) & (v < 0.36) & (u > 0.04) & (u < 0.2) & (v > 0.4 - u * 2.6)
    put(cab, 0.82)
    put(cab & (np.abs(u - 0.15) < px * 1.5), 0.0)
    put(engine & (v > 0.16) & (v < 0.8) & ((np.abs(u - 0.21) < px * 1.2) | (np.abs(u - 0.25) < px * 1.2)), 0.5)
    for g0 in (0.3, 0.52, 0.74):
        grille = engine & (u > g0) & (u < g0 + 0.16) & (v > 0.18) & (v < 0.38)
        rim = ((np.abs(u - g0) < px * 1.2) | (np.abs(u - g0 - 0.16) < px * 1.2) | (np.abs(v - 0.18) < py * 0.7)
               | (np.abs(v - 0.38) < py * 0.7))
        put(grille & (rim | (np.mod(np.floor((u - g0) / (px * 4.0)), 2) == 0)), 0.5)
    put(engine & (u > 0.47) & (u < 0.51) & (v > 0.25) & (v < 0.31), 0.85)
    for d0 in (0.06, 0.88):
        d1 = d0 + 0.05
        door = coach & (u > d0) & (u < d1) & (v > 0.18) & (v < 0.8)
        put(door & ((np.abs(u - d0) < px * 1.2) | (np.abs(u - d1) < px * 1.2) | (v < 0.18 + py * 1.2)), 0.45)
        put(door & (v > 0.24) & (v < 0.36) & (u > d0 + 0.012) & (u < d1 - 0.012), 0.7)
    for f, k in ((0.44, 0.6), (0.47, 0.45), (0.8, 0.6)):
        put(body & (np.abs(v - f) < py * 0.6), k)
    for bc in (0.12, 0.88):
        for wo in (-0.03, 0.03):
            dx = (u - bc - wo) * dc / H / 0.06
            dy = (v - 0.9) / 0.06
            r = np.sqrt(dx * dx + dy * dy)
            put(body & ((np.abs(r - 1.0) < 0.3) | (r < 0.25)), 0.5)
        put(body & (np.abs(u - bc) < 0.055) & (np.abs(v - 0.83) < py * 0.7), 0.5)
    put(engine & (u < 0.03) & (v > 0.58) & (v < 0.68), 1.0)
    put((car == int(T.PASS_LEN) - 1) & (u > 0.975) & (v > 0.58) & (v < 0.66) & body, 0.95)
    bellows = gap & coach & (v > 0.15) & (v < 0.85)
    cover |= bellows
    put(bellows, 0.0)
    put(bellows & (np.mod(np.floor(rr / 2.0), 2) == 0), 0.3)
    return val, cover


def shade(P, table, X, Y, hw=0.5):
    """The shader's heat at design coordinates X, Y (float arrays), before the dither. ``hw``: a
    line's half width in design dots (half a dot at the design dots, thinner on a fine screen)."""

    def line(y):
        return np.abs(Ys - y) < hw

    dc, dr, sh, asp = P[0], P[1], P[2], P[3]
    pos, speed, g, jolt, pp = P[4], P[5], P[6], P[7], P[8]
    yf, yh, yg = P[9], P[10], P[11]
    nf, nh, nt = int(P[18]), int(P[19]), int(P[20])
    nhouse = int(P[21])
    s, snow_at = max(1.0, P[22]), P[23]
    boff = nf + nh + nt
    hoff = boff + 64 * 64
    Xi = np.floor(X + 0.5)
    Ys = Y - jolt
    rr = np.floor(Ys + 0.5)
    heat = np.zeros_like(X)

    # Sky: glow, stars (a hash in the shader; the test leaves them out), the moon and its seas.
    heat = np.where(Ys < yh, np.exp(-np.maximum(yh - Ys, 0.0) / (sh * 0.08)) * g, heat)
    mxm, mym, mr = P[15], P[16], P[17]
    d = np.sqrt((X - mxm) ** 2 + ((Ys - mym) * asp) ** 2)
    moon = np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.95 + np.where(d > mr, np.exp(-np.maximum(d - mr, 0.0) / (mr * 0.9)) * 0.16, 0.0)
    for sx, sy, sr in ((-0.3, -0.2, 0.35), (0.25, 0.3, 0.28)):
        ds = np.sqrt((X - mxm - sx * mr) ** 2 + ((Ys - mym) * asp - sy * mr) ** 2)
        moon = np.where((ds < sr * mr) & (d < mr), 0.6, moon)
    heat = np.maximum(heat, moon)

    # Mountains: dark, ridge lit, moonlit stipple, snow on the high ground.
    def top_of(off, n, base, speed_k, x):
        # Python steps the scroll and the ridge to whole dots (int()); half a dot back, on average.
        return base - _loop(table, off, n, x + pos * speed_k - 0.5) - 0.5

    def three(off, n, base, k):
        t0 = top_of(off, n, base, k, X)
        lo = np.minimum(t0, np.minimum(top_of(off, n, base, k, X - 1.0), top_of(off, n, base, k, X + 1.0)))
        return t0, lo

    top, lo = three(0, nf, yf, T.FAR)
    heat = _layer(heat, Ys, top, lo, yg, 0.6, hw)
    fcol = np.mod(Xi + np.floor(pos * T.FAR), nf)            # world columns, round the loop
    face = np.clip(0.45 + 0.35 * (top_of(0, nf, yf, T.FAR, X + 3.0) - top_of(0, nf, yf, T.FAR, X - 3.0)), 0.1, 1.0)
    heat = _moonlit(heat, rr, rr - top, face, _blue(table, boff, s, rr, fcol), T.FAR_LIGHT, T.FAR_FALL, sh, yg, 0.6)
    deep = max(2.0, np.floor(sh * T.SNOW_DEEP))
    under = rr - top
    tall = table[fcol.astype(np.int64)] > snow_at
    snow = tall & (under > 0.0) & (under < deep * (0.6 + 0.4 * _blue(table, boff, s, 7.0, fcol))) & (rr < yg)
    heat = np.where(snow & (_blue(table, boff, s, rr, fcol) < T.SNOW), 0.65, heat)
    # Hills, moonlit, and the village.
    htop, hlo = three(nf, nh, yh, T.HILLS)
    heat = _layer(heat, Ys, htop, hlo, yg, 0.55, hw)
    hface = np.clip(0.45 + 0.35 * (top_of(nf, nh, yh, T.HILLS, X + 3.0) - top_of(nf, nh, yh, T.HILLS, X - 3.0)),
                    0.1, 1.0)
    heat = _moonlit(heat, rr, rr - htop, hface, _blue(table, boff, s, rr, np.mod(Xi + np.floor(pos * T.HILLS), nh)),
                    T.HILL_LIGHT, T.HILL_FALL, sh, yg, 0.62)
    for k in range(nhouse):
        cx, w, base, wall, roof, light = P[T.GPU_HEAD + 6 * k:T.GPU_HEAD + 6 * k + 6]
        a, b = cx - w / 2 - 0.5, cx + w / 2 + 0.5     # int() of the edges, on average
        inx = (X >= a - 0.5) & (X < b - 0.5)
        top_w = base - wall
        heat = np.where(inx & (rr >= top_w) & (rr < base), 0.0, heat)
        heat = np.where(inx & line(top_w), 0.35, heat)
        u = np.abs((X - (a + b) / 2) / max(1.0, (b - a) / 2))
        ry = top_w - roof * (1.0 - u) - 0.5          # int() of it, on average
        heat = np.where(inx & (Ys >= ry) & (rr < top_w), 0.0, heat)
        heat = np.where(inx & line(ry), 0.5, heat)
        if light > 0.0:
            ww = max(1.0, np.floor((b - a) / 5))
            wy = top_w + max(1.0, np.floor(wall / 3))
            wh = max(1.0, np.floor(wall / 3))
            mid = np.floor((a + b) / 2)
            for wx in (mid - ww * 2, mid + ww):
                heat = np.where((X >= wx - 0.5) & (X < wx + ww - 0.5) & (rr >= wy) & (rr < wy + wh), light, heat)
    # The wood.
    ttop, tlo = three(nf + nh, nt, yg, T.TREES)
    heat = _layer(heat, Ys, ttop, tlo, yg, 0.5, hw)
    # Ground, and the gravel streaming past, drawn out more the nearer it is.
    heat = np.where(line(yg), 0.5, heat)
    near = (rr - yg) / max(1.0, dr - yg)
    rate = T.BALLAST * (0.7 + 0.8 * near)
    smear = np.clip(speed * rate * T.EXPO_S * 4.0, 1.0, T.GRAVEL_SMEAR * s)
    wx = np.floor((Xi + pos * rate) / smear)
    grain = (rr >= yg + 2) & (rr < dr) & (_blue(table, boff, s, rr, wx * s) < T.GRAVEL * (1.2 - 0.6 * near))
    heat = np.where(grain, 0.5, heat)
    # Poles, arms, insulators, wires.
    gap = T.POLE_GAP * dc
    kk = np.floor((X + pos - dc * 0.5) / gap + 0.5)
    xc = kk * gap - pos + dc * 0.5
    ptop = np.floor(yg - sh * 0.62)
    arm = np.floor(yg - sh * 0.62 + sh * 0.05)
    pw = max(1.0, sh * 0.011)
    a, b = xc - pw - 0.5, xc + pw + 0.5               # int() of the edges, on average
    post = (X >= a - 0.5) & (X < b - 0.5) & (rr >= ptop) & (rr < yg)
    heat = np.where(post, 0.0, heat)
    heat = np.where(post & (X >= b - 0.5 - 2 * hw), 0.75, heat)
    heat = np.where(post & (X < a - 0.5 + 2 * hw), 0.4, heat)
    heat = np.where(post & line(ptop), 0.6, heat)
    aw = np.floor(sh * 0.07)
    heat = np.where((np.abs(X - xc) <= aw + 0.5) & (rr >= arm) & (rr < arm + max(1.0, np.floor(sh * 0.006))), 0.55, heat)
    for ox in (-aw * 0.8, aw * 0.8):
        ix = xc + ox
        heat = np.where((np.abs(X - ix) <= 1.5) & (rr >= arm - 2) & (rr < arm), 0.85, heat)
    left = np.floor((X + pos - dc * 0.5) / gap)
    xa = left * gap - pos + dc * 0.5
    v = (X - xa) / gap
    sag = sh * 0.06
    for drop, dip in ((-2.0, 1.0), (sh * 0.03, 1.25)):
        yw = arm + drop + sag * dip * 4.0 * v * (1.0 - v) - 0.5     # int() of it, on average
        heat = np.where(line(yw), 0.6, heat)
    # The train the other way.
    if pp >= 0.0:
        front = dc * (1.0 - pp * (T.PASS_LEN + 1.2))
        H = sh * T.TRAIN_TALL
        top_y = np.floor(yg - H)
        ua = (Xi - front) / dc
        where = (ua >= 0.0) & (ua < T.PASS_LEN) & (Xi >= 0) & (Xi < dc) & (rr >= max(0.0, np.floor(top_y - sh * 0.035)))
        val, cover = _carriage(Xi, rr, front, top_y, H, dc, table, hoff)
        heat = np.where(where & cover, val, heat)
    heat = np.where(Ys < 0.0, 0.0, heat)
    # The window, which does not jolt.
    inside = _inside(P, X, Y)
    e = 2 * hw
    rim = inside & ~(_inside(P, X - e, Y) & _inside(P, X + e, Y) & _inside(P, X, Y - e) & _inside(P, X, Y + e))
    heat = np.where(inside, heat, 0.0)
    return np.where(rim, 0.7, heat)


PAL = None


def _ctx(st, k, w=180 * 2, h=30 * 2, tempo=128.0):
    from spektr_audio.modes import Ctx
    from spektr_audio.palette import BUILTIN, Palette

    global PAL
    PAL = PAL or Palette(BUILTIN["magenta"])
    t = k / 60.0
    chroma = np.full(12, 0.1, np.float32)
    chroma[(k // 40) % 12] = 1.0                       # a melody note every two thirds of a second
    b = np.full(16, 0.5)
    beat = 60.0 / tempo
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=t, dt=1 / 60, energy=0.4, silent=False, palette=PAL, state=st, chroma=chroma,
               tempo_bpm=tempo, beat_phase=(t / beat) % 1.0, beat_in_bar=int(t / beat) % 4, bar_confidence=0.9)


def _frames(steps=(300, 420, 545), drop_at=400):
    """(floats, table, Python heat, star dots) at a few frames of one run."""
    st = {}
    out = []
    for k in range(max(steps) + 1):
        ctx = _ctx(st, k)
        P = T.night_train_gpu(ctx)
        if k == drop_at:
            st["train"]["pass"] = float(ctx.t)
        if k in steps:
            tr = st["train"]
            table = np.frombuffer(T.night_train_gpu_bytes(ctx, True), "<f4").astype(np.float64)
            heat = T._heat(ctx, tr, ctx.dot_rows, ctx.dot_cols)
            out.append((P.astype(np.float64), table, heat, tr["scene"]["stars_at"]))
    return out


def _compare(P, table, heat, stars):
    dr, dc = heat.shape
    y, x = np.mgrid[0:dr, 0:dc].astype(np.float64)
    twin = shade(P, table, x, y)
    keep = np.ones(heat.size, bool)
    keep[stars] = False
    keep = keep.reshape(heat.shape)
    return twin, np.abs(twin - heat)[keep]


def test_the_shaders_maths_give_the_terminals_light():
    seen_houses = seen_train = 0
    for P, table, heat, stars in _frames():
        twin, d = _compare(P, table, heat, stars)
        assert (d > 0.05).mean() < 0.04, f"{(d > 0.05).mean():.2%} of dots differ"
        assert abs(twin.mean() - heat.mean()) < 0.003
        seen_houses = max(seen_houses, int(P[21]))
        seen_train = max(seen_train, int(P[8] >= 0.0))
    assert seen_houses >= 3 and seen_train         # the village and the passing train were drawn


def test_the_numbers_are_laid_out_as_the_shader_reads_them():
    P, table, heat, _ = _frames(steps=(200,), drop_at=None)[0]
    assert P.size == T.GPU_FLOATS == 193
    dc, dr = int(P[0]), int(P[1])
    assert heat.shape == (dr, dc)
    assert table.size == int(P[18] + P[19] + P[20]) + 64 * 64 + 64
    lut = P[T.GPU_HEAD + 6 * T.MAX_HOUSES:]
    assert lut.size == 17 and ((lut >= 0) & (lut < 255)).all()


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SHADER.read_text(encoding="utf-8")
    assert "NTRAIN_FLOATS = 193" in src and "uniform vec4 uQ[49];" in src
    assert "P(176 + q)" in src and "int i = 32 + 6 * k;" in src and "k < 24" in src
    assert "NTRAIN_ID to (NIGHT_TRAIN_FS to NTRAIN_FLOATS)" in src
    bridge = (ROOT / "android/app/src/main/python/spektr_android.py").read_text(encoding="utf-8")
    assert '"Night Train": (39, "train", "night_train_gpu")' in bridge


def test_the_table_is_sent_once_a_size():
    st = {}
    for k in range(3):
        T.night_train_gpu(_ctx(st, k))
    assert T.night_train_gpu_bytes(_ctx(st, 3), False) == b""
    assert len(T.night_train_gpu_bytes(_ctx(st, 3), True)) > 0
