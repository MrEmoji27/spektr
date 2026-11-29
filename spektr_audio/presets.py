"""The maker's setup: the settings spektr's author runs every day, offered once to a new user.

The welcome panel (ui/welcome.py) asks the first time spektr starts, when there is no settings
file yet. Yes applies these; no keeps spektr's defaults. Either way the theme is the random dark
one ``config.first_theme`` already picked: these are settings, not a look. Asked once: the answer
saves the settings file, and a file that exists means it is not a first start any more.

Taken from the author's settings panel, 2026-11-07. Every row, not only the ones that differ from
the defaults today, so the preset stays the same when a default moves. Motion and react moved to
snappy and hits on 2026-11-29: glide with beat caught about half the beats, late.
"""
from __future__ import annotations

NAME = "the maker's setup"

SETTINGS: dict = {
    "fps": 0,                       # unlimited: follows the display
    "bands": 16,
    "motion": "snappy",
    "react": "hits",
    "pixels": "text",
    "morph": "clean",
    "sensitivity": 1.0,
    "gate": 8e-05,
    "shuffle": False,
    "shuffle_scope": "both",
    "shuffle_timing": "timer",
    "transparent_background": False,
    "chrome_mode": "auto",
    "splash": True,
    "startup_check": True,
    "tips": True,
    "glow": False,
    "lyrics_lookup": True,
    "lyrics_script": "original",
    "lyrics_align": "left",
    "lyric_line_backdrop": "black",
    "lyric_line_font": "pixel",
    "fine_modes": False,
    "eco": "off",
    "barebones": False,
    "banner_style": "name",
    "cells": "octant",
}

#: What the panel lists: the rows where the preset differs from spektr's own defaults, in words.
SAYS = (
    ("frame rate", "unlimited"),
    ("header + footer", "auto"),
    ("eco mode", "off"),
    ("banner style", "name"),
    ("lyrics lookup", "on"),
)


def differs(settings) -> dict:
    """The preset's values that ``settings`` does not have yet."""
    return {k: v for k, v in SETTINGS.items() if getattr(settings, k, None) != v}
