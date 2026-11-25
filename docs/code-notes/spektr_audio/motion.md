# `spektr_audio/motion.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Frame-rate independent easing.

The original had a subtle bug worth spelling out. Attack and release were
correctly dt-corrected::

    attack = 1.0 - math.exp(-dt / self._attack_tau)      # correct
    self._vel[i] += (target - cur) * k
    self._vel[i] *= self._damping                        # not correct

``_damping`` was a raw per-frame multiply. So when the adaptive pacer moved
between 18 and 45 fps, the damping ratio changed with it and the bars visibly
changed weight mid-song. Peak hold had the same problem — ``_PEAK_HOLD = 8``
frames is 178 ms at 45 fps and 444 ms at 18 fps.

This is a proper damped spring parameterised in real units (seconds), with
sub-stepping so a long frame can never destabilise it. The feel is constant
whatever the frame rate does.

*Line 24, above `_MAX_STEP = 1.0 / 90.0`:*

Integration step. Longer frames are split into several of these.

*Line 27, above `PROFILES = {`:*

Motion personalities, as keyword arguments for :class:`Spring`.

Both are expressed in seconds and damping ratios, so neither depends on
the frame rate — deliberately *not* cava's gravity/integral filters, which
are framerate-dependent by construction (``framerate_mod = 66/framerate``).
The point of ``glide`` is to reproduce cava's *feel* — the lazy,
centre-weighted look — without importing the bug that motivated this
module in the first place.

*Line 36, above `"snappy": dict(attack=0.09, release=0.30, attack_zeta=0.85, release_zeta=1.0),`:*

The tuning everything else was calibrated against. Kept as written
parameters rather than a bare constructor call so a profile is one
table entry, not a branch somewhere in the widget.

*Line 40, above `"glide": dict(attack=0.24, release=0.75, attack_zeta=0.95, release_zeta=1.05),`:*

Slower to rise (a kick swells rather than snaps), overdamped on the
fall so bars sink without overshoot, and paired with the pre-blend and
neighbour spread below — between them the transients get rounded off
and the sustained middle of the spectrum accumulates height, which is
exactly why cava reads as busier in the centre.

*Line 48, above `GLIDE_BLEND_TAU = 0.06`:*

Temporal pre-blend applied to band targets in the ``glide`` profile, in
seconds. This is cava's noise-reduction smoothing done dt-correctly: the
raw spectrum is exponential-blended toward the spring's target before the
spring sees it, so a one-frame transient arrives already softened.

*Line 54, above `GLIDE_SPREAD_DECAY = 0.62`:*

Spatial neighbour decay for the ``glide`` profile — cava's monstercat
filter. Each bar's level leaks to its neighbours multiplied by this per
cell of distance, taken as a maximum, so a hot band fattens the ones
beside it instead of standing alone.

*Line 60, above `GLIDE_PUNCH_S = 0.12`:*

How long after a beat glide rises at snappy's speed, in seconds.

Glide rounds off every transient, and a kick is over in about 80 ms, so on
glide the kick and snare never quite arrived while the hats kept setting
off every beat effect -- a picture moving to the background of the song.
A beat (an accented onset, see :mod:`spektr_audio.audio.accent`) now skips the
pre-blend and rises on snappy's attack for this long: long enough for the
hit to land, short enough that a swell that starts after it still swells.
The fall, the spread and everything that is not a beat are glide as before.

## `Spring`

A vector of critically-ish damped springs.

``response`` is the time to substantially reach a new target. ``zeta`` is
the damping ratio: 1.0 is critical (no overshoot), slightly below adds a
little life on transients, above makes it sluggish.

## `Spring.step`

Advance by ``dt``. ``attack`` and ``attack_zeta`` override the
rise for this step only -- how glide lets a beat through at snappy's
speed without being retuned (see :data:`GLIDE_PUNCH_S`).

*Line 124, above `self.v[(self.x <= 0.0) & (self.v < 0.0)] = 0.0`:*

kill velocity at the rails so a clamped band doesn't stay wound up

## `Spring.retune`

Swap the spring's constants live — how a motion profile is applied.

Position and velocity are kept: retuning mid-song eases from wherever
the bars are now rather than teleporting them, which is the difference
between changing character and resetting the picture.

## `spread`

Cava's monstercat filter: a hot bar fattens its neighbours.

Each level leaks outward multiplied by ``decay`` per cell of distance,
taken as a maximum with what was already there, so spreading can only
ever raise a bar and a flat field is unchanged. Two passes — one per
direction — because the leak has to carry through intermediate bars to
reach the far side of a group.

A plain Python loop over at most N_BANDS elements, deliberately: the two
passes are sequential by nature (each bar reads the already-updated one
beside it), and that is exactly the dependency a vectorised maximum would
silently get wrong at the boundary.

## `Trace`

A dt-correct exponential blend, for the scope trace.

The old code used a fixed ``a = 0.45`` per frame, which meant the waveform
smoothed differently at different frame rates just like the bars did.


## `Spring.step(release=...)` (2026-11-25)

A ceiling, not a setting: the faster of it and the spring's own release. react.py hands half a
beat when the tempo is known, so glide (0.75 s) can still fall between two kicks at 156 BPM.
