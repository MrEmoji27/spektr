# `spektr_audio/audio/rates.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

One place that knows how fast the analyser runs.

The onset detector's constants — how long its history is, how far apart two
hops are, how fast its peak memory decays — were all tuned at 48 kHz, where
one 256-frame hop arrives every 5.33 ms and the analyser runs at 187.5 hops a
second. Those numbers were written into the code as the literal ``187.5``,
which is only true at 48 kHz. A 96 kHz device delivers twice as many hops a
second, so every one of those constants meant half as much time as intended:
the detector's memory, its peak decay and its peak-picking window all shrank,
and detection accuracy dropped with them (F 0.948 at 48 kHz against 0.888 at
96 kHz, with breakbeat recall falling from 0.79 to 0.48).

Deriving the rate from the device instead keeps every constant meaning the
same number of seconds whatever the hardware runs at.

*Line 18, above `HOP = 256`:*

Frames per analysis hop. The analyser always consumes the ring in these,
no matter how the capture backend pushes.

*Line 22, above `DESIGN_RATE = 48000`:*

The sample rate the detector's constants were tuned at. Everything derived
below equals its historical value at this rate.

*Line 26, above `DEFAULT_RATE = DESIGN_RATE`:*

Fallback when a device does not report a usable rate.

*Android (2026-11-05):* the bridge sets `HOP` to 512 on `rates` and on `analysis` (which binds it
at import), and `ANALYSES_PER_SEC` to match, when it builds an `Engine`. Beat F on ten tapped RWC
songs: 0.734 at 256, 0.732 at 512, 0.752 at 768 (but 768 moved onset and accent counts by up to
60% on some songs, so 512). `tests/conftest.py` puts the desktop values back after every test.
