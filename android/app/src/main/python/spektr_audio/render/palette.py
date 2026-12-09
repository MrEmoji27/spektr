"""Theme registry and colour ramps."""

from __future__ import annotations

import colorsys
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from rich.color import Color
from rich.style import Style

from .. import config as _config
from . import palette

RAMP_STEPS = 64
_GAMMA = 2.2

_RLE_MAX_RGB = 10
_RLE_MAX_TOL = 3


def hex_to_rgb(value) -> tuple[int, int, int]:
    text = str(value).strip().lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    try:
        return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
    except (ValueError, IndexError):
        return 255, 255, 255


def rgb_to_hex(rgb) -> str:
    r, g, b = (max(0, min(255, int(round(c)))) for c in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def _to_linear(rgb: np.ndarray) -> np.ndarray:
    return np.power(np.clip(rgb, 0, 255) / 255.0, _GAMMA)


def _to_srgb(lin: np.ndarray) -> np.ndarray:
    return np.power(np.clip(lin, 0.0, 1.0), 1.0 / _GAMMA) * 255.0


def mix(a, b, t: float) -> str:
    """Blend two colours in linear light."""
    x = _to_linear(np.array(hex_to_rgb(a), dtype=np.float64))
    y = _to_linear(np.array(hex_to_rgb(b), dtype=np.float64))
    return rgb_to_hex(_to_srgb(x + (y - x) * t))


def _luminance(colour) -> float:
    r, g, b = _to_linear(np.array(hex_to_rgb(colour), dtype=np.float64))
    return float(0.2126 * r + 0.7152 * g + 0.0722 * b)


def hex_to_hsl(colour) -> tuple[float, float, float]:
    """``(hue 0..1, saturation 0..1, lightness 0..1)``."""
    r, g, b = (c / 255.0 for c in hex_to_rgb(colour))
    hue, lightness, saturation = colorsys.rgb_to_hls(r, g, b)
    return hue, saturation, lightness


def hsl_to_hex(hue: float, saturation: float, lightness: float) -> str:
    hue = hue % 1.0
    saturation = min(1.0, max(0.0, saturation))
    lightness = min(1.0, max(0.0, lightness))
    r, g, b = colorsys.hls_to_rgb(hue, lightness, saturation)
    return rgb_to_hex((r * 255.0, g * 255.0, b * 255.0))


def rgb_distance(a, b) -> float:
    """Straight-line distance in unit RGB, 0..sqrt(3)."""
    x = np.array(hex_to_rgb(a), dtype=np.float64) / 255.0
    y = np.array(hex_to_rgb(b), dtype=np.float64) / 255.0
    return float(np.sqrt(((x - y) ** 2).sum()))


def contrast_ratio(a, b) -> float:
    """WCAG contrast ratio, 1..21."""
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


NAMED_COLOURS: dict[str, str] = {
    "black": "#000000", "grey": "#808080", "silver": "#c0c0c0", "white": "#ffffff",
    "brown": "#8b4513", "maroon": "#800000", "olive": "#808000",
    "red": "#ff0000", "crimson": "#dc143c", "scarlet": "#ff2400", "rust": "#b7410e",
    "tomato": "#ff6347", "coral": "#ff7f50", "salmon": "#fa8072",
    "orange": "#ff7f00", "amber": "#ffb000", "gold": "#ffd700", "khaki": "#c3b091",
    "yellow": "#ffff00", "lime": "#7fff00", "chartreuse": "#ccff00",
    "green": "#00cc33", "emerald": "#00c853", "mint": "#00ff7f",
    "teal": "#00b8a8", "turquoise": "#40e0d0", "cyan": "#00ffff",
    "sky": "#3aa0ff", "azure": "#1e90ff", "royal": "#4169e1", "blue": "#0000ff",
    "navy": "#000080", "indigo": "#4b0082", "violet": "#8a2be2",
    "purple": "#a020f0", "orchid": "#da70d6", "magenta": "#ff00ff",
    "pink": "#ff69b4", "hot pink": "#ff1493", "rose": "#ff2e88", "wine": "#722f37",
    "lavender": "#b57edc", "slate": "#708090", "champagne": "#f7e7ce",
}


def resolve_colour(text: str) -> str | None:
    """Free text -> a canonical ``#rrggbb``, or None if it is not a colour."""
    t = str(text).strip()
    if not t:
        return None
    low = t.lower()
    if low in NAMED_COLOURS:
        return NAMED_COLOURS[low]
    if t.startswith("#"):
        t = t[1:]
    if len(t) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in t):
        return "#" + (t if len(t) == 6 else "".join(c * 2 for c in t)).lower()
    return None


MIN_ANCHOR_DISTANCE = 0.18
MIN_FG_CONTRAST = 4.5


def theme_visibility_problems(theme: "Theme") -> list[str]:
    """Why this theme would be hard to see, as human-readable lines."""
    bad = []
    for label, colour in (("low", theme.low), ("mid", theme.mid), ("high", theme.high)):
        d = rgb_distance(colour, theme.bg)
        if d < MIN_ANCHOR_DISTANCE:
            bad.append(
                f"{label} anchor {colour} is only {d:.2f} from bg {theme.bg} — nearly invisible"
            )
    ratio = contrast_ratio(theme.fg, theme.bg)
    if ratio < MIN_FG_CONTRAST:
        bad.append(f"fg/bg contrast is {ratio:.2f}, below WCAG AA's {MIN_FG_CONTRAST}")
    return bad


def derive_bg(low: str, mid: str, high: str) -> str:
    """A background for a theme whose ramp anchors are already chosen."""
    hue, sat, _ = hex_to_hsl(low)
    for lightness in (0.07, 0.05, 0.03):
        candidate = hsl_to_hex(hue, sat * 0.5, lightness)
        if all(
            rgb_distance(c, candidate) >= MIN_ANCHOR_DISTANCE + 0.04
            for c in (low, mid, high)
        ):
            return candidate
    return "#000000"


def derive_fg(high: str, bg: str) -> str:
    """Readable body text for a derived theme: a pale tint of the hot anchor."""
    hue, sat, _ = hex_to_hsl(high)
    for lightness in (0.86, 0.90, 0.94, 0.98):
        candidate = hsl_to_hex(hue, sat * 0.25, lightness)
        if contrast_ratio(candidate, bg) >= MIN_FG_CONTRAST + 0.5:
            return candidate
    return "#ffffff"


@dataclass(frozen=True)
class Theme:
    name: str
    low: str
    mid: str
    high: str
    bg: str = "#000000"
    fg: str = "#ffffff"
    accent: str = ""
    animated: bool = False
    ramp: tuple[str, ...] | None = None


def _t(name, low, mid, high, bg, fg, accent="", animated=False, ramp=None) -> tuple[str, Theme]:
    return name, Theme(name, low, mid, high, bg, fg, accent, animated, ramp)


BUILTIN: dict[str, Theme] = dict(
    [
        _t("classic", "#00ff41", "#ffb000", "#ff3300", "#000000", "#e0e0e0", "#ffb000"),
        _t("gruvbox", "#b8bb26", "#fabd2f", "#fb4934", "#282828", "#ebdbb2", "#83a598"),
        _t(
            "catppuccin",
            "#a6e3a1",
            "#f9e2af",
            "#f38ba8",
            "#1e1e2e",
            "#cdd6f4",
            "#cba6f7",
        ),
        _t(
            "catppuccin-latte",
            "#40a02b",
            "#df8e1d",
            "#d20f39",
            "#eff1f5",
            "#4c4f69",
            "#8839ef",
        ),
        _t("dracula", "#50fa7b", "#f1fa8c", "#ff5555", "#282a36", "#f8f8f2", "#bd93f9"),
        _t("nord", "#a3be8c", "#ebcb8b", "#bf616a", "#2e3440", "#d8dee9", "#88c0d0"),
        _t(
            "tokyo-night",
            "#9ece6a",
            "#e0af68",
            "#f7768e",
            "#1a1b26",
            "#c0caf5",
            "#7aa2f7",
        ),
        _t(
            "rose-pine",
            "#9ccfd8",
            "#f6c177",
            "#eb6f92",
            "#191724",
            "#e0def4",
            "#c4a7e7",
        ),
        _t(
            "everforest",
            "#a7c080",
            "#dbbc7f",
            "#e67e80",
            "#2d353b",
            "#d3c6aa",
            "#7fbbb3",
        ),
        _t(
            "kanagawa", "#98bb6c", "#e6c384", "#e46876", "#1f1f28", "#dcd7ba", "#7e9cd8"
        ),
        _t(
            "ayu-mirage",
            "#bae67e",
            "#ffcc66",
            "#f28779",
            "#1f2430",
            "#cbccc6",
            "#73d0ff",
        ),
        _t("monokai", "#a6e22e", "#e6db74", "#f92672", "#272822", "#f8f8f2", "#66d9ef"),
        _t(
            "solarized",
            "#859900",
            "#b58900",
            "#dc322f",
            "#002b36",
            "#839496",
            "#268bd2",
        ),
        _t(
            "nightfox", "#81b29a", "#dbc074", "#c94f6d", "#192330", "#cdcecf", "#719cff"
        ),
        _t(
            "oxocarbon",
            "#3ddbd9",
            "#33b1ff",
            "#be95ff",
            "#161616",
            "#f2f4f8",
            "#ee5396",
        ),
        _t("miasma", "#78834b", "#bb7744", "#e0a363", "#222222", "#c2c2b0", "#8f6f5f"),
        _t(
            "osaka-jade",
            "#43a58a",
            "#8ec07c",
            "#e06c75",
            "#111c18",
            "#c1c8c4",
            "#549e6a",
        ),
        _t(
            "ristretto",
            "#adda78",
            "#f9cc6c",
            "#fd6883",
            "#2c2525",
            "#e6d9db",
            "#f38d70",
        ),
        _t(
            "flexoki-light",
            "#66800b",
            "#ad8301",
            "#af3029",
            "#fffcf0",
            "#100f0f",
            "#205ea6",
        ),
        _t(
            "hackerman",
            "#005f11",
            "#00cc33",
            "#00ff41",
            "#000000",
            "#00ff41",
            "#00ff41",
        ),
        _t("ember", "#6b2d00", "#ff7a18", "#ffd166", "#17110d", "#f0e0d0", "#ff7a18"),
        _t(
            "ethereal", "#6affc2", "#7ab8ff", "#d3a4ff", "#0f1020", "#e8e8ff", "#9d7aff"
        ),
        _t(
            "synthwave",
            "#03edf9",
            "#ff7edb",
            "#fede5d",
            "#241b2f",
            "#f4eee4",
            "#ff7edb",
        ),
        _t(
            "blade-runner",
            "#00e5ff",
            "#b14aed",
            "#ff2e88",
            "#0b0c17",
            "#d6deeb",
            "#00e5ff",
        ),
        _t(
            "nostromo", "#4a2600", "#ff8c00", "#ffd08a", "#0d0700", "#ffb454", "#ff8c00"
        ),
        _t("plasma", "#0d0887", "#cc4778", "#f0f921", "#0a0612", "#f0e8ff", "#cc4778"),
        _t("viridis", "#440154", "#21918c", "#fde725", "#0b0a12", "#e8f0e8", "#21918c"),
        _t("ice", "#0a2a5e", "#3aa0ff", "#e8f6ff", "#050b16", "#cfe6ff", "#3aa0ff"),
        _t(
            "matte-black",
            "#4a4a4a",
            "#8a8a8a",
            "#d5d5d5",
            "#121212",
            "#bcbcbc",
            "#eaeaea",
        ),
        _t(
            "vantablack",
            "#333333",
            "#888888",
            "#ffffff",
            "#000000",
            "#ffffff",
            "#ffffff",
        ),
        _t(
            "nightfly", "#a1cd5e", "#e3d18a", "#fc514e", "#011627", "#c3ccdc", "#82aaff"
        ),
        _t(
            "material", "#c3e88d", "#ffcb6b", "#f07178", "#263238", "#eeffff", "#82aaff"
        ),
        _t("gotham", "#2aa889", "#edb443", "#d26937", "#0c1014", "#98d1ce", "#195466"),
        _t("oceanic", "#99c794", "#fac863", "#ec5f67", "#1b2b34", "#d8dee9", "#6699cc"),
        _t(
            "gruvbox-light",
            "#79740e",
            "#b57614",
            "#9d0006",
            "#fbf1c7",
            "#3c3836",
            "#076678",
        ),
        _t(
            "tokyo-night-day",
            "#587539",
            "#8f5e15",
            "#f52a65",
            "#e1e2e7",
            "#3760bf",
            "#2e7de9",
        ),
        _t("solarized-light", "#859900", "#b58900", "#dc322f", "#fdf6e3", "#586e75", "#268bd2"),
        _t("rose-pine-dawn", "#286983", "#ea9d34", "#b4637a", "#faf4ed", "#575279", "#907aa9"),
        _t("github-light", "#1a7f37", "#9a6700", "#cf222e", "#ffffff", "#1f2328", "#0969da"),
        _t("one-light", "#50a14f", "#c18401", "#e45649", "#fafafa", "#383a42", "#4078f2"),
        _t("everforest-light", "#8da101", "#dfa000", "#f85552", "#fdf6e3", "#5c6a72", "#3a94c5"),
        _t("ayu-light", "#86b300", "#f2ae49", "#f07171", "#fcfcfc", "#5c6166", "#399ee6"),
        _t("kanagawa-lotus", "#6f894e", "#cc6d00", "#c84053", "#f2ecbc", "#545464", "#4d699b"),
        _t("dayfox", "#396847", "#ac5402", "#a5222f", "#f6f2ee", "#3d2b5a", "#2848a9"),
        _t("modus-operandi", "#006800", "#6f5500", "#a60000", "#ffffff", "#000000", "#0031a9"),
        _t("papercolor-light", "#008700", "#d75f00", "#af0000", "#eeeeee", "#444444", "#0087af"),
        _t("light-owl", "#08916a", "#daaa01", "#de3d3b", "#fbfbfb", "#403f53", "#288ed7"),
        _t("alabaster", "#448c27", "#cb9000", "#aa3731", "#f7f7f7", "#000000", "#325cc0"),
        _t(
            "vaporwave",
            "#00f0c0",
            "#ff77e9",
            "#ff2e88",
            "#1a0b2e",
            "#f2e6ff",
            "#b967ff",
        ),
        _t(
            "infrared", "#4d0000", "#c22800", "#ffd000", "#050000", "#ffb4a2", "#ff4800"
        ),
        _t(
            "deep-sea", "#0a3d62", "#12cbc4", "#a5f3ff", "#04141f", "#b8e0e6", "#12cbc4"
        ),
        _t("magma", "#2c115f", "#b73779", "#fcfdbf", "#0b0417", "#f5e3ff", "#fe9f6d"),
        _t("phosphor-amber", "#3d1f00", "#b36b00", "#ffcc33", "#0a0600", "#ffb000", "#ff9500"),
        _t(
            "sakura",
            "#7a2848",
            "#f7a8c4",
            "#fff0f5",
            "#1a1014",
            "#f7d9e3",
            "#e191b3",
        ),
        _t("toxic", "#1f4d00", "#7fff00", "#e6ff33", "#050800", "#ccff66", "#aaff00"),
        _t("copper", "#3d1f0f", "#b87333", "#ffd699", "#0a0603", "#e8c9a3", "#cd7f32"),
        _t("polar", "#3fa9dc", "#8ee8d4", "#eafcff", "#061826", "#eafcff", "#9fe8ff"),
        _t("bubblegum", "#7bf0ff", "#c07bff", "#ff5ec4", "#150a1f", "#ffe3fb", "#ff9de2"),
        _t("hot-pink", "#6b0f47", "#ff1493", "#ffb3dd", "#14060f", "#ffd9ee", "#ff69b4"),
        _t("ruby", "#5c0714", "#9b111e", "#ff2b4d", "#0d0206", "#ffd3da", "#e0115f"),
        _t("emerald", "#05532a", "#0f9b5a", "#3ff08d", "#02120a", "#cdf5e0", "#2ee6a0"),
        _t("sapphire", "#071a4a", "#0f52ba", "#4d9bff", "#030818", "#d0e0ff", "#2f7fe0"),
        _t("amethyst", "#2a0b47", "#7b2fbe", "#c77dff", "#100320", "#ecd9ff", "#9d4edd"),
        _t("citrine", "#4a2c04", "#c68a12", "#ffd447", "#140c02", "#fff0cc", "#e8a317"),
        _t("tangerine", "#4a1c02", "#e2560d", "#ff9f45", "#150701", "#ffe2cc", "#ff6b1a"),
        _t("indigo", "#232258", "#554fc4", "#bcb6ec", "#080a16", "#d8ddff", "#6b7bff"),
        # 2026-11-07: eight more, each kept only if it looks like no theme above beside it, with
        # true black on too (cut: crimson ~ ruby, azure ~ ice, cobalt ~ sapphire, gold ~ citrine,
        # orchid ~ magenta, teal ~ deep-sea).
        _t("lemon", "#6b6300", "#fff01a", "#fff894", "#0e0e04", "#eeeddd", "#fff34d"),
        _t("peach", "#884307", "#f8b981", "#fcdfc5", "#0e0904", "#eee5dd", "#f9bb86"),
        _t("coral", "#7b1303", "#fb6851", "#fdcbc3", "#0e0504", "#eedfdd", "#fc9383"),
        _t("magenta", "#610059", "#ff00ea", "#ff7af4", "#0e040d", "#eedded", "#ff33ee"),
        _t("lavender", "#471d76", "#bf9de7", "#dfcef3", "#09040e", "#e5e0eb", "#bd99e6"),
        _t("olive", "#373b0f", "#919b27", "#cfd864", "#0d0e04", "#eaebe0", "#b8c431"),
        _t("mocha", "#37251a", "#916146", "#c7a08a", "#0c0806", "#e9e5e2", "#af795a"),
        _t("pearl", "#3d4452", "#b3b9c7", "#dcdfe5", "#08080a", "#e4e5e7", "#b6bcc9"),
        # 2026-11-09: five more one-colour themes, the only ones of some 500 tried (every hue in
        # steps of 4, six shades each) that look like no theme above, nor each other, with true
        # black on or off (the theme editor's look-alike test). The rest of the wheel is taken.
        _t("forest", "#113617", "#2b6a33", "#86c97a", "#030a04", "#d7ecd2", "#3f8f47"),
        _t("ultramarine", "#07073c", "#0c0c97", "#3e3eea", "#04040e", "#dedef7", "#0f0fbd"),
        _t("ultraviolet", "#250038", "#b31aff", "#eeccff", "#0b040e", "#efdef7", "#c042ff"),
        _t("fuchsia", "#37062a", "#970c72", "#ea3ebc", "#0e040b", "#f7def0", "#bd0f8e"),
        _t("cerulean", "#062d37", "#0c7b97", "#3ec7ea", "#040c0e", "#def2f7", "#0f9abd"),
        _t(
            "rainbow",
            "#ff0033",
            "#22e022",
            "#7a3aff",
            "#0d0d1a",
            "#ffffff",
            "#ff9500",
            animated=True,
            ramp=("#ff0033", "#ffd400", "#22e022", "#0088ff", "#7a3aff", "#ff2bc8"),
        ),
    ]
)

AUTO = "auto"


def config_dir() -> Path:
    """The platform's config folder, re-exported so callers and tests keep one name."""
    return _config.config_dir()


def _root(config_dir: Path | None = None) -> Path:
    """An injected config root, or the platform default via :func:`config_dir`."""
    return config_dir if config_dir is not None else palette.config_dir()


def load_user_themes(config_dir: Path | None = None) -> dict[str, Theme]:
    """Read ``<config>/themes/*.toml``."""
    try:
        import tomllib
    except ModuleNotFoundError:
        try:
            import tomli as tomllib  # type: ignore
        except ModuleNotFoundError:
            return {}

    try:
        folder = _root(config_dir) / "themes"
        if not folder.is_dir():
            return {}
        candidates = sorted(folder.glob("*.toml"))
    except OSError:
        return {}

    found: dict[str, Theme] = {}
    for path in candidates:
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        low = data.get("low") or data.get("green")
        mid = data.get("mid") or data.get("yellow")
        high = data.get("high") or data.get("red")
        if not (low and mid and high):
            continue
        found[path.stem] = Theme(
            name=path.stem,
            low=low,
            mid=mid,
            high=high,
            bg=data.get("bg") or data.get("background") or "#000000",
            fg=data.get("fg") or data.get("bright_fg") or "#ffffff",
            accent=data.get("accent") or "",
        )
    return found


def all_themes(config_dir: Path | None = None) -> dict[str, Theme]:
    """Built-ins, with user themes of the same name taking priority."""
    merged = dict(BUILTIN)
    merged.update(load_user_themes(config_dir))
    return dict(sorted(merged.items()))


# ── The rainbow's paint table ────────────────────────────────────────────────
#
# A mode says how bright a cell is with its ramp index: 0 dim, 63 the brightest. The rainbow
# through 0.7.0 looped through hues on that index and threw the brightness away: a star shone as
# bright as the moon, a fading trail changed colour instead of going dark. So it paints through a
# table instead: RAINBOW_HUES hues, each in RAINBOW_LEVELS steps run the way every theme's ramp runs
# (dark low, the full colour in the middle, pale at the top). A cell's level is its own index, its
# hue its column's, the loop sliding sideways with time. 240 colours and the background: inside the
# 256 sixel registers. The fields and the wild rides keep the old loop on the index (the widget's
# ``_rainbow_style``): there the hues flowing through the picture are the look, and brightness says
# little.

RAINBOW_HUES = 16
RAINBOW_SECONDS_PER_CYCLE = 10.7   # one turn of the hues
RAINBOW_LEVELS = 15
RAINBOW_SIZE = RAINBOW_HUES * RAINBOW_LEVELS
_RAINBOW_MID = 0.45          # where on the levels the full colour is reached


def _rainbow_table(lin: np.ndarray, bg: str | None) -> np.ndarray:
    """``RAINBOW_SIZE`` linear colours, hue-major: entry ``hue * RAINBOW_LEVELS + level``."""
    n = len(lin)
    pos = np.arange(RAINBOW_HUES, dtype=np.float64) / RAINBOW_HUES * n
    i = np.floor(pos).astype(np.int64) % n
    seg = pos - np.floor(pos)
    seg = seg * seg * (3.0 - 2.0 * seg)
    hues = lin[i] + (lin[(i + 1) % n] - lin[i]) * seg[:, None]
    base = _to_linear(np.array([hex_to_rgb(bg or "#000000")], dtype=np.float64))[0]
    t = np.linspace(0.0, 1.0, RAINBOW_LEVELS)
    light = (0.10 + 0.90 * np.minimum(1.0, t / _RAINBOW_MID) ** 1.3)[None, :, None]
    white = (0.45 * np.clip((t - _RAINBOW_MID) / (1.0 - _RAINBOW_MID), 0.0, 1.0))[None, :, None]
    out = base + (hues[:, None, :] - base) * light
    out = out + (1.0 - out) * white
    return out.reshape(RAINBOW_SIZE, 3)


def rainbow_hues(w: int, phase: float) -> np.ndarray:
    """Each of ``w`` columns' place on the hue loop (0..1, float): the loop once across the width,
    moved ``phase`` loops along."""
    return (np.arange(w, dtype=np.float64) / max(w, 1) - phase) % 1.0


def rainbow_index(cidx: np.ndarray, hue: np.ndarray) -> np.ndarray:
    """Brightness indices (0..63, as every mode draws) to paint-table indices, at ``hue`` (0..1,
    one per column, or anything that broadcasts)."""
    c = np.clip(np.asarray(cidx, dtype=np.int32), 0, RAMP_STEPS - 1)
    level = c * RAINBOW_LEVELS // RAMP_STEPS
    h = np.floor(np.asarray(hue, dtype=np.float64) * RAINBOW_HUES).astype(np.int32) % RAINBOW_HUES
    return (h * RAINBOW_LEVELS + level).astype(np.int32)


class Palette:
    """The active theme, plus everything derived from it, prebuilt."""

    __slots__ = (
        "_phase",
        "bg_styles",
        "colors",
        "hexes",
        "name",
        "note",
        "pair_styles",
        "rgb",
        "rle_budget",
        "rle_budget_clear",
        "rle_tol",
        "styles",
        "table",
        "theme",
        "transparent",
    )

    def __init__(self, theme: Theme | None = None, transparent: bool = False, table: bool = False):
        self.transparent = bool(transparent)
        #: For an animated theme: the ramp is the paint table (``rainbow_index``), RAINBOW_HUES hues
        #: of RAINBOW_LEVELS brightness steps each, not one loop of hues.
        self.table = bool(table)
        self.set(theme or BUILTIN["classic"])

    def set_transparent(self, on: bool) -> bool:
        """Switch the background between the theme's colour and the terminal's."""
        on = bool(on)
        if on != self.transparent:
            self.transparent = on
            self._build(self._phase)
        return self.transparent

    def set(self, theme: Theme) -> None:
        self.theme = theme
        self.name = theme.name
        self.note = f"{theme.name} — {theme.low} → {theme.high}"
        self._phase = 0.0
        self._build(0.0)

    def set_phase(self, phase: float) -> None:
        """Rotate an animated theme's colour loop to ``phase`` (in cycles)."""
        if not self.theme.animated:
            return
        self._phase = phase % 1.0
        self._build(self._phase)

    def _build(self, phase: float = 0.0) -> None:
        th = self.theme
        anchors = th.ramp or (th.low, th.mid, th.high)
        n = len(anchors)
        lin = _to_linear(np.array([hex_to_rgb(c) for c in anchors], dtype=np.float64))

        if th.animated and self.table:
            out = _rainbow_table(lin, None if self.transparent else th.bg)
        elif th.animated:
            t = (np.arange(RAMP_STEPS, dtype=np.float64) / RAMP_STEPS + phase) % 1.0
            pos = t * n
            i = np.floor(pos).astype(np.int64)
            seg = pos - i
            seg = seg * seg * (3.0 - 2.0 * seg)
            j = (i + 1) % n
            out = lin[i] + (lin[j] - lin[i]) * seg[:, None]
        else:
            t = np.linspace(0.0, 1.0, RAMP_STEPS)
            pos = t * (n - 1)
            i = np.clip(np.floor(pos).astype(np.int64), 0, n - 2)
            seg = pos - i
            seg = seg * seg * (3.0 - 2.0 * seg)
            out = lin[i] + (lin[i + 1] - lin[i]) * seg[:, None]

        self._finish(out)

    @classmethod
    def from_hexes(cls, theme: Theme, hexes: list[str], transparent: bool = False) -> "Palette":
        """A palette painting with ``hexes`` as they are, not a ramp made from ``theme`` (which
        still gives the background): a mode's own paint table (Christmas Tree's colours)."""
        p = cls(theme, transparent)
        p._finish(_to_linear(np.array([hex_to_rgb(h) for h in hexes], dtype=np.float64)))
        return p

    def _finish(self, out: np.ndarray) -> None:
        """Everything the palette keeps, from its colours ``out`` (linear RGB, one a row)."""
        th = self.theme
        self.rgb = _to_srgb(out)
        rgb_int = np.clip(np.rint(self.rgb), 0, 255).astype(np.int64)
        self.hexes = [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in rgb_int]
        self.colors = [Color.from_rgb(int(r), int(g), int(b)) for r, g, b in rgb_int]
        bg = None if self.transparent else Color.parse(th.bg or "#000000")
        self.styles = [Style.from_color(color=c, bgcolor=bg) for c in self.colors]
        self.bg_styles = [Style.from_color(bgcolor=c) for c in self.colors]
        self.pair_styles = {}

        self.rle_tol = 0
        for t in range(1, _RLE_MAX_TOL + 1):
            if len(rgb_int) <= t:
                break
            if int(np.abs(rgb_int[t:] - rgb_int[:-t]).max()) > _RLE_MAX_RGB:
                break
            self.rle_tol = t

        n = len(rgb_int)
        budget = np.zeros(n, dtype=np.int32)
        for i in range(n):
            t = 0
            while t < _RLE_MAX_TOL:
                nxt = t + 1
                lo, hi = i - nxt, i + nxt
                ok = True
                if lo >= 0:
                    ok = int(np.abs(rgb_int[lo] - rgb_int[i]).max()) <= _RLE_MAX_RGB
                if ok and hi < n:
                    ok = int(np.abs(rgb_int[hi] - rgb_int[i]).max()) <= _RLE_MAX_RGB
                if not ok:
                    break
                t = nxt
            budget[i] = t
        self.rle_budget = budget
        self.rle_budget_clear = np.append(
            np.minimum(budget, (n - 1) - np.arange(n, dtype=np.int32)), np.int32(0)
        ).astype(np.int32)

    def pair_style(self, key: int) -> Style:
        """Style for a packed ``fg * n + bg`` index (``n`` the ramp's length: RAMP_STEPS, or the
        paint table's)."""
        st = self.pair_styles.get(key)
        if st is None:
            n = len(self.colors)
            st = Style.from_color(
                color=self.colors[key // n],
                bgcolor=self.colors[key % n],
            )
            self.pair_styles[key] = st
        return st

    def index(self, norm: float) -> int:
        i = int(norm * (RAMP_STEPS - 1))
        return 0 if i < 0 else (RAMP_STEPS - 1 if i >= RAMP_STEPS else i)

    def indices(self, norm: np.ndarray) -> np.ndarray:
        """Vectorised float field -> ramp index array (int32)."""
        return np.clip((norm * (RAMP_STEPS - 1)).astype(np.int32), 0, RAMP_STEPS - 1)

    def style(self, norm: float) -> Style:
        return self.styles[self.index(norm)]

    def lit(self, idx, hue=0.0):
        """Ramp indices (0..63) as indices into ``hexes``, turned to ``hue`` (0..1, broadcast) for
        an animated theme: in the rainbow's paint table, that brightness at that hue; on the
        theme's own colour loop, moved that far round it. Anything drawn outside the picture (the
        name card, the splash) goes through here: the palette is no longer rebuilt every frame,
        so without it they stood still in a few fixed colours."""
        if not self.theme.animated:
            return idx
        if self.table:
            return rainbow_index(idx, hue)
        shift = np.floor(np.asarray(hue, dtype=np.float64) * RAMP_STEPS).astype(np.int64)
        return ((np.asarray(idx, dtype=np.int64) + shift) % RAMP_STEPS).astype(np.int32)

    def hue_now(self, w: int):
        """``w`` columns' hues now, turning as the picture's do (zeros for a still theme)."""
        if not self.theme.animated:
            return np.zeros(w)
        import time
        return rainbow_hues(w, time.monotonic() / RAINBOW_SECONDS_PER_CYCLE)


def _C(hex_value: str):
    from rich.color import Color

    return Color.parse(hex_value)


def theme_from_textual(app) -> Theme | None:
    """Build a spektr theme out of whatever Textual theme the app is wearing."""
    t = getattr(app, "current_theme", None)
    if t is None:
        try:
            t = app.get_theme(app.theme)
        except Exception:
            return None
    if t is None:
        return None

    primary = getattr(t, "primary", None) or "#ffb000"
    bg = getattr(t, "background", None) or "#000000"
    fg = getattr(t, "foreground", None) or "#ffffff"
    accent = getattr(t, "accent", None) or getattr(t, "secondary", None) or primary
    return Theme(
        name=f"auto:{getattr(t, 'name', 'theme')}",
        low=mix(primary, bg, 0.55),
        mid=primary,
        high=mix(accent, fg, 0.35),
        bg=bg,
        fg=fg,
        accent=accent,
    )


BASIC_SLOTS = ("low", "mid", "high", "accent")
ADVANCED_SLOTS = ("bg", "fg")


class ThemeDraft:
    """A theme being edited, in HSL, with bg/fg derived until they are not."""

    def __init__(self, base: "Theme | None" = None, name: str = "custom"):
        src = base or BUILTIN["classic"]
        self.name = name
        self.advanced = False
        self._hsl = {
            "low": hex_to_hsl(src.low),
            "mid": hex_to_hsl(src.mid),
            "high": hex_to_hsl(src.high),
            "accent": hex_to_hsl(src.accent or src.mid),
            "bg": hex_to_hsl(src.bg),
            "fg": hex_to_hsl(src.fg),
        }

    @property
    def slots(self) -> tuple[str, ...]:
        return BASIC_SLOTS + ADVANCED_SLOTS if self.advanced else BASIC_SLOTS

    def hex_of(self, slot: str) -> str:
        if slot in ADVANCED_SLOTS and not self.advanced:
            low, mid, high = (self.hex_of(s) for s in ("low", "mid", "high"))
            bg = derive_bg(low, mid, high)
            return bg if slot == "bg" else derive_fg(high, bg)
        return hsl_to_hex(*self._hsl[slot])

    def component(self, slot: str, which: str) -> float:
        return self._hsl[slot]["hsl".index(which)]

    def set_advanced(self, on: bool) -> None:
        """Unlock bg and fg for editing, or hand them back to the derivation."""
        on = bool(on)
        if on and not self.advanced:
            derived = {slot: self.hex_of(slot) for slot in ADVANCED_SLOTS}
            for slot, colour in derived.items():
                self._hsl[slot] = hex_to_hsl(colour)
        self.advanced = on

    def nudge(self, slot: str, which: str, delta: float) -> None:
        """Move one HSL component of one slot."""
        h, s, lum = self._hsl[slot]
        i = "hsl".index(which)
        values = [h, s, lum]
        values[i] = (values[i] + delta) % 1.0 if i == 0 else min(1.0, max(0.0, values[i] + delta))
        self._hsl[slot] = (values[0], values[1], values[2])

    def set_slot(self, slot: str, colour: str) -> None:
        """Replace one slot outright from a hex value — the picker's path."""
        self._hsl[slot] = hex_to_hsl(colour)

    def to_theme(self, name: str | None = None) -> "Theme":
        return Theme(
            name=name or self.name,
            low=self.hex_of("low"),
            mid=self.hex_of("mid"),
            high=self.hex_of("high"),
            bg=self.hex_of("bg"),
            fg=self.hex_of("fg"),
            accent=self.hex_of("accent"),
        )

    def problems(self) -> list[str]:
        return theme_visibility_problems(self.to_theme())


def sanitise_theme_name(name: str) -> str:
    """A filename-safe, lowercase theme name."""
    kept = [c if (c.isalnum() or c in "-_") else "-" for c in str(name).strip().lower()]
    cleaned = "".join(kept).strip("-")
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned[:32] or "custom"


def available_theme_name(name: str, config_dir: Path | None = None) -> str:
    """``name``, suffixed until it collides with nothing that already exists."""
    base = sanitise_theme_name(name)
    taken = set(all_themes(config_dir))
    if base not in taken:
        return base
    for n in range(2, 100):
        candidate = f"{base}-{n}"
        if candidate not in taken:
            return candidate
    return f"{base}-{os.getpid()}"


def save_user_theme(theme: "Theme", config_dir: Path | None = None) -> Path:
    """Write a theme to ``<config>/themes/<name>.toml``, and return the path."""
    folder = _root(config_dir) / "themes"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{theme.name}.toml"
    body = "\n".join(
        [
            f"# {theme.name} — written by spektr's theme editor",
            f'low    = "{theme.low}"',
            f'mid    = "{theme.mid}"',
            f'high   = "{theme.high}"',
            f'bg     = "{theme.bg}"',
            f'fg     = "{theme.fg}"',
            f'accent = "{theme.accent}"',
            "",
        ]
    )
    path.write_text(body, encoding="utf-8")
    return path
