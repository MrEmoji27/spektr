"""Compatibility alias for :mod:`spektr_audio.platform.display`."""

import sys

from .platform import display as _display

sys.modules[__name__] = _display
