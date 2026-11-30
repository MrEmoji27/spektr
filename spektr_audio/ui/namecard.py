"""A mode's name, drawn in a font and moving its own way: the banner picture when the mode cannot draw small."""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from types import SimpleNamespace

import numpy as np
from rich.style import Style
from rich.text import Text

from .. import fonts
from .. import modes as mode_registry
from ..analysis import resample_bands
from ..render.palette import mix

BLANK = ord(" ")

EFFECTS = (
    "whirl", "meter", "bob", "scope", "sparkle", "rain", "glitch", "scan", "shine", "ripple",
    "assemble", "type", "marquee", "fire", "dissolve", "strobe", "stars", "snow", "drop", "pads",
    "beat",
)

PREFER = {
    "spectrum": ("meter", "pads", "drop", "scan", "shine"),
    "stereo": ("bob", "scope", "meter", "ripple", "shine"),
    "scope": ("scope", "beat", "bob", "scan"),
    "particles": ("sparkle", "assemble", "ripple", "fire", "stars", "snow"),
    "scenes": ("scan", "marquee", "ripple", "rain", "type", "stars"),
    "wild": ("glitch", "strobe", "drop", "assemble", "sparkle"),
    "lyric": ("type", "marquee", "bob"),
    "fields": ("whirl", "dissolve", "shine", "ripple", "bob", "scan", "glitch", "fire"),
    "lofi": ("rain", "snow", "fire", "dissolve"),
    "cosmos": ("stars", "sparkle", "ripple", "shine"),
    "jp": ("pads", "meter", "glitch", "strobe", "type", "marquee"),
}

# Each mode's effect. A family (FAMILIES) shares one font, so its members must move apart: no
# two members share an effect. A roomy effect needs two spare rows: never on a font over 5 rows.
PICK = {
    "Maelstrom": "whirl", "Maelstrom (o)": "dissolve", "Kaleidoscope": "whirl",
    "Matrix": "rain", "Rain": "rain", "Snow": "snow", "Ember": "fire", "Flame": "fire",
    "Fireworks": "sparkle", "Tetris": "drop", "Tetris Wide": "pads", "JP LED Wall": "pads",
    "ECG": "beat", "ECG (o)": "scope", "Boot": "type", "Bootleg": "glitch", "TTY": "scan", "Retro": "scan", "Shatter": "glitch",
    "Bars": "meter", "Supernova": "ripple", "Warp": "stars", "Tunnel": "ripple",
    "Sonar": "ripple", "Dither": "dissolve", "Lyrics": "type", "Lyric Line": "marquee", "Lyric Gonio": "whirl",
    "Lyric Gonio Hollow": "ripple", "Lyric Rain": "rain",
    "Wave": "scope",
    "Arc Storm": "shine", "Arcs": "assemble", "Auroras": "stars", "Band": "shine",
    "Bricks": "pads", "Bubbles": "sparkle", "Chladni": "scan", "Chladni (o)": "shine",
    "Chladni Extreme": "glitch", "Chladni Extreme (o)": "strobe", "Chladni Flow": "ripple",
    "Chladni Flow (o)": "whirl", "Columns": "drop", "Constellations": "stars",
    "Crosscurrent": "whirl", "Dither Storm": "strobe", "Dither Storm Extreme": "glitch",
    "Dune": "dissolve", "Gonio": "whirl", "Gonio Beat": "ripple", "Helix": "bob", "JP Bars": "meter",
    "JP Chords": "pads", "JP Drift": "type", "JP Panel": "meter", "JP Pulse": "beat",
    "JP Sequencer": "marquee", "JP Stack": "drop", "JP Tracker": "scan",
    "Keys": "shine", "Ladder": "scan", "Locket": "ripple", "Locket Beat": "beat",
    "Murmuration": "assemble", "Needle": "scope", "None": "bob", "Orbit": "whirl",
    "Plasma": "fire", "Plasma (o)": "dissolve", "Pulse": "beat", "Radial": "whirl",
    "Radial (o)": "shine", "Readout": "scan", "Riptide": "ripple", "Scatter": "sparkle",
    "Scope": "scan", "Scope (o)": "shine", "Shooting Star": "stars", "Spectro": "meter", "Star Trails": "stars",
    "Stereo": "shine", "Strings": "scope",
    "Tunnel In": "assemble", "Twin Storms": "glitch", "VFD": "strobe", "VU": "meter",
    "Valentine": "sparkle", "Valentine (o)": "ripple", "Vinyl": "scan", "Kaleidoscope (o)": "shine",
    "Kaleidoscope Ultra (o)": "sparkle", "Skyline": "stars", "Lanterns": "shine",
    "Mirror": "shine", "Night Train": "marquee", "Lighthouse": "scan", "Static Shooting Star": "rain",
    "Breakers": "ripple", "Accelerando": "strobe", "Spider Lily": "bob", "Higanbana": "dissolve",
    "Boombox": "meter", "ASCII Orb": "whirl", "Sonar (o)": "stars",
}

# Variations of one mode: they may share a name card font (MODE_FONTS). Every other mode has
# its own font.
FAMILIES = (
    ("Ladder", "Mirror"), ("Scope", "Scope (o)"), ("ECG", "ECG (o)"), ("Gonio", "Gonio Beat"),
    ("Radial", "Radial (o)"), ("Sonar", "Sonar (o)"), ("Tunnel", "Tunnel In"), ("Tetris", "Tetris Wide"),
    ("Lyrics", "Lyric Line", "Bootleg", "TTY", "Lyric Gonio", "Lyric Gonio Hollow", "Lyric Rain"),
    ("Plasma", "Plasma (o)"),
    ("Chladni", "Chladni (o)", "Chladni Flow", "Chladni Flow (o)", "Chladni Extreme", "Chladni Extreme (o)"),
    ("Kaleidoscope", "Kaleidoscope (o)", "Kaleidoscope Ultra (o)"), ("Dither", "Dither Storm", "Dither Storm Extreme"),
    ("Valentine", "Valentine (o)"), ("Locket", "Locket Beat"), ("Maelstrom", "Maelstrom (o)"),
    ("Shooting Star", "Static Shooting Star"),
)
# Font files that draw the same letters: one counts as the other.
FONT_TWINS = (
    ("alligator", "alligator2", "alligator3"), ("crawford", "crawford2"), ("stampate", "stampatello"),
    ("tubes-regular", "tubes-smushed"), ("sblood", "smpoison"), ("cosmic", "cosmike"),
    ("nancyj", "nancyj-improved", "nancyj-underlined"), ("fire-font-k", "fire-font-s"), ("banner", "oldbanner"),
    ("maxfour", "fourtops"), ("cursive", "slscript"), ("greek", "ntgreek"),
)

FONT_ORDER = ("rubifont", "pagga", "colossal", "ansi-compact")
FONT_SPARE = ("future-smooth", "kban", "ansi-shadow")
ALL_FONTS = FONT_ORDER + FONT_SPARE + ("cyberlarge", "def-leppard", "delta-corps-priest-1", "dos-rebel", "electronic", "shaded-blocky", "slant-relief", "terrace", "acidtronics", "sub-zero")

SPECTRUM_MODES = {"Bars", "Bricks", "Columns", "Ladder", "Mirror", "Readout"}

MODE_FONTS = {
    "Bars": "alligator",
    "Bricks": "ansi-shadow",
    "Columns": "mono9",
    "Ladder": "ogre",
    "Mirror": "ogre",
    "Readout": "lcd",
    "Stereo": "bigchief",
    "Wave": "slant",
    "Scope": "standard",
    "Scope (o)": "standard",
    "ECG": "wavy",
    "ECG (o)": "wavy",
    "Strings": "4max",
    "Helix": "broadway-kb",
    "Gonio": "hollywood",
    "Scatter": "kontoslant",
    "Flame": "5lineoblique",
    "Pulse": "lineblocks",
    "Arcs": "rounded",
    "Dune": "relief",
    "Ember": "shaded-blocky",
    "Gonio Beat": "drpepper",
    "Bubbles": "bubble",
    "Radial": "doom",
    "Radial (o)": "doom",
    "Sonar": "puffy",
    "Sonar (o)": "puffy",
    "Orbit": "crawford2",
    "Fireworks": "dietcola",
    "Murmuration": "maxiwi",
    "Retro": "banner3",
    "Auroras": "script",
    "Keys": "keyboard",
    "Band": "rammstein",
    "Boombox": "computer",
    "ASCII Orb": "alphabet",
    "Tunnel": "larry3d",
    "Tunnel In": "cricket",
    "Crosscurrent": "swan",
    "Riptide": "cola",
    "Twin Storms": "invita",
    "Arc Storm": "rubifont",
    "Shatter": "graffiti",
    "Tetris": "trek",
    "Tetris Wide": "tubes-regular",
    "Warp": "speed",
    "Matrix": "stellar",
    "Boot": "os2",
    "Lyrics": "eftifont",
    "Lyric Line": "eftifont",
    "Bootleg": "eftifont",
    "TTY": "eftifont",
    "Lyric Gonio": "eftifont",
    "Lyric Gonio Hollow": "eftifont",
    "Lyric Rain": "eftifont",
    "Spectro": "fender",
    "Plasma": "kban",
    "Plasma (o)": "kban",
    "Chladni": "bigfig",
    "Chladni (o)": "bigfig",
    "Chladni Flow": "bigfig",
    "Chladni Flow (o)": "bigfig",
    "Chladni Extreme": "bigfig",
    "Chladni Extreme (o)": "bigfig",
    "VFD": "bright",
    "Needle": "thin",
    "VU": "usaflag",
    "Kaleidoscope": "contessa",
    "Kaleidoscope (o)": "contessa",
    "Kaleidoscope Ultra (o)": "contessa",
    "Dither": "whimsy",
    "Dither Storm": "pagga",
    "Dither Storm Extreme": "mini",
    "Valentine": "stop",
    "Valentine (o)": "stop",
    "Locket": "varsity",
    "Locket Beat": "slide",
    "Maelstrom": "big",
    "Maelstrom (o)": "big",
    "Vinyl": "o8",
    "Rain": "lean",
    "Snow": "sub-zero",
    "Lanterns": "greek",
    "Skyline": "stacey",
    "Lighthouse": "rectangles",
    "Static Shooting Star": "straight",
    "Shooting Star": "straight",
    "Breakers": "gothic",
    "Accelerando": "smslant",
    "Night Train": "cursive",
    "Spider Lily": "thorned",
    "Higanbana": "santaclara",
    "Constellations": "shimrod",
    "Star Trails": "cybermedium",
    "Supernova": "elite",
    "JP Bars": "halfiwi",
    "JP Drift": "eftitalic",
    "JP Stack": "kompaktblk",
    "JP Pulse": "bell",
    "JP Sequencer": "geist-pixel",
    "JP LED Wall": "terminus-dots",
    "JP Chords": "stampatello",
    "JP Panel": "ansi-compact",
    "JP Tracker": "tombstone",
    "None": "thick",
}
ROOMY = frozenset({"bob", "snow", "drop", "fire", "scope", "beat"})
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0


def plan() -> dict[str, tuple[str, int]]:
    """Every mode's (effect, variant). No two modes share both."""
    return _plan(tuple((m.name, m.group) for m in mode_registry.MODES))


@lru_cache(maxsize=4)
def _plan(entries: tuple[tuple[str, str], ...]) -> dict[str, tuple[str, int]]:
    used: Counter = Counter()
    place: Counter = Counter()
    out: dict[str, tuple[str, int]] = {}
    for name, group in entries:
        prefs = PREFER.get(group, EFFECTS)
        turn = place[group]
        effect = PICK.get(name) or min(prefs, key=lambda e: (used[e], (prefs.index(e) - turn) % len(prefs)))
        place[group] += 1
        out[name] = (effect, used[effect])
        used[effect] += 1
    return out


def look_of(name: str, group: str = "") -> tuple[str, int]:
    got = plan().get(name)
    if got is not None:
        return got
    effect = EFFECTS[sum(name.encode("utf-8")) % len(EFFECTS)]
    return effect, 7 + sum(name.encode("utf-8")) % 13


@lru_cache(maxsize=128)
def _art(text: str, max_h: int, max_w: int, start: int, mode_name: str = ""):
    to_try = []
    if mode_name in MODE_FONTS:
        banner_font = MODE_FONTS[mode_name]
        if banner_font in fonts.BANNER_FONTS or banner_font in fonts.FONTS:
            to_try.append(banner_font)
    to_try.extend(fonts.FONTS.keys())
    for key in to_try:
        font = fonts.load(key)
        if font is None:
            continue
        line = fonts.prepare(text, font)
        art = fonts.render(key, line) if line else None
        if art is not None and art.height <= max_h and art.width <= max_w:
            return art.chars.astype(np.int64), np.asarray(art.owner, dtype=np.int64)
    flat = " ".join(text.upper()) if len(text) * 2 - 1 <= max_w else text.upper()[:max_w]
    owner, n = [], 0
    for ch in flat:
        owner.append(n if ch != " " else -1)
        n += ch != " "
    return np.array([[ord(c) for c in flat]], dtype=np.int64), np.array(owner, dtype=np.int64)


def _shown_name(name: str) -> str:
    return name[:-4] if name.endswith(" (o)") else name


def _grid(name: str, effect: str, v: int, w: int, h: int):
    room = h - 2 if effect in ROOMY and h >= 5 else h
    chars, owner = _art(_shown_name(name), max(1, room), w, v * 3 + len(name), name)
    ah, aw = chars.shape
    y0, x0 = (h - ah) // 2, (w - aw) // 2
    G = np.full((h, w), BLANK, dtype=np.int64)
    G[y0:y0 + ah, x0:x0 + aw] = chars
    own = np.full(w, -1, dtype=np.int64)
    own[x0:x0 + aw] = owner[:aw]
    return G, own, y0, x0, ah, aw


@lru_cache(maxsize=512)
def _style(colour: str) -> Style:
    return Style(color=colour)


def frame(name: str, group: str, w: int, h: int, t: float, bands, wave, energy: float,
          pulse: float, palette, paper: str, boost: float = 0.0) -> list[Text]:
    """``h`` rows of ``w`` cells: the name in a font, moving in this mode's own way."""
    if w < 4 or h < 1:
        return []
    effect, v = look_of(name, group)
    G, own, y0, x0, ah, aw = _grid(name, effect, v, w, h)
    yy, xx = np.mgrid[0:h, 0:w]
    if bands is not None and len(bands):
        levels = np.clip(resample_bands(np.asarray(bands, dtype=np.float64), w), 0.0, 1.0)
    else:
        levels = np.zeros(w)
    if wave is not None and len(wave):
        wv = np.asarray(wave, dtype=np.float64)
        wv = np.interp(np.linspace(0, len(wv) - 1, w), np.arange(len(wv)), wv)
        peak = float(np.abs(wv).max())
        wv = wv / peak if peak > 1e-6 else wv * 0.0
    else:
        wv = np.zeros(w)
    axis = v % 3
    grad = (xx / max(1, w - 1), yy / max(1, h - 1), (xx / max(1, w - 1) + yy / max(1, h - 1)) / 2)[axis]
    g = SimpleNamespace(
        G=G, M=G != BLANK, own=own, y0=y0, x0=x0, ah=ah, aw=aw, h=h, w=w, yy=yy, xx=xx,
        cy=(h - 1) / 2.0, cx=(w - 1) / 2.0, t=t, v=v, dir=1 if v % 2 == 0 else -1,
        speed=1.0 + 0.25 * ((v // 2) % 3), k=1.0 + 0.3 * (v % 3),
        e=float(np.clip(energy * 2.0, 0.0, 1.0)), p=float(np.clip(pulse, 0.0, 1.0)),
        levels=levels, wave=wv, grad=(grad + t * 0.04 * (1 + v % 2)) % 1.0,
        seed=(sum(name.encode("utf-8")) * 2654435761) & 0xFFFFFFFF,
    )
    out_g, L, K = EFFECT_FN[effect](g)
    if name in SPECTRUM_MODES:
        rng = np.random.default_rng((int(g.t * 20) * 1103 + g.seed) & 0xFFFFFFFF)
        sparkle = (out_g != BLANK) & (rng.random((g.h, g.w)) < 0.08 + 0.04 * g.e)
        L = np.where(sparkle, np.minimum(L + 0.3, 1.0), L)
        out_g = np.where(sparkle, ord("✦"), out_g)
    return _to_text(out_g, np.clip(L + boost, 0.0, 1.0), K, palette, paper)


def _to_text(G, L, K, palette, paper: str) -> list[Text]:
    hue = palette.hue_now(G.shape[1])
    idx = palette.lit(palette.indices(L), hue[None, :])
    deco = mix(paper, palette.hexes[int(palette.lit(palette.index(0.55), float(hue[G.shape[1] // 2])))], 0.5)
    rows = []
    for y in range(G.shape[0]):
        row = Text(no_wrap=True, overflow="crop")
        run, colour = [], None
        for x in range(G.shape[1]):
            kind = K[y, x]
            c = None if kind == 0 or G[y, x] == BLANK else (deco if kind == 2 else palette.hexes[idx[y, x]])
            ch = chr(G[y, x]) if c is not None else " "
            if c != colour and run:
                row.append("".join(run), _style(colour) if colour else None)
                run = []
            colour = c
            run.append(ch)
        if run:
            row.append("".join(run), _style(colour) if colour else None)
        rows.append(row)
    return rows


def _base(g, lo: float = 0.38) -> np.ndarray:
    return lo + (1.0 - lo) * 0.8 * g.grad


def _kinds(M, deco=None) -> np.ndarray:
    K = M.astype(np.int64)
    if deco is not None:
        K = np.where(deco & ~M, 2, K)
    return K


def _shift_cols(g, off) -> np.ndarray:
    src = g.yy - off[None, :]
    ok = (src >= 0) & (src < g.h)
    return np.where(ok, g.G[np.clip(src, 0, g.h - 1), g.xx], BLANK)


def _shift_rows(g, off) -> np.ndarray:
    src = g.xx - off[:, None]
    ok = (src >= 0) & (src < g.w)
    return np.where(ok, g.G[g.yy, np.clip(src, 0, g.w - 1)], BLANK)


def _trace(g, row) -> tuple[np.ndarray, np.ndarray]:
    """A line through one row per column, with slope glyphs: (chars, on)."""
    row = np.clip(row, 0, g.h - 1)
    nxt = np.append(row[1:], row[-1])
    on = g.yy == row[None, :]
    glyph = np.where(nxt < row, ord("╱"), np.where(nxt > row, ord("╲"), ord("─")))
    return np.broadcast_to(glyph, (g.h, g.w)), on


def _whirl(g):
    dy, dx = (g.yy - g.cy) * 2.0, g.xx - g.cx
    arms = 2 + g.v % 3
    s = (np.arctan2(dy, dx) / (2 * np.pi) * arms + np.hypot(dy, dx) * 0.09
         - g.t * 0.5 * g.speed * g.dir) % 1.0
    swirl = 0.5 + 0.5 * np.cos(2 * np.pi * s)
    deco = s < 0.10 + 0.08 * g.e
    G = np.where(deco & ~g.M, ord("·"), g.G)
    L = np.where(g.M, 0.3 + 0.7 * swirl * (0.6 + 0.4 * g.e) + 0.2 * g.p, 0.0)
    return G, L, _kinds(g.M, deco)


def _meter(g):
    idle = (0.55 + 0.45 * np.sin(g.xx[0] * 0.25 * g.k - g.t * 2.5 * g.speed)) * max(0.0, 1.0 - g.e * 4)
    lv = np.clip(np.maximum(g.levels, idle), 0.0, 1.0)
    fill = np.ceil(lv * g.ah)
    if g.dir > 0:
        lit = g.yy >= (g.y0 + g.ah - fill)[None, :]
    else:
        lit = g.yy < (g.y0 + fill)[None, :]
    L = np.where(lit, 0.45 + 0.55 * lv[None, :], 0.2)
    K = np.where(g.M, np.where(lit, 1, 2), 0)
    return g.G, L, K


def _bob(g):
    room = g.h - g.ah
    amp = room / 2.0 * (0.6 + 0.4 * g.e)
    off = np.rint(amp * np.sin(g.xx[0] * 0.3 * g.k - g.t * 3.0 * g.speed * g.dir)).astype(np.int64)
    G = _shift_cols(g, off)
    M = G != BLANK
    L = np.where(M, 0.4 + 0.6 * (0.5 + 0.5 * np.sin(g.xx * 0.15 - g.t * 2.0 * g.dir)), 0.0)
    return G, L, M.astype(np.int64)


def _scope(g):
    idle = 0.6 * np.sin(g.xx[0] * 0.25 * g.k - g.t * 4.0 * g.speed) * max(0.0, 1.0 - g.e * 3)
    wv = np.clip(g.wave * (0.4 + 0.6 * g.e) + idle, -1.0, 1.0)
    row = np.rint(g.cy + wv * (g.h / 2.0 - 0.5) * g.dir).astype(np.int64)
    glyph, on = _trace(g, row)
    near = np.abs(g.yy - np.clip(row, 0, g.h - 1)[None, :]) <= 1
    line = on & ~g.M
    G = np.where(line, glyph, g.G)
    L = np.where(g.M, np.where(near, 1.0, 0.4), 0.6)
    return G, L, (g.M | line).astype(np.int64)


def _sparkle(g):
    rng = np.random.default_rng((int(g.t * 8 * g.speed) * 7919 + g.seed) & 0xFFFFFFFF)
    roll = rng.random((g.h, g.w))
    flash = g.M & (roll < 0.06 + 0.25 * g.e + 0.2 * g.p)
    twinkle = ~g.M & (roll < 0.015 + 0.05 * g.e)
    G = np.where(twinkle, np.where(roll < 0.006, ord("•"), ord("·")), g.G)
    L = np.where(g.M, np.where(flash, 1.0, _base(g)), 0.85)
    return G, L, (g.M | twinkle).astype(np.int64)


def _rain(g):
    rng = np.random.default_rng(g.seed)
    spd, phase = rng.uniform(0.6, 1.4, g.w), rng.random(g.w)
    span = g.h + 6
    head = (g.t * g.speed * 6.0 * spd + phase * span) % span - 3
    d = head[None, :] - g.yy if g.dir > 0 else g.yy - (g.h - 1 - head[None, :])
    trail = (d >= 0) & (d < 4)
    glow = np.where(trail, 1.0 - d / 4.0, 0.0)
    drops = trail & ~g.M & (glow > 0.2)
    G = np.where(drops, np.where(d < 1, ord("│"), ord("╎")), g.G)
    L = np.where(g.M, 0.3 + 0.7 * glow, 0.4 + 0.6 * glow)
    return G, L, (g.M | drops).astype(np.int64)


def _glitch(g):
    step = int(g.t * (3 + 6 * g.e) * g.speed)
    rng = np.random.default_rng((step * 31 + g.seed) & 0xFFFFFFFF)
    hit = rng.random() < 0.35 + 0.5 * g.p
    shift = rng.integers(-2, 3, size=g.h) * g.dir if hit else np.zeros(g.h, dtype=np.int64)
    G = _shift_rows(g, shift)
    noise = (rng.random((g.h, g.w)) < (0.05 + 0.12 * g.e if hit else 0.0)) & (G != BLANK)
    blocks = np.array([ord("░"), ord("▒"), ord("▓")])[rng.integers(0, 3, size=(g.h, g.w))]
    G = np.where(noise, blocks, G)
    M = G != BLANK
    L = np.where(noise, 1.0, _base(g))
    return G, L, M.astype(np.int64)


def _scan(g):
    period = g.h + 2
    ys = (g.t * 1.6 * g.speed) % period - 1
    if g.dir < 0:
        ys = g.h - 1 - ys
    glow = np.exp(-((g.yy - ys) ** 2) / 1.5)
    line = ~g.M & (np.abs(g.yy - ys) < 0.5)
    G = np.where(line, ord("─"), g.G)
    L = np.where(g.M, (0.3 + 0.7 * glow) * np.where(g.yy % 2, 0.85, 1.0), 0.0)
    return G, L, _kinds(g.M, line)


def _shine(g):
    span = g.w + 3 * g.h + 10
    pos = (g.t * 14.0 * g.speed) % span - 5
    x = g.xx if g.dir > 0 else g.w - 1 - g.xx
    glow = np.exp(-((x + g.yy * 1.5 - pos) ** 2) / 5.0)
    L = np.where(g.M, 0.35 + 0.65 * glow + 0.2 * g.e, 0.0)
    return g.G, L, g.M.astype(np.int64)


def _ripple(g):
    r = np.hypot((g.xx - g.cx) / 2.0, g.yy - g.cy)
    maxr = float(np.hypot(g.w / 4.0, g.h / 2.0)) + 1.0
    u = (g.t * 0.45 * g.speed) % 1.0
    R = (u if g.dir > 0 else 1.0 - u) * maxr
    ring = np.minimum(np.abs(r - R), np.abs(r - (R + maxr / 2.0) % maxr))
    glow = np.exp(-ring ** 2 / 0.6)
    deco = ~g.M & (ring < 0.45)
    G = np.where(deco, ord("·"), g.G)
    L = np.where(g.M, 0.3 + 0.7 * glow + 0.15 * g.p, 0.0)
    return G, L, _kinds(g.M, deco)


def _ease(f: float) -> float:
    f = min(1.0, max(0.0, f))
    return f * f * (3.0 - 2.0 * f)


def _assemble(g):
    u = (g.t * g.speed / 4.0) % 1.0
    k = 1.0 - _ease(u / 0.35) if u < 0.35 else 0.0 if u < 0.75 else _ease((u - 0.75) / 0.25)
    ys, xs = np.nonzero(g.M)
    rng = np.random.default_rng(g.seed)
    dx = rng.uniform(-g.w / 2.0, g.w / 2.0, len(xs))
    dy = rng.uniform(-g.h, g.h, len(ys))
    if g.dir < 0:
        dx = np.abs(dx) + g.w / 3.0
    ny, nx = np.rint(ys + dy * k).astype(np.int64), np.rint(xs + dx * k).astype(np.int64)
    ok = (ny >= 0) & (ny < g.h) & (nx >= 0) & (nx < g.w)
    G = np.full((g.h, g.w), BLANK, dtype=np.int64)
    G[ny[ok], nx[ok]] = g.G[ys[ok], xs[ok]]
    M = G != BLANK
    L = np.where(M, _base(g) * (1.0 - 0.4 * k) + 0.2 * (1.0 - k), 0.0)
    return G, L, M.astype(np.int64)


def _type(g):
    reveal = max(1.2, 0.07 * g.aw) / g.speed
    u = g.t % (reveal + 2.0)
    upto = g.x0 + int(g.aw * min(1.0, u / reveal))
    shown = g.M & (g.xx < upto)
    G = np.where(shown, g.G, BLANK)
    cursor = (g.xx == min(upto, g.w - 1)) & (g.yy >= g.y0) & (g.yy < g.y0 + g.ah)
    if u < reveal or int(g.t * 3) % 2 == 0:
        G = np.where(cursor, ord("▌"), G)
    else:
        cursor = np.zeros_like(cursor)
    L = np.where(cursor, 1.0, _base(g, 0.45))
    return G, L, ((G != BLANK) | cursor).astype(np.int64)


def _marquee(g):
    period = max(g.w, g.aw + 8)
    band = np.full((g.h, period), BLANK, dtype=np.int64)
    band[:, :g.aw] = g.G[:, g.x0:g.x0 + g.aw]
    off = int(g.t * 7.0 * g.speed) % period * g.dir
    G = np.roll(band, off + (g.w - g.aw) // 2, axis=1)[:, :g.w]
    under = g.y0 + g.ah
    dots = np.zeros((g.h, g.w), dtype=bool)
    if under < g.h:
        dots[under] = (g.xx[0] + int(g.t * 5) * g.dir) % 3 == 0
    G = np.where(dots & (G == BLANK), ord("·"), G)
    M = (G != BLANK) & ~dots
    L = np.where(M, 0.4 + 0.6 * (0.5 + 0.5 * np.sin(g.xx * 0.2 + g.t * 2.0)), 0.0)
    return G, L, _kinds(M, dots)


def _fire(g):
    heat = (g.yy + 1) / g.h
    flick = 0.5 + 0.5 * np.sin(g.xx * 0.9 * g.k + g.t * 9.0 * g.speed) * np.sin(g.xx * 0.37 - g.t * 5.0 + g.yy * 1.3)
    H = np.clip(heat * 0.6 + flick * 0.5 * (0.6 + 0.6 * g.e), 0.0, 1.0)
    below = np.zeros_like(g.M)
    below[:-1] |= g.M[1:]
    below[:-2] |= g.M[2:]
    rng = np.random.default_rng((int(g.t * 12) * 131 + g.seed) & 0xFFFFFFFF)
    flame = below & ~g.M & (rng.random((g.h, g.w)) < H * (0.35 + 0.4 * g.e))
    G = np.where(flame, np.where(H > 0.6, ord("^"), ord("'")), g.G)
    L = np.where(g.M, 0.25 + 0.75 * H, H * 0.8)
    return G, L, (g.M | flame).astype(np.int64)


def _dissolve(g):
    B = BAYER[g.yy % 4, g.xx % 4]
    th = np.clip(0.55 + 0.45 * np.sin(g.t * 1.4 * g.speed + g.xx * 0.08 * g.dir) + 0.3 * g.e, 0.1, 1.05)
    show = g.M & (B < th)
    hidden = g.M & ~show
    G = np.where(hidden, ord("░"), g.G)
    L = np.where(show, _base(g, 0.4), 0.2)
    K = np.where(show, 1, np.where(hidden, 2, 0))
    return G, L, K


def _strobe(g):
    fill = int(g.t * g.speed) % 2 == 1 or g.p > 0.65
    solid = (ord("█"), ord("▓"), ord("▒"))[g.v % 3]
    G = np.where(g.M & fill, solid, g.G)
    L = np.where(g.M, 0.95 if fill else _base(g, 0.4), 0.0)
    return G, L, g.M.astype(np.int64)


def _stars(g):
    rng = np.random.default_rng(g.seed)
    n = max(4, g.w * g.h // 6)
    sx, sy, depth = rng.uniform(0, g.w, n), rng.integers(0, g.h, n), rng.integers(1, 4, n)
    x = ((sx - g.t * g.speed * depth * 3.0 * g.dir) % g.w).astype(np.int64)
    G = g.G.copy()
    L = np.where(g.M, 0.5 + 0.3 * np.sin(g.t * 1.5) + 0.3 * g.e, 0.0)
    K = g.M.astype(np.int64)
    free = ~g.M[sy, x]
    glyph = np.array([0, ord("·"), ord("+"), ord("*")])[depth]
    G[sy[free], x[free]] = glyph[free]
    K[sy[free], x[free]] = np.where(depth[free] == 3, 1, 2)
    L[sy[free], x[free]] = 0.75
    return G, L, K


def _snow(g):
    rng = np.random.default_rng(g.seed)
    n = max(4, g.w * g.h // 8)
    sx, phase, fs = rng.uniform(0, g.w, n), rng.random(n), rng.uniform(0.6, 1.4, n)
    y = ((phase * (g.h + 2) + g.t * g.speed * 1.5 * fs) % (g.h + 2) - 1).astype(np.int64)
    x = ((sx + np.sin(g.t * 1.2 + phase * 6.0) * 1.5 * g.dir) % g.w).astype(np.int64)
    ok = (y >= 0) & (y < g.h)
    y, x, fs = y[ok], x[ok], fs[ok]
    free = ~g.M[y, x]
    top = g.M.copy()
    top[1:] &= ~g.M[:-1]
    G = g.G.copy()
    L = np.where(top, 1.0, np.where(g.M, _base(g, 0.35) * 0.85, 0.0))
    K = g.M.astype(np.int64)
    G[y[free], x[free]] = np.where(fs[free] > 1.0, ord("*"), ord("·"))
    K[y[free], x[free]] = np.where(fs[free] > 1.0, 1, 2)
    L[y[free], x[free]] = 0.9
    return G, L, K


def _drop(g):
    letters = int(g.own.max()) + 1 if (g.own >= 0).any() else 1
    gap = 0.18 / g.speed
    fall = 0.3 / g.speed
    cycle = letters * gap + fall + 1.6
    u = g.t % cycle
    clearing = u > cycle - 0.4
    offs = np.zeros(g.w, dtype=np.int64)
    for x in range(g.w):
        i = g.own[x]
        if i < 0:
            continue
        f = u - i * gap
        offs[x] = -(g.y0 + g.ah) if f < 0 else -int(round(max(0.0, 1.0 - f / fall) * (g.y0 + g.ah)))
    G = _shift_cols(g, offs)
    if clearing and int(g.t * 10) % 2:
        G = np.where(G != BLANK, ord("█"), G)
    M = G != BLANK
    L = np.where(M, 1.0 if clearing else _base(g, 0.45), 0.0)
    return G, L, M.astype(np.int64)


def _pads(g):
    step = int(g.t * 4.0 * g.speed)
    shape = (g.v + step // 16) % 4
    s = step % 16
    px, py = g.xx // 2, g.yy
    cx, cy = g.cx / 2.0, g.cy
    if shape == 0:
        lit = np.abs(np.maximum(np.abs(px - cx) / 2.0, np.abs(py - cy)) - s % 8 / 2.0) < 0.6
    elif shape == 1:
        lit = (px % 8) == (s % 8 if g.dir > 0 else 7 - s % 8)
    elif shape == 2:
        lit = (px + py + s) % 2 == 0
    else:
        lit = py >= g.h - 1 - (s % 8) * g.h / 8.0
    box = (g.yy >= g.y0) & (g.yy < g.y0 + g.ah) & (g.xx >= g.x0 - 1) & (g.xx <= g.x0 + g.aw)
    deco = ~g.M & ~box & (g.xx % 2 == 0)
    G = np.where(deco, ord("·"), g.G)
    L = np.where(lit, 1.0, 0.5)
    K = np.where(g.M, np.where(lit, 1, 2), np.where(deco, np.where(lit, 1, 2), 0))
    return G, L, K


def _beat(g):
    base = g.h - 1 if g.h - g.ah >= 2 else int(g.cy)
    head = int((g.t * 0.7 * g.speed) % 1.2 * g.w)
    d = g.xx[0] - head if g.dir > 0 else head - g.xx[0]
    spike = np.where(d == 0, -(g.h // 2) - int(g.p * 2), np.where(d == -1, -1, np.where(d == 1, 1, 0)))
    row = base + spike
    glyph, on = _trace(g, row)
    behind = (d <= 0)[None, :] & (d > -g.w)[None, :]
    line = on & ~g.M & behind
    G = np.where(line, glyph, g.G)
    fade = np.clip(1.0 + d / (g.w * 0.6), 0.15, 1.0)[None, :]
    glow = np.exp(-((g.xx - head) / 4.0) ** 2)
    L = np.where(g.M, 0.35 + 0.65 * glow, 0.3 + 0.7 * fade)
    return G, L, (g.M | line).astype(np.int64)


EFFECT_FN = {
    "whirl": _whirl, "meter": _meter, "bob": _bob, "scope": _scope, "sparkle": _sparkle,
    "rain": _rain, "glitch": _glitch, "scan": _scan, "shine": _shine, "ripple": _ripple,
    "assemble": _assemble, "type": _type, "marquee": _marquee, "fire": _fire,
    "dissolve": _dissolve, "strobe": _strobe, "stars": _stars, "snow": _snow, "drop": _drop,
    "pads": _pads, "beat": _beat,
}
