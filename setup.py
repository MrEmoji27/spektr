"""Build spektr's optional C extensions; everything else is in pyproject.toml."""
import os

from setuptools import Extension, setup

ext = [] if os.environ.get("SPEKTR_PURE") else [
    Extension("spektr_audio.render._runs", ["spektr_audio/render/_runs.c"], optional=True),
    Extension("spektr_audio.render._sixel", ["spektr_audio/render/_sixel.c"], optional=True),
    Extension("spektr_audio.render._dots", ["spektr_audio/render/_dots.c"], optional=True),
]

setup(ext_modules=ext)
