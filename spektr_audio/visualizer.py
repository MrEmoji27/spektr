"""Backwards-compatible shim."""

from __future__ import annotations

from .analysis import N_BANDS
from .modes import names as _mode_names
from .widget import AudioVisualizer

VIS_MODES = _mode_names()

__all__ = ["N_BANDS", "VIS_MODES", "AudioVisualizer"]
