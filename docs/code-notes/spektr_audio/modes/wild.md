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
