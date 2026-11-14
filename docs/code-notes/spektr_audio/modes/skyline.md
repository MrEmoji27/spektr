# `modes/skyline.py`: Skyline

A city at night, seen from the road. The second scene for music with no words, after Lanterns
(see [the index](../../README.md)). The user plays classical, instrumentals and lofi, and
asked for another scene on 2026-11-14. The first cut was a town across water. Too close to
Lanterns. Reworked the same day on the user's word: no water, three rows of buildings, a road.

0.4.0 had a mode called Skyline: bands as buildings, at text-cell size. Dropped in 614f2c5 on
the user's call. This one shares the name and nothing else.

## What the music does

- **A melody note lights windows.** `_hear` is Lanterns' own detector (imported, not copied):
  a pitch class that rises above the bed of what has been sounding. The town is cut in twelve
  along its width. Low notes light the left, high notes the right, one class either side
  allowed (`_light`). 6 windows, up to 18 for a strong note in loud music. Only dark windows
  are picked.
- **Windows go out.** Each has its own life, 8 to 20 s (`WINDOW_S`). One in eight is on all
  night, dim (`NIGHT_OWLS`), so silence still shows a town.
- **The beat blinks the tower lamps** and shoves the traffic (`rush`), the downbeat hardest.
  The four tallest roofs you can see carry a mast. With no bar to follow the lamps blink on
  their own every 1.8 s (`IDLE_BLINK_S`). That is why the mode is in `SELF_ANIMATING`.
- **Loud music drives the traffic faster.** In silence it crawls.
- **The chord warms the sky** behind the roofs, as in Lanterns.

## How it is drawn

One float field of dots, dithered against fixed grain, like Lanterns. `_scenery` builds
everything that depends only on the size, once.

`_town` lays the buildings out in shares of the screen from a fixed seed, before any pixel
work. So the town is the same town at 190x50 and at double detail; turning pixels on does not
move the houses. A test checks the roofline.

Three rows (`LAYERS`), back to front: a far row with pinprick lights that never change, the
towers in the middle, low houses in front. The front row is low on purpose: the eye goes over
it to the towers. Each building gets a roof from `_roof`: flat, step, spire, slant, dome.

`owner` says which building owns each dot. A window behind a nearer building is dropped from
the list, so a far window never shines through a near wall.

Windows are one gather: `win_px` holds every window dot's index, `win_of` its window. A frame
writes `heat[win_px] = (win * gain)[win_of]`. No loop over windows.

**A window is a whole square until it is out.** Dither a fading window and it turns to noise.
So the frame sets the window's dots by hand (`shine > WINDOW_OUT`) after the dither. The colour
still comes from the heat, so the window dims without losing dots.

Traffic (`_traffic`): twelve cars, a head dot and a fading tail, one lane each way. Position
is kept in shares of the width. The beat's push is added as its exact integral, so 30 fps and
120 fps move the cars the same distance.

Cost: 0.5 ms at 190x50, 2.1 ms at 380x100.
