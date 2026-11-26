"""The families of modes and the sub-families in them: what a mode is, for people.

Nine families, each a kind of picture, each split into sub-families of modes that are close
kin. This is how the picker sorts and labels the modes, how the Android app sections them, and
the unit we tune by: a family should feel like itself.

It does not (yet) decide how a mode reacts. That is still a mode's ``group`` (its transition, the
mix its hits are laid over it with, its namecard), left as it was so regrouping changed no
picture. Tuning a family moves those over to the family, one family at a time.

A ``(o)`` or ``(q)`` variant is in its base mode's place. A mode not in the table (a plugin, or a
new mode nobody has placed yet) falls back by its group (``BY_GROUP``)."""
from __future__ import annotations

#: family -> sub-family -> modes, in the order the picker shows them.
FAMILIES: dict[str, dict[str, tuple[str, ...]]] = {
    "meters": {
        "bars": ("Bars", "Bricks", "Columns", "Ladder", "Mirror"),
        "readouts": ("Readout", "Spectro", "VFD"),
        "needles": ("Stereo", "Needle", "VU"),
    },
    "traces": {
        "waves": ("Wave", "Scope", "ECG", "Strings"),
        "phase": ("Gonio", "Gonio Beat", "Helix"),
    },
    "particles": {
        "sparks": ("Scatter", "Flame", "Pulse", "Fireworks", "Bubbles"),
        "orbits": ("Arcs", "Radial", "Sonar", "Orbit"),
        "flocks": ("Dune", "Murmuration"),
    },
    "fields": {
        "plasma": ("Plasma", "Kaleidoscope", "Kaleidoscope Ultra", "Maelstrom"),
        "plates": ("Chladni", "Chladni Flow", "Chladni Extreme"),
        "dither": ("Dither", "Dither Storm", "Dither Storm Extreme"),
        "hearts": ("Valentine", "Locket", "Locket Beat"),
    },
    "wild": {
        "storms": ("Riptide", "Twin Storms", "Arc Storm", "Shatter"),
        "rides": ("Tunnel", "Tunnel In", "Crosscurrent", "Warp", "Retro"),
        "games": ("Tetris", "Tetris Wide"),
    },
    "night": {
        "scenes": ("Lanterns", "Skyline", "Lighthouse", "Breakers", "Static Shooting Star",
                   "Accelerando", "Night Train"),
        "blooms": ("Spider Lily", "Higanbana"),
        "cozy": ("Vinyl", "Rain", "Snow", "Ember"),
        "sky": ("Shooting Star", "Constellations", "Star Trails", "Supernova", "Auroras"),
    },
    "lyric": {
        "lines": ("Lyrics", "Lyric Line", "Bootleg", "TTY"),
        "figures": ("Lyric Gonio", "Lyric Gonio Hollow", "Lyric Rain"),
    },
    "jp": {
        "meters": ("JP Bars", "JP Drift", "JP Stack", "JP Pulse", "JP LED Wall"),
        "machines": ("JP Sequencer", "JP Chords", "JP Panel", "JP Tracker"),
    },
    "toys": {
        "players": ("Keys", "Band", "Boombox"),
        "ascii": ("ASCII Orb", "Matrix", "Boot"),
    },
}

#: A mode not in FAMILIES (a plugin, an unplaced mode) by its group: (family, sub-family).
BY_GROUP: dict[str, tuple[str, str]] = {
    "spectrum": ("meters", "bars"), "stereo": ("meters", "needles"), "scope": ("traces", "waves"),
    "particles": ("particles", "sparks"), "fields": ("fields", "plasma"), "wild": ("wild", "storms"),
    "scenes": ("toys", "players"), "lofi": ("night", "scenes"), "cosmos": ("night", "sky"),
    "lyric": ("lyric", "lines"), "jp": ("jp", "meters"), "off": ("off", "off"),
}

_PLACE: dict[str, tuple[str, str, int]] = {}
_order = 0
for _family, _subs in FAMILIES.items():
    for _sub, _names in _subs.items():
        for _name in _names:
            _PLACE[_name] = (_family, _sub, _order)
            _order += 1


def _base(name: str) -> str:
    """A subcell variant's base mode: "Scope (o)" -> "Scope"."""
    for tail in (" (o)", " (q)"):
        if name.endswith(tail):
            return name[: -len(tail)]
    return name


def place(name: str, group: str = "") -> tuple[str, str]:
    """(family, sub-family) of a mode, by name; by its group when the table does not have it."""
    got = _PLACE.get(_base(name))
    if got is not None:
        return got[0], got[1]
    return BY_GROUP.get(group, ("other", group or "other"))


def family(name: str, group: str = "") -> str:
    return place(name, group)[0]


def label(name: str, group: str = "") -> str:
    """How the picker labels a mode: "night · scenes"."""
    fam, sub = place(name, group)
    return fam if fam == sub else f"{fam} · {sub}"


def order(name: str) -> tuple[int, int]:
    """A sort key that keeps families and sub-families together, in the table's order; a mode
    the table does not have goes after them all, keeping its own order."""
    got = _PLACE.get(_base(name))
    return (0, got[2]) if got is not None else (1, 0)
