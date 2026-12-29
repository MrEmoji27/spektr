# `spektr_audio/audio/bars.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Which beat of the bar we are on, from what the drums did.

The onset detector says *when* the beats are and roughly how fast. It has no
idea which of them is beat one, and that is the difference between a mode that
pulses and a mode that phrases: a change that lands on the downbeat reads as
musical, and the same change a beat early reads as a glitch.

Nothing in a spectrum marks a downbeat. What marks it is the pattern: in
almost everything spektr will ever be pointed at, the kick is on one and the
snare answers on two and four. So this takes the drum likelihoods
:mod:`spektr_audio.audio.drums` already produces, files each onset against the beat
grid the tempo tracker already has, and asks which rotation of that grid best
matches the pattern.

Two deliberate limits, both the same kind of honesty the detector keeps:

* **It assumes four beats to the bar.** Three-four exists and this will be
  wrong about it. Reporting a wrong bar confidently is worse than reporting
  none, so :attr:`confidence` is what a caller checks, not the phase.
* **It refuses to guess.** A four-on-the-floor with no snare has no downbeat
  anyone can hear, and the right answer there is "I don't know" rather than
  whichever of the four was fractionally ahead. That is what
  :data:`MIN_MARGIN` is for.

*Line 29, above `BEATS = 4`:*

Beats to the bar. See the module docstring for why this is not a setting.

*Line 32, above `KICK_ON = (1.0, 0.0, 0.45, 0.0)`:*

Where each drum is expected to fall, indexed by beat within the bar.

The kick carries the downbeat and, more weakly, the third beat — weakly
because a kick on three is common but far from universal, and scoring it as
hard as the downbeat makes a two-beat rotation look as good as the right
one. The snare's two-and-four is the stronger signal of the pair and is
what actually breaks that tie.

*Line 42, above `HARMONY_ON = (1.0, 0.0, 0.30, 0.0)`:*

Where a change of chord falls. Overwhelmingly the downbeat, and after that
the half bar.

This is the cue that settles what the drums cannot. A kick on one and
three with a snare either side is symmetric: rotating the bar by two beats
maps the pattern exactly onto itself, so no amount of drum evidence can say
which kick is the downbeat. A listener resolves it by harmony -- the chord
changes on the one -- and so does this. Dynamics would have been the other
candidate and are not available: the analyser's auto-sensitivity flattens
accents so thoroughly that a kick played at 0.65 measured a *larger* rise
than the same kick at 1.0 in the same bar.

*Line 55, above `_KICK_C = np.asarray(KICK_ON) - np.mean(KICK_ON)`:*

The same templates with their average taken out, which is what the scoring
actually correlates against.

This matters more than it looks. A snare on two and four is unchanged by
rotating the bar a half turn, so it scores identically for "beat one is
here" and "beat one is two beats away" — and as a raw sum that identical
part is *added to both*, swamping the kick, which is the only term that can
tell them apart. On a plain backbeat the winner led by 12% of the total and
was thrown away as indecisive, while the kick on its own led by 55%.

Taking the mean out leaves a correlation: it answers "is the mass
distributed like this template" and ignores how much of it there is. Even
spread now scores exactly zero rather than scoring well everywhere, which
is why a four-on-the-floor falls out as unknown instead of as a tie that
happens to be under the margin.

## `_rolls`

``template`` at every rotation, one per row: row ``k`` is
``np.roll(template, k)``. Built once rather than on every hit.

## `(module)`

*Line 85, above `HARMONY_WEIGHT = 2.0`:*

How much the harmony cue counts against the drums. Set so it decides a
symmetric pattern, where the drum terms cancel exactly, without being able
to overrule a plain backbeat where the drums are unambiguous.

*Line 90, above `MIN_ONSETS = 8`:*

How much evidence before an answer is offered at all, in onsets.

*Line 93, above `MIN_MARGIN = 0.15`:*

How far the best rotation must beat the runner-up, as a share of the best
score. Below this the pattern does not actually say which beat is one.

*Line 97, above `REGRID_AFTER = 4`:*

How many onsets in a row have to agree on a new tempo before the grid is
rebuilt around it.

The tempo estimate wobbles on real material -- measured across a 120 to
150 BPM change it reported 150, then 75, then nothing, then 75 again
within a few seconds. Rebuilding on the first disagreement meant the
accumulated metre was thrown away faster than eight onsets could refill
it, and the downbeat was never found again for the rest of the track.
Waiting for agreement costs a beat or two after a real change and survives
the wobble.

*Line 109, end of block:*

A tempo estimate that is out by an octave is not recoverable here.

Gap-based tempo estimation is prone to octave errors and a backbeat
provokes them: kick on one with snares on two and four gives gaps of 0.4,
0.8, 0.4 seconds, and on a 150 BPM track the analyser settled on 75. That
makes the bar cover eight real beats, no rotation fits, and the downbeat
stays unknown for as long as the estimate is wrong.

Refiling the recent onsets at half and double the period was tried and
removed. It cannot be done safely: the fit scores of two grids are not
comparable, because a coarser grid concentrates the same evidence into
fewer residues and scores higher for it. Used as a tiebreak it overruled
grids that were working; used as a fallback it manufactured a confident
downbeat for a four-on-the-floor, which has none. Reporting nothing while
the tempo is wrong is the correct failure, and fixing it belongs in the
tempo estimate rather than here.

*Line 126, above `DECAY = 0.85`:*

How much a bar of evidence fades per bar. Old material should stop voting
once the music has moved on, but not so fast that a fill erases the metre.

## `BarTracker`

Files onsets against the beat grid and reports where the bar starts.

Fed one onset at a time, with the drum likelihoods for it and the current
beat period. Cheap: a handful of floats per onset and no allocation, so it
can sit in the analyser's path without costing it anything.

## `BarTracker._reset`

*Line 148, above `self._kick = np.zeros(BEATS)`:*

Accumulated kick and snare mass per residue of the beat grid.

*Line 151, above `self._harmony = np.zeros(BEATS)`:*

How much the harmony moved at each residue of the grid.

*Line 153, above `self._prev_residue: int | None = None`:*

Which residue the previous onset sat on. Harmony is credited
backwards to it; see :meth:`feed`.

*Line 156, above `self._regrid: float | None = None`:*

A tempo that disagrees with the grid in force, and how many onsets
in a row have agreed with it. See :data:`REGRID_AFTER`.

*Line 160, above `self._anchor: float | None = None`:*

The onset every later one is counted from, and the period in force
when it was taken. Both are dropped when the tempo moves.

*Line 165, above `self._down: int | None = None`:*

Which residue of the grid the downbeat sits on, or ``None`` while
the pattern has not said. This is the answer; :attr:`beat` and
:meth:`phase` are both read off it.

*Line 169, above `self.beat: int | None = None`:*

Which beat of the bar the last onset was, or ``None`` when unknown.

*Line 171, above `self.confidence = 0.0`:*

0..1. Zero means the pattern does not say, which is common and not
a failure — plenty of music has no downbeat to find.

## `BarTracker.reset`

Forget everything. For a new track, or coming out of silence.

## `BarTracker.feed`

File one onset, then re-read the metre.

``t`` is when the onset landed, ``period`` the seconds between beats
the tempo tracker currently believes, ``drums`` the likelihoods from
:func:`spektr_audio.audio.drums.classify`, and ``harmony`` how far the chord
moved since the previous onset -- 0.0 when there is nothing tonal, or
when the caller has no chroma to offer.

*Line 190, above `self._down = None`:*

No tempo means no grid to file against; anything counted now
would be filed against a guess.

*Line 202, above `agrees = (`:*

Wait for the new tempo to be confirmed before believing it. A
single wobbling estimate must not cost the metre.

*Line 216, above `self._kick[:] = 0.0`:*

The grid this evidence was counted on no longer exists. Keeping
it would file new onsets against old spacing, which is how a
tracker ends up confidently a beat out for the rest of a song.

*Line 228, end of block:*

The onsets themselves are kept: they are still evidence, just
evidence that has to be refiled against the new spacing.

*Line 233, above `if abs(steps - round(steps)) > 0.25:`:*

A hit that does not sit near the grid is a flam, a fill or a wrong
tempo; counting it would blur every residue towards equal.

*Line 240, above `if self._prev_residue is not None:`:*

Harmony is credited to the *previous* onset, not this one. The
measurement is "how far the chord moved between the last hit and
this one", and a chord that changes on the downbeat has not visibly
moved at the instant the downbeat is struck -- it has moved by the
time the next hit lands. Crediting it forwards put the estimate a
beat late and the reported downbeat half a bar out.

## `BarTracker._score`

*Line 277, above `if top <= 1e-9:`:*

Zero or below means nothing correlates: evenly spread mass, or a
pattern that fits no rotation better than the average one.

*Line 288, above `self._down = None`:*

Two rotations fit about as well, so the pattern is not saying
which beat is one. A steady four-on-the-floor lives here.

*Line 295, above `self._down = best`:*

``best`` is the rotation that puts the downbeat on residue ``best``,
so the beat this onset landed on is its distance from there.

## `BarTracker.phase`

0..1 across the bar, 0.0 on the downbeat.

Returns 0.0 whenever the downbeat is unknown, the same way
``beat_phase`` reports 0.0 on an unknown tempo. A caller that needs to
tell "on the downbeat" from "no idea" checks :attr:`confidence`.

*Line 310, above `steps = (now - self._anchor) / self._period`:*

Downbeats land on the anchor plus whole bars, offset by whichever
residue the pattern picked out.

## Bars on the beat clock (2026-09-27)

`BarTracker` used to keep its own grid: anchored at the first onset's time and
stepped by a fixed period. It was never tied to the beat tracker, so on a real
song a small tempo error drifted the bar grid off the beats within a minute;
median bar F on the RWC-R tune songs was about 0.03.

Now the analyser passes `pos`, the beat tracker's continuous beat position
(`BeatTracker.position_at(t)`; whole numbers are beats), to `feed` and
`phase`. Hits are filed against the beat they land on, and the bar phase is
read on the same clock the beats come from, so bars and beats cannot drift
apart. The anchor is rounded to a whole beat (a first hit between beats would
otherwise offset every bar). The time-based path is kept for callers that pass
no `pos`.

When the beat tracker re-locks (`BeatTracker.epoch` changes, or a new tracker
after a rate change), its beat count restarts, so the analyser resets the bar
evidence (`Analyser._bar_epoch`).

Result (offline check, 10 tune songs): median bar F 0.03 -> 0.25; r008 0 ->
0.74, r005 0.06 -> 0.42, r001/r002 0.61/0.67. What is left: picking which beat
is "1" (some songs land best two or three beats off) and confidence (some songs
publish few bars). The kick/snare templates cannot tell beat 1 from beat 3 on
many arrangements; richer evidence (bass energy, chord changes) is the next
step, judged against the tune set.

## When the rhythm stops

A sustained note or noise can keep the gate open indefinitely. In that case a
score computed at the last hit used to last just as long. The analyser now calls
`advance(now, pos)` every hop. Only a hit accepted on the grid renews the score.
Keep two bars for sparse patterns, then fade linearly over one bar. At three
bars, clear the reading but keep the kick, snare and harmony votes. One hit
on the grid can then bring the bar back after a long breakdown.

An anchor set from a beat position is measured in beats. If the beat
tracker loses its position, withhold the reading until another on-grid hit.
A confirmed grid change clears both the votes and the reading, even if the
first hit misses the new grid.
