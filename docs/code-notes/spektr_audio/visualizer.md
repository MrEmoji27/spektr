# `spektr_audio/visualizer.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Backwards-compatible shim.

The visualiser used to be one 900-line module. It is now split across
``capture`` (device probing and the ring buffer), ``analysis`` (the overlapped
FFT), ``motion`` (easing), ``palette`` (themes), ``render`` (grid primitives and
Strips), ``modes/`` (the render modes) and ``widget`` (the Textual widget).

Anything importing ``spektr_audio.visualizer.AudioVisualizer`` still works.

*Line 17, above `VIS_MODES = _mode_names()`:*

kept so old code doing ``from spektr_audio.visualizer import VIS_MODES`` still runs
