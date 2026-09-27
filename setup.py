"""Build spektr's one optional C extension; everything else is in pyproject.toml."""
import os

from setuptools import Extension, setup

ext = [] if os.environ.get("SPEKTR_PURE") else [
    Extension("spektr_audio.render._runs", ["spektr_audio/render/_runs.c"], optional=True),
]

setup(ext_modules=ext)
