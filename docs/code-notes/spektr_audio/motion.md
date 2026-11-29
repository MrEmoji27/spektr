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

Both are expressed in seconds, so neither depends on the frame rate. cava's own filters are
counted per frame (``framerate_mod = 66/framerate``); glide borrows their shape and writes it
against time.

*Line 36, above `"snappy": dict(attack=0.09, release=0.30, attack_zeta=0.85, release_zeta=1.0),`:*

The tuning everything else was calibrated against. Kept as written
parameters rather than a bare constructor call so a profile is one
table entry, not a branch somewhere in the widget.

### `"glide": dict(soft=0.13, fall_s=0.55)` (remade 2026-11-29)

Judged by eye against the old glide, side by side. A big rise is up at once, a small one swells
(``soft``), and a falling bar holds, then drops under gravity and is gone in ``fall_s``.

The old glide (pre-blend, 0.24 s attack, 0.75 s release, snappy's attack for 120 ms after an
accent) showed .02 of a kick on its first frame, .47 at best, and was still .10 up 770 ms later.
On 32 songs with react "beat" it caught about half the beats. The pre-blend and the accent punch
are gone.

Two steps were tried on the way: cava 1.0.0's smoothing as it is (quick and clean, but four times
as restless on small noise), then that with the soft small rise and the longer fall, which won.

### `GLIDE_SPREAD_DECAY = 0.62`

Neighbour decay for glide, cava's monstercat filter (which cava ships switched off). Each bar's
level leaks to its neighbours multiplied by this per cell of distance, taken as a maximum, so a
hot band fattens the ones beside it instead of standing alone.

### `GLIDE_TAU`, `GLIDE_SMALL`, `GLIDE_BIG`, `GLIDE_HOLD_S`, `GLIDE_FALL_RELEASES`

``GLIDE_TAU`` 0.0454 s is cava's integral filter (keeps .693 of the gap each 1/60 s): 31% of a
step on the first frame. A rise under ``GLIDE_SMALL`` of full height takes ``soft``, one over
``GLIDE_BIG`` takes ``GLIDE_TAU``, between them in proportion. The size is measured from where
the rise began, so a big rise does not slow down near its top. A falling bar holds its peak for
``GLIDE_HOLD_S``. With a tempo react.py hands half a beat as ``release``, and the fall is over
inside ``GLIDE_FALL_RELEASES`` of those, 0.9 of a beat.

### `Spring._glide_step`

``peak * (1 - (t / fall_s)^2)``, then the filter. ``attack`` (a hit's 0.03 s, read against
snappy's 0.09 s) quickens only the rise. A target above the falling level ends the fall.

## `Spring`

A vector of critically-ish damped springs.

``response`` is the time to substantially reach a new target. ``zeta`` is
the damping ratio: 1.0 is critical (no overshoot), slightly below adds a
little life on transients, above makes it sluggish.

## `Spring.step`

Advance by ``dt``. ``attack`` and ``attack_zeta`` override the
rise for this step only -- how react.py gets a hit up without retuning.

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

A ceiling, not a setting: for snappy the faster of it and the spring's own release; for glide a
cap on ``fall_s`` (see ``GLIDE_FALL_RELEASES``). react.py hands half a beat when the tempo is
known, so a bar can fall between two kicks.
