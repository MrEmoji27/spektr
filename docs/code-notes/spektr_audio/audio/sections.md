# `spektr_audio/audio/sections.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Is the track building, dropping, breaking down, or just running?

Everything else in :mod:`spektr_audio.audio` answers a question about a moment: what
note is sounding, what drum hit, which beat of the bar. This answers one about
a *stretch* — the shape a track makes over eight or sixteen bars — because
that is the scale at which a visualiser's big gestures want to land. A mode
that blooms on the drop and holds back through the build is following the
music; the same mode firing on a loud beat is only following the level.

Three things give the shape away, and all three come free from the bands the
analyser already computes:

* **level** — how loud, taken from the frame's ``rms`` rather than from the
  bands. The bands have been through the analyser's auto-sensitivity, which
  exists to keep a quiet source visible and therefore removes most of the
  level dynamics a section change is made of. Measured on a synthetic build
  and drop, the bass came back at barely 1.0x its own average through the
  bands and 3x through the rms.
* **low** — the *share* of the energy sitting under
  :data:`spektr_audio.audio.analysis.BASS_CUT_HZ`, not how much of it there is.
  A share survives the auto-sensitivity, which scales every band together.
  Filtering the bass out is how nearly every build is made, and putting it
  back is the drop.
* **brightness** — where the energy sits, as a share of the way up the band
  range. A build sweeps upward; a breakdown does not.

Each is compared against its own slower average, so what is reported is
*change* rather than level, and a quiet track and a loud one look the same.

Honest about what it is
-----------------------
This is a heuristic over three numbers, not a structural analysis. It will
call a sudden loud chorus a drop, because from the spectrum that is what a
drop is. :attr:`confidence` says how strongly the evidence points, and
``"steady"`` is the answer most of the time, which is correct: most of a
track is not a transition.

**The thresholds below are provisional.** They were set against one
synthetic build-and-drop, and a synthetic track cannot settle a perceptual
question: whether a passage "is a build" is a judgement about music, and the
only way to tune these is against real tracks with someone listening. The
build and the drop are read reliably on the synthetic material and the
breakdown boundary is the least trustworthy of the three. Nothing in the app
reads this yet; it is wired into no ``Ctx`` field on purpose, so that
tightening these numbers later cannot change anything already on screen.

*Line 51, above `STATES = ("steady", "build", "drop", "breakdown")`:*

The states reported. ``steady`` is not a failure to decide — it is the
answer for most of most tracks.

*Line 55, above `FAST_S = 1.2`:*

How far back the fast and slow averages lean, in seconds. The fast one is
about a bar at an ordinary tempo; the slow one is the phrase it sits in, so
the difference between them is what "changing" means here.

*Line 61, above `BUILD_BRIGHT = 0.035`:*

A build sweeps upward. This is how much brighter than its own slow average
the sound has to be, in units of the band range, before that counts.

*Line 65, above `BUILD_LOW = 0.80`:*

...and how far the bass has to have thinned against its own average. Nearly
every build is made by filtering the low end out; this is what separates a
build from the track simply getting louder.

*Line 70, above `DROP_LOW = 1.45`:*

A drop is the low end coming back, hard. The ratio the bass has to jump by
against its slow average.

*Line 74, above `DROP_AFTER_BUILD_S = 2.0`:*

...and how much of the recent past must have been a build for a jump to be
read as a drop rather than as an ordinary loud bar. In seconds.

*Line 78, above `BREAKDOWN_LEVEL = 0.55`:*

A breakdown is the floor falling out: this much of the slow level, or less.

*Line 81, above `HOLD_S = 1.6`:*

How long a state must hold before it is reported, in seconds.

A bar with a snare in it is brighter and thinner in the bass than the bar
before it, which is the same shape a build has — over one bar, a backbeat
*is* a tiny build. At 0.35 s that flickered three times inside a steady
section. A real build lasts bars, so requiring the condition to persist
costs nothing and removes the whole class of false positive.

*Line 90, above `DROP_S = 1.5`:*

How long a drop stays "the drop" once called. It is a moment, not a
stretch, and a mode reacting to it wants an edge rather than a plateau.

## `_envelope`

Rises instantly, falls slowly — a loudness meter, not an average.

Level has to be read this way and the shares do not. Between two drum hits
the signal really is near silence, so a mean of the rms over a second
tracks how *sparse* the bar is rather than how loud it is, and on a plain
kick-and-snare pattern that dipped far enough to report a breakdown twice
a bar. Holding the peak and letting it fall measures the loudness a
listener hears instead.

## `features`

``(level, low_share, brightness)`` for one frame.

``low_share`` and ``brightness`` are both shares of the frame's own
energy, so the analyser's auto-sensitivity cannot move them: it multiplies
every band by the same number. ``level`` is the one quantity that has to
come from outside the bands for the same reason, and ``rms`` is what the
caller should pass.

## `SectionTracker.reset`

*Line 155, above `self._build_for = 0.0`:*

Seconds the build condition has held, which is what makes a later
jump in the bass a drop rather than a loud bar.

*Line 158, above `self._drop_for = 0.0`:*

Seconds since a drop was called, while it is still the drop.

*Line 162, above `self.state = "steady"`:*

One of :data:`STATES`.

*Line 164, above `self.confidence = 0.0`:*

0..1 in how strongly the evidence points at the current state.
Always 0.0 while ``steady``.

## `SectionTracker.feed`

*Line 174, above `return`:*

A gated frame carries no spectrum, so its shares are zeros that
mean "nothing measured" rather than "no bass". Averaging them in
would drag every share towards zero through ordinary gaps.

*Line 193, above `if want == "drop" or self._held >= HOLD_S:`:*

A drop is announced the moment it is seen. Waiting out the hold
would put it late, and late is the one thing a drop cannot be.

## `SectionTracker._read`

*Line 207, above `if self._drop_for > 0.0:`:*

── drop ──
Called first: a drop is loud, bright and bass-heavy all at once, and
would otherwise satisfy nothing or be mistaken for a build's tail.

*Line 219, above `building = bright_lift >= BUILD_BRIGHT and low_ratio <= BUILD_LOW`:*

── build ──

*Line 225, above `self._build_for = max(0.0, self._build_for - dt * 0.5)`:*

The memory of a build decays rather than clearing, so a bar of the
bass poking through mid-build does not disqualify the drop.

*Line 229, above `if level_ratio <= BREAKDOWN_LEVEL:`:*

── breakdown ──


## `BassReturn` (2026-11-25)

The `SectionTracker` above still drives nothing. On the 156 BPM EDM test track it found one drop
of three (it wants a build first and did not see the builds). `BassReturn` asks only: was the
kick band away, and is it back at full?

- Fast level: the kick band's power (35-130 Hz, before any gain), smoothed `DROP_FAST_S`.
- Away: the 65th percentile of the last `DROP_LOOK_S` (3 s, kept at 50 ms steps) sits at least
  `DROP_RISE_DB` (9 dB) under it now.
- At full: within `DROP_NEAR_PEAK_DB` of the loudest bass so far (forgets 0.08 dB/s), and the bass
  at least `DROP_SHARE` (0.45) of all the power, so a synth swelling in does not count.
- `DROP_GAP_S` 8 s between drops, nothing in the first `DROP_WARM_S`.

Grid of 27 settings over 8 songs (scratch dropgrid.py). Picked 0.06 s / 9 dB / 0.45: the test
track's drops at 19.28, 123.88 and 173.12 s found 0.15, 0.13 and 0.07 s late, one more at 87 s
(the bass coming back after a breakdown), acid polyvox once, pop about once in two minutes.
Faster smoothing (0.04) caught them sooner but fired every 8-12 s on pop. Tuned on eight songs:
watch it on others.
