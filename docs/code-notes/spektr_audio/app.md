# `spektr_audio/app.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Compatibility surface for the UI shell and command-line entry point.

Installed launchers still resolve ``spektr_audio.app:main``. Attribute access is
forwarded rather than copied so monkeypatching and embedders observe the live
implementation after the package split.

Names the command line defines are answered from it without importing the UI
shell: the launcher resolving ``main`` used to import the whole UI toolkit
before ``spektr --version`` could print a line. The two modules share no name
of their own, so looking in the command line first changes no answer.
