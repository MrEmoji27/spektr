# `spektr_audio/modes/wild.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

The wild family: four modes as wild as Crosscurrent, without the tunnel.

Crosscurrent's charge comes from four things at once: two streams running
against each other, a motion that speeds up with the music, sparks where the
streams meet, and light that stutters on the beat. Each mode here keeps that
and drops the tunnel:

- ``Riptide``: two currents of wave lines sweeping across a flat screen in
  opposite directions, sparking where they cross, bent by a shockwave on
  every hit;
- ``Twin Storms``: two whirlpools of particles spinning opposite ways and
  trading streams, colliding in the middle;
- ``Arc Storm``: lightning across the screen, an arc per slice of the
  spectrum, forking on hits;
- ``Shatter``: a pane of glass in shards that fill with the music and blow
  apart where a hit lands.

## `_plane`

The dot grid as a flat plane: ``y`` runs -1..1 down the frame, ``x``
the same scale across, so a unit is the same length both ways.

## `(module)`

*Line 52, end of block:*

── Riptide ──────────────────────────────────────────────────────────────────

*Line 54, above `_RT_LINES = 7.0`:*

Lines of each current across the height of the frame.

*Line 57, above `_RT_ANGLE = 0.55`:*

Each current's angle from the vertical, in radians; the two lean opposite ways.

*Line 60, above `_RT_WIDTH = 0.11`:*

A line's half-width, as a share of the gap between lines.

*Line 63, above `_RT_SHOCK_SPEED = 2.4`:*

A hit's shockwave: how fast it spreads (plane units a second), how long it
lasts, how far it bends the lines, and how many run at once.

## `riptide`

Two currents of wave lines running against each other across the screen.

One current leans one way and runs on the bass, the other leans the other
way and runs on the top end, each faster the louder its half of the
spectrum. The lines wave harder as the music gets louder, and where two
lines cross they spark. A hit bends every line with a shockwave rolling
out from where it lands and kicks both currents forward, and while the
music is hitting the lines stutter into dashes.

## `riptide.build`

*Line 91, above `return {"ua": x * ca + y * sa, "ub": x * ca - y * sa, "va": va, "vb": vb,`:*

the waves' sines, once: sin(a + b) = sin a cos b + cos a sin b

## `riptide`

*Line 117, above `r = np.hypot(x - np.float32(ox), y - np.float32(oy))`:*

its distance field, once, for as long as it runs

*Line 121, above `wave = np.float32(0.05 + 0.25 * level)`:*

the lines wave harder as the music gets louder, and every live shock
bends them

*Line 134, above `ridge = np.float32(1.0) - np.abs(r - np.float32(front)) * np.float32(1 / 0.2)`:*

a tent round the front: a ridge the lines ride over

*Line 146, above `da = ua - np.rint(ua)`:*

distance to the nearest line of each current, in gaps, worked in place

*Line 153, above `step = int(ctx.t * 14)`:*

stutter: the lines break into dashes whose gaps jump every strobe

*Line 160, above `heat = on_a.astype(np.float32)`:*

One flat colour per current, the bass one low on the ramp and the top
end's higher, and the crossings hot. It used to shade each line from
its centre out, which put a different colour in nearly every cell: the
picture cost 8 ms to draw and another 9 ms to hand to the terminal, as
a colour change every few characters, and went over a 60 fps frame at
400x100. Flat colours say the same thing about which current is which.

## `(module)`

*Line 173, end of block:*

── Twin Storms ──────────────────────────────────────────────────────────────

*Line 175, above `_TS_N = 520`:*

Particles across both storms.

*Line 178, above `_TS_EYE = 0.55`:*

The storms' eyes, as a share of the half-width out from the middle.

*Line 181, above `_TS_TRAIL = 0.09`:*

How long a particle's trail lingers, in seconds.

*Line 184, above `_TS_TRADE = 2.5`:*

The chance a second, scaled by how loud it is, that a particle on the
side facing the other storm is pulled across into it.

## `twin_storms`

Two whirlpools spinning against each other, and the storm between them.

The left storm spins on the bass, the right one the other way on the top
end, each faster the louder its half of the spectrum, the inside of each
faster than its rim. Particles on the rim facing the other storm are
pulled across into it, more of them the louder it is, so streams cross the
middle and spark where they meet. A hit flings every particle outward and
the storms draw them back in.

*Line 228, above `target = np.array([0.8 + 9.0 * bass, -(0.8 + 9.0 * treble)])`:*

each storm's spin eases toward what its half of the spectrum asks for

*Line 241, above `st["rv"] += (st["rest"] - rad) * np.float32(10.0 * dt)`:*

a spring back to each particle's own orbit, damped

*Line 247, above `facing = np.cos(st["th"]) * np.where(side == 0, 1.0, -1.0) > 0.92`:*

the rim facing the other storm pulls particles across

*Line 262, above `heat = np.where(side == 0, 0.3 + 0.35 * bass, 0.55 + 0.3 * treble).astype(np.float32)`:*

the left storm low on the ramp, the right one high, the middle sparking

## `(module)`

*Line 272, end of block:*

── Arc Storm ────────────────────────────────────────────────────────────────

*Line 274, above `_AS_ARCS = 7`:*

Arcs across the screen, one per slice of the spectrum, bass at the bottom.

*Line 277, above `_AS_FLOOR = 0.07`:*

Below this a slice's arc is not drawn.

*Line 280, above `_AS_HOLD_S = 0.14`:*

How long an arc holds one shape before it jumps to another, in seconds:
lightning holds for a moment, it does not boil.

*Line 284, above `_AS_GLOW = 0.07`:*

How long the glow of an arc lingers after it jumps, in seconds.

*Line 287, above `_AS_FORK_S = 0.25`:*

A fork's life, in seconds.

## `arc_storm`

Lightning across the screen: an arc for each slice of the spectrum.

Each slice of the spectrum, bass at the bottom and the top end at the
top, is an arc of lightning pinned to both edges of the frame. The louder
its slice, the brighter it burns and the wilder it zig-zags, and a quiet
slice goes dark, so a loud passage fills the screen with lightning and a
quiet one leaves a line or two. Arcs hold a shape for a moment and jump to
another, the way lightning does. A hit reshapes every arc at once,
flares them, and throws forks off them.

*Line 352, above `x0 = int(rng.integers(0, dc))`:*

a fork off this arc, at a random point, heading up or down

## `(module)`

*Line 375, end of block:*

── Shatter ──────────────────────────────────────────────────────────────────

*Line 377, above `_SH_ACROSS, _SH_DOWN = 7, 4`:*

Shards across and down the pane.

*Line 380, above `_SH_BLAST = 1.6`:*

How hard a hit blows the shards apart, and how fast they spring back.

*Line 385, above `_SH_CRACKS = 7`:*

A hit's cracks: how many run out from where it lands, and how long they last.

## `_pane`

*Line 409, above `iy, ix = np.nonzero(~edge & ((rows % 2 == 0) & (cols % 2 == 0)))`:*

the inside of each shard as a stipple, every other dot each way, each
with its own threshold so a shard fills in grain by grain as it gets loud

## `shatter`

A pane of glass in shards, and every hit breaking it.

The pane is cut into shards, the bass on the left and the top end on the
right, and each fills with grain as its part of the spectrum gets loud. A
hit lands somewhere on the pane: cracks run out from the point, it
flashes, and the shards near it are blown apart, the nearest hardest.
They spring back together between the hits, so a steady beat keeps the
pane breaking and mending, and a quiet passage lets it close up.

*Line 464, above `cracks = [(hy, hx, float(a), ctx.t, s,`:*

each crack's jag is drawn once, so it grows along the same line

*Line 475, above `il = pane["il"]`:*

the grain inside each shard, as much of it as its band is loud

*Line 480, above `el = pane["el"]`:*

the edges, always there, brighter where a hit just landed

*Line 485, above `live = []`:*

the cracks: jagged lines running out from where the hit landed

## Played by the drums (2026-10-04)

The wild modes' reactivity, reworked. The
four read two things: the loudness of the low and high halves of the spectrum, and "a hit
happened" (`_hit`, any onset). They ignored the beat clock, the bar, which drum it was, and
where the song was. Measured on a scripted 16-bar song (calm, build, drop, break; kick, snare
and hats on a 120 bpm grid; `wild_diag.py` in the session scratchpad):

- a kick, a snare and a hat drew the same answer in every mode (Riptide .24/.30/.26 churn);
- motion did not follow the beat (on-beat against off-beat churn 0.2 to 0.8);
- two of them went quieter in the drop: Twin Storms lit .35 in the calm and .29 in the drop,
  Shatter moved .16 in the calm and .07 in the drop.

**The conductor.** `_conduct(ctx, st)` gives every mode the same reading of the music, built on
the JP LED Wall's own beat clock and section director (`led_wall.clock`, `led_wall.section_of`):
`kick`, `snare`, `hat` (this frame's hit, by the analyser's drum guess, an unnamed hit counted as
a kick, as the wall does), `beat`, `down` (the first beat of a bar), `phase`, `pulse`, `sixteenth`
(the beat grid, or eight steps a second with no tempo), `section`, `drop` (the frame a build turns
into a groove or a peak), and `intensity`: calm .2, build rising .4 to .85 over `BUILD_S`, groove
.65, peak 1, break .12, blended 70/30 with the level and eased over `_INTENSITY_S`. Its levels and
intensity start where the music is, so a mode change never shows a fake build.

**Each mode plays it its own way.**

| | kick | snare | hat | downbeat | the song |
|---|---|---|---|---|---|
| Riptide | the first current surges a line forward | a shockwave from the left, then the right | the second current ticks | the crossings flash and the lines stutter | flow is a quarter line a beat, scaled by intensity; waves and widths grow with it |
| Twin Storms | the left storm throws its particles out | the right storm throws | 8 particles trade across the middle | 40 trade at once, the middle flares | spin follows the tempo; the storms close in as intensity rises and collide at the drop |
| Arc Storm | the two low arcs strike, forks down | the three middle arcs, forks either way | the two top arcs | a bolt top to bottom, stepping across by the golden ratio each bar | arcs reshape on 16ths (8ths when calm); a quiet slice's floor rises when calm |
| Shatter | a blast from below the middle | a crack and a small blast, left then right | three shards glint, a tiny tap | in a peak the whole pane jolts outward | cracks hold four times as long in a build; the drop blows it apart from the centre; a break mends it slowly |

Shatter also breathes on every beat without a kick, a small push from the bottom, so a calm
passage still moves in time.

**Twin Storms needed a limit.** A snare roll throws the right storm sixteen times a bar, and
each throw used to add to the last: the storm left the screen. A throw is now capped
(`_TS_FLING_MAX`), shrinks for particles already far out, and a storm's spin is held within
`_TS_SPIN_MAX` of what the tempo asks.

After, same song: kick/snare/hat .13/.15/.07 (Riptide), .11/.15/.05 (Shatter); lit in calm,
build, drop, break: Riptide .46 .49 .52 .44, Twin Storms .37 .47 .53 .31, Arc Storm .26 .42 .48
.27, Shatter .32 .63 .54 .36. Frame cost at 160x45 the same or lower (Riptide 1.9 to 1.6 ms).

## Twin Storms on beats only (2026-10-04, later)

Twin Storms reacted worse with in-depth audio info: beats are enough, and a wild mode reacts wildly on
the beat. It no longer
reads the drums or the sections. On every beat (`m.beat`): every particle gets a throw (0.5 to 1.3,
shrinking for those already out, capped at `_TS_FLING_MAX`), the spin whips up (`whirl`, back down
over 0.35 of a beat), both storms flash, and `_TS_BEAT_TRADE` (12) particles facing the other storm
cross into it. The first beat of a bar does it 1.6 times as hard and trades `_TS_DOWN_TRADE` (36).
The storms stay where they are. The level only tints them, so loud and quiet differ.

The first try threw every particle 2 to 4.5 on every beat: twice a second at 120 bpm they never fell
back and both storms stayed blown apart. Smaller throws and the spin burst keep the two whirlpools.

## Every beat lands (2026-10-04, later)

A wild mode reacts wildly on the beat. Measured with steady music on a 120 bpm clock
and no other hits, change in the frames just after a beat against mid-beat: Riptide 1.53, Shatter
3.39 (it breathes on every beat already), Arc Storm 0.99, Twin Storms 0.92.

- **Arc Storm** treats every beat as a kick (0.9) as well as any kick it hears: the two low arcs
  strike and fork. Its arcs reshape on 8ths in a loud passage and on quarters in a quiet one (they
  were on 16ths and 8ths), so the strike is not lost in constant reshaping. 1.44.
- **Twin Storms** rests at a slower spin (0.7 of the tempo) and whips to six times that on the beat,
  at once rather than eased in, and back over a fifth of a beat. Its trails change colour on every
  frame, which saturates the measure, so it was judged on frames across one beat: a flash on the beat,
  long whipped spirals just after, sparse and calm by the end.

## Riptide in place (2026-11-05)

The two currents run in three kept buffers (`t1..t3`), the same operations in the same order, so
every float is the same. Each shock's ridge (zero 0.2 past its front) is worked out in its ring's
bounding box; a shock now carries its centre `ox`. 7.4 -> 3.3 ms, bit-identical.

## On the GPU (2026-11-25)

- **Riptide**: `_riptide_advance` (surges, runs, kick, hat, cross, the snare's shockwaves);
  `riptide_gpu` (57 floats, up to 6 shocks as centre, front, bend). `RIPTIDE_FS` per pixel.
- **Twin Storms**: `_storm_advance` (whirl, spins, the beat's fling and trades, every particle's
  place and light); `twin_storms_gpu` on the points path: each particle a streak back along its
  orbit, 0.12 s of it, the terminal's 0.09 s trail without a kept picture.

Pictures unchanged. `tests/test_riptide_gpu.py` (feeds snares through `drums`),
`tests/test_twin_storms_gpu.py`.

## Twin Storms: the infinity loop (2026-11-25)

The two storms spin opposite ways, so where they meet both streams run the same way: the flow of
a figure-eight already. At 124 bpm or more (`_TS_LOOP_ON_BPM`) `_ts_loop` pulls them into one:
Bernoulli's lemniscate (`_ts_lemniscate`), fattened 1.3 times, tips 1.75 eye distances out and
never past the screen's top and bottom (`_ts_reach`). Joining takes 1.2 s; under 114 bpm
(`_TS_LOOP_OFF_BPM`) it lets go over 2.5 s. Between the two it stays as it was.

- Each particle starts on the loop where it is on its storm: t is half the storm's angle, since
  a lobe's half-turn of t is the storm's whole turn. t runs down, so the right lobe turns
  clockwise and the left anticlockwise, the storms' own ways.
- It rides at the storm's spin, so a beat still whips the loop round. A fling still throws
  particles out from their lobe, fading at the crossing. Its lane across the ribbon follows the
  curve's smooth normal: the outward one turns round at the crossing and made particles hop.
- Fully joined, the storms follow the loop (side and angle from t), so on the way out each
  particle lets go from where it is, on the storm of the lobe it was riding. No trading while
  looped: the loop carries them across.
- `_ts_place` gives every particle's place, now or `back` seconds ago, for both the terminal's
  dots and the tablet's streaks. Without the loop it is the old arithmetic, float32, to the bit.

Tests: `tests/test_twin_storms_loop.py` (joins, never at a slow tempo, holds between, breaks off
slowly, silence lets go, nothing jumps more than 0.2 a frame, the tablet's bytes on the loop).


## Sized beats, not a metronome (2026-11-28)

Some wild modes only bounced, the reaction tied to a high BPM. Probe
(`wild_probe.py`, internal): five wild modes on three pop songs and Void/Acid. Each beat's motion
did not follow the kick heard at it (correlation about 0.05); quiet beats moved as much as loud;
the slam kept the picture zoomed 240 ms of a 385 ms beat. Without the slam Twin Storms had no beat
contrast (1.00 to 1.06) and the same churn on every song: its spin was the BPM, its fling every beat.

- `wild_beat` (`_shared.py`) sizes each beat: the kick (hits' low band, its light at the fire
  0.35 + 0.65 x size) times the section (conductor intensity, 0.4 + 0.6 x). It takes a kick up to
  0.15 of a beat early, waits up to 70 ms for a late one, and lands a kickless beat at 0.3.
  Beat sizes on the five songs: 0.33 to 0.9 (were 0.8 or 1.0).
- Slam envelope: 0.12 of a beat, at most 45 ms (was 0.22, 70 ms). Whole-picture zoom 68% of
  frames to 39% on Void.
- **Twin Storms**: throw 1.6 x size, flash and trades by size, the big trade (36) only on the
  strongest beats. Rest spin 0.7 x (0.5 + 0.7 x intensity), not the tempo.
- **Arc Storm**: the beat strikes the low arcs at its size (was 0.9 always). Arcs nobody struck
  reshape every half bar, a bar when calm (were 8ths and quarters); with no tempo, as before.
Clips: build/wild-2026-11-28/ (before top, after bottom, Void 100-130 s, drop at 23.9 s).

### Reverted the same day: kick sizing

The clips missed most of the fast beats on Into the Void.
Measured: before and after, only 46-55% of Void's beats got a slam; the beat clock had the tempo
(156) but sat on the off-beat for long stretches. Kick sizing made it worse there (0.55 -> 0.46):
Void's low band fires on every 16th at one strength, so "the kick's size" was noise and slams
shrank to about 0.43. `wild_beat` is back to 1.0 on the bar's first beat, 0.8 on the others, on
every wrap of the clock. Kept: the shorter slam, Twin Storms' spin by the section, Arc Storm's
held arcs. The off-beat lock is the tracker's (audio/tempo.py) to fix.

## Arc Storm flashes and crawls (2026-12-01)

Arc Storm felt odd. Every arc was drawn every frame at 0.22 of light or more, and
an arc nobody struck held its shape for half a bar, then swapped it (the 2026-11-28 fix against
reshaping on every 8th): the lightning hung still like neon, 47 % of frames unchanged on acid, and
jumped. Now an arc's light is mostly its strike's flash (`_AS_FLASH` x the flare, which dies in
0.12 s); the band's level alone leaves a faint arc only when loud (`_AS_RESIDUAL` 0.35). Struck,
an arc snaps to a new shape; unstruck, it eases toward its next shape (`aims`, `_AS_CRAWL_S`
0.15 s) instead of holding then jumping. On acid (docs probe family_probe): movement 4.5x, still
frames 47 % to 23 %, light range 0.16 to 0.40.

## Twin Storms in a tall, narrow window

A particle starts between radius 0.12 and `reach`, and `reach` shrinks with the window's aspect. In a 6 by 50 window it
would fall under 0.12, and a random number from an empty range is an error. So it never goes below 0.12: one thin ring.
