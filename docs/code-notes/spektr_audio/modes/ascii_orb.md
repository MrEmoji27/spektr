# `spektr_audio/modes/ascii_orb.py`

Written for this project, not moved out of code (see [the index](../../README.md)). Added 2026-11-24.

## Why

The user asked (2026-11-24) for "a fully animated ascii mode, smooth and functional". Boombox
already draws in ASCII picked by shape (`render/asciiart.py`), but it is a still picture that
music moves. This one moves every frame.

## The picture

A globe in space, worked out as light at six points a cell (`_light`), then turned into ASCII:

- **Flat cells take a density ramp** (` .:-=+*#%@`), edges take the shape pick. Shape alone
  turned the whole face into `|` (a smooth gradient gives every cell the same six numbers), and
  the sphere's shading was lost. Checked by eye in Windows Terminal.
- The orb: a sphere of the rim's radius at each angle, lit from the upper left (the light drifts
  a little), with a pattern of land and latitude bands in the globe's own frame, tilted and
  turning. A rim light that flares on a kick.
- The ring: a tilted ellipse, one width all the way round (`ring_grad`, the true distance; a cut
  on the ellipse's own coordinate was four times as thick at its ends), dashes running round.
  Its back half is behind the orb, its front half over it.
- Shock rings: thin circles rolling out from the rim, behind the orb.
- Stars: fixed, faint, twinkling.

## What moves it

Beat first (the user's rule): a kick or onset swells the orb, flares the rim, shoves the spin
and throws a shock ring. Then the spectrum bulges the rim (low at the bottom, high at the top,
the same on both sides), the bass widens and lights the ring, the level speeds the spin. Every
level eases (fast up, slow down); the spin is an angle carried frame to frame. With no music it
turns slowly: never a still picture (`tests/test_audit.py` SELF_ANIMATING).

## Speed

Everything a size decides is built once (`_grid`): coordinates, the rim band per point, the
ring's coordinates and gradient, the stars, the box the orb can reach. The sphere is worked out
in that box only. 190x50: about 4.5 ms (it was 9 before the box and the precomputing).

## Desktop only

In `DESKTOP_ONLY` until the user has judged it (prototypes skip Android).
