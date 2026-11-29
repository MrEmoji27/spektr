# `spektr_audio/modes/maelstrom.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

``Maelstrom`` — a real 2D incompressible fluid sim, stirred by the music.

Every field mode elsewhere in spektr (``Plasma``, ``Chladni``) is analytic: a
closed-form function of position and time, evaluated fresh every frame with
no memory of the frame before it. This is the opposite kind of thing — a
solver carrying real physical state (a velocity field and a dye field)
forward across frames, using Jos Stam's stable-fluids method: semi-Lagrangian
advection (unconditionally stable at any ``dt``, which matters at a variable
frame rate), vorticity confinement (puts back the small swirls advection's
numerical diffusion would otherwise smooth away), and Jacobi-iterated
pressure projection (the step that actually enforces incompressibility —
without it the flow has no internal pressure and never curls back on itself,
and it just reads as smoke drifting through nothing).

The whole thing is simulated on a small **fixed** internal grid, independent
of terminal size, then upsampled onto the real dot grid for display. A
20-ish-iteration Jacobi solve is trivial at 54x96 and would not be at
dot-grid resolution on a large terminal (up to 800x400). This is the same
lesson ``RAMP_STEPS``'s RLE tension and ``render.frac`` vs ``np.mod`` already
taught this codebase, generalised: simulate at the resolution the maths
needs, render at the resolution the eye needs, and don't confuse the two.

## `_neighbours`

Edge-clamped up/down/left/right neighbour grids — a solid-walled box,
not a periodic one, so nothing teleports across the screen.

## `_advect`

Semi-Lagrangian: trace each cell backward through the flow one ``dt``
and sample there, rather than push values forward (which is what makes
an explicit advection scheme blow up at anything but a tiny time step).

## `_apply_vorticity`

Pushes each cell along the gradient of |curl|, scaled by the curl
itself — the standard stable-fluids trick for putting small swirls back
in that the numerical diffusion of a coarse grid would otherwise erase.

## `_project`

Solve a Poisson equation for pressure (Jacobi relaxation) and subtract
its gradient from velocity. This is what enforces incompressibility —
the field has no sources or sinks except where forcing just put them —
and it's the step that makes flow curl back on itself instead of just
drifting outward forever.

## `_maelstrom`

A real fluid sim, stirred by the music, drawn on octant cells.

Two modes share this body. ``octant=False`` is the original: the dye
field is thresholded against a fixed level and packed into braille, so
the fluid reads as a field of stipple with a ragged edge. ``octant=True``
draws the identical field as Unicode 16 octant glyphs, 2x4 subcells at
two colours a cell: ``cell_hilo`` pulls each cell's (min, max) into the
two ramp ends and ``pack_octant`` lights every subcell at or above the
cell's own midpoint. The fluid fills its whole viewport — it is a
continuous field, not a shape against empty space — which is exactly the
case the two-colour packer exists for. See :func:`render.pack_octant`.

The whole thing is simulated on a small **fixed** internal grid, independent
of terminal size, then upsampled onto the real dot grid for display. A
20-ish-iteration Jacobi solve is trivial at 54x96 and would not be at
dot-grid resolution on a large terminal (up to 800x400). This is the same
lesson ``RAMP_STEPS``'s RLE tension and ``render.frac`` vs ``np.mod`` already
taught this codebase, generalised: simulate at the resolution the maths
needs, render at the resolution the eye needs, and don't confuse the two.

*Line 154, above `st = ctx.scratch("maelstrom" if not octant else "maelstrom_fine", _state)`:*

The sim state is the mode's one piece of mutable state, and each version
keeps its own: sharing one would make the two modes advance each other's
fluid, so every frame would come out "different" for no reason.

*Line 160, on `dt = min(max(ctx.dt, 0.0), 1.0 / 20.0)`:*

capped so a stall can't blow the sim up

*Line 165, above `hit = bool(ctx.onsets)`:*

A real onset drops a radial burst into the sim. The old fast/slow
envelope pair over the bass band fired on any rise in level — a swell
stirred the pot exactly as hard as a drum hit — where the analyser's
spectral-flux detector fires on transients wherever they sit in the
band plan, so a snare bursts as well as a kick.

*Line 172, above `emit = dt * 60.0`:*

── 1. force / emit — every input is a forcing term, nothing is drawn
directly. Bass is a hose straight up the middle; the spread spectrum both
nudges horizontal velocity along the bottom edge and injects dye there,
so the emitter *is* the spectrum and the flow carries its print upward;
a hit drops a radial impulse burst.

Emission is per *second*, not per frame. These were plain per-frame
additions, which is a rate in disguise: the same music injects 2.4x the
force and dye at 144 fps that it does at 60, so the sim looks like a
different fluid on a different display. Scaling by ``dt * 60`` keeps the
tuned appearance at 60 fps exactly as it was and makes every other rate
match it.

*Line 195, above `dye[_SIM_H - 2, :] = np.clip(dye[_SIM_H - 2, :] + spread_bands * 0.55 * emit, 0.0, 1.0)`:*

A dye source shaped like the spectrum. Without it the only smoke in the
sim came from the centre hose and the hit bursts, so what the individual
bands did was visible in the *motion* and never in the material being
moved — the fluid was reacting to a spectrum the picture never showed.

*Line 211, above `old_vy, old_vx = vy, vx`:*

── 2. advect — both velocity (self-advection) and dye, through the
pre-advection field

*Line 218, above `vy, vx = _apply_vorticity(vy, vx, dt, strength=0.6 + treble * 2.6)`:*

── 3. vorticity confinement — treble turns up the swirl ──

*Line 221, above `vy = _jacobi_diffuse(vy, diff=0.02, dt=dt, iters=3)`:*

── 4. diffuse — light viscosity, a little more for the dye so it
spreads like smoke rather than staying a hairline

*Line 227, above `vy, vx = _project(vy, vx, iters=16)`:*

── 5. project — enforce incompressibility ──

*Line 230, above `vy *= 0.995 ** emit`:*

Dissipation is per *second* too, for the same reason the emission above
is: a bare per-frame multiply is a rate in disguise, and this one was
left behind when the forcing terms were converted. At 24 fps the dye
kept 0.997**24 = 93% of itself each second where at 240 fps it kept
0.997**240 = 49%, so the smoke lingered nearly twice as long on a slow
display — 82% of the screen lit at 24 fps against 40% at 240, on the
same music. Raising to ``emit`` leaves the tuned 60 fps look untouched
and makes every other rate match it.

## `maelstrom_fine`

Maelstrom on octant cells.

Separate mode rather than a switch on the original, for the same reason
Kaleidoscope (o) is: octants are Unicode 16 and an older terminal or
font draws a grid of tofu, which is a thing to opt into rather than to
discover when a mode you liked stops working. The two versions also keep
separate sims in scratch, so switching between them never advances the
other's fluid.

## `maelstrom_gpu` (2026-11-29)

The tablet keeps the fluid (`MaelstromGpu.kt`); this sends the music: `MAELSTROM_GPU_HEAD` floats
(dt, bass, treble, burst or not, its row, column and angle, start afresh), 17 palette indexes up
the ramp, the 96 bands. The bursts draw from `default_rng(131)` in the terminal's order, in a
scratch of their own. Change a step of `_maelstrom` and the shaders change with it:
`tests/test_maelstrom_gpu.py` runs the shaders' maths in numpy from this frame against
`_maelstrom` for 30 frames.
