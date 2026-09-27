"""Compatibility alias for :mod:`spektr_audio.audio.capture`."""

import sys

from .audio import capture as _capture

sys.modules[__name__] = _capture
