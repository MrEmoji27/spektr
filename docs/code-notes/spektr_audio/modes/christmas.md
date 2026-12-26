# `spektr_audio/modes/christmas.py`

Notes for Christmas Tree (see [the index](../../README.md)). Made 2026-12-09: a scenic mode like
Higanbana, a giant, highly detailed tree that lights up with the music the way
Lanterns does.

## The plan

Higanbana's shape: build once, then only light. Lanterns' ear: `lanterns._hear` for the melody
note, its strength and how full the chord is. `conductor.conduct` for the beat, the downbeat, the
drop and how hard the song is going.

## The geometry (`build`)

One `_Geo` a size. Model space in column dots: x right, y up from the snow, z toward us. `proj`
tilts it 8 degrees (seen from a little above) and puts it on the screen; flat things (star,
presents, snow, trunk) go through `flat`. Everything ends as one of four parts:

- segments (two ends, kind, light weight at each end, path, birth, owner),
- discs (bulbs, beads, a bauble's highlight and dots, the presents' polka dots),
- balls (a bauble's shaded body),
- specks (sky stars, the snow's sparkle), a speck block each.

Each part has a kind (sky, snow, trunk, tree, beads, wire, bauble, bulb, star, gift: back to
front), a weight (how bright it is when lit), a path (0 the snow, 1 the star: where the beat's wave
is) and a birth (0..1: when it comes in as the tree is lit from the star down).

- `_foliage`: 28 whorls; branch count grows with the cone's radius there; the back half (cos of
  the azimuth under -0.25) is not built. A bough droops (the top ones reach up: `lift`), wavers
  a little, three twigs a side. Needles every `gap` (GAP of the height, at least MIN_GAP dots: drawn
  small the tree went solid) along the outer three quarters: two swept out and down, a fringe under
  every other one. A tree under TWIGS_FROM dots has no twigs. A leader up to the star.
- `_lights`: a spiral, 6 turns, swagging between 7 points a turn; a bulb every BULB_GAP of arc,
  only the near side kept. Bulb `i` (counting the hidden ones) has note `i * 7 % 12`: round the
  circle of fifths, so a chord's notes hang side by side.
- `_beads`: the same spiral, 4.2 turns, deeper swags, a bead every 0.0105 of the height.
- `_baubles`: 26, placed by height bands, never on a bulb or another bauble.
- `_star`: two outlines, facets to the centre, the left half of each point hatched.
- `_gifts`: five boxes, the side toward the middle shown, wrapping, ribbon, bow.
- `_trunk` (from the snow up through the boughs to the leader's foot, `TRUNK_TOP`; half width `_trunk_hw`), `_bare` (needles and twigs over the trunk left out, thinning at its edges; spines kept, own random draws), `_ground` (edge + sparkle), `_sky` (stars, hidden behind the tree's outline).

Covers: what hides what. Discs, triangles, quads, and "under" (below the snow's edge only the
snow and the presents show). A dot of a lower kind under a cover of a higher kind is not drawn.

## The terminal (`_dots`, `_draw`, `_paint`)

`_dots` samples every part into dots (segments every STEP dots), drops what is covered, keeps one
dot a place (the front-most kind; a grid, written kind by kind, no sort of millions), then empties
a bulb's colour cells of everything behind the bulb: a cell takes one colour, and a lit bulb
coloured the needles in its cells too, so it read as a square. Sorted front-most last.

`_draw` (15 times a second while it grows, then never): the dots born so far, and each cell's
front-most dot gives the cell its kind, weight, path, bulb, twinkle. Groups: body, bulb, star, sky.

`_paint` each frame: a cell's light from its group (`_base` + `_wave` for the body, the bulb's
level, the star's, a sky star's twinkle). Then the dynamic dots: bulbs' and the star's glow
(`_glows`: every dot a glow can light, with the light it needs, thinned by the grain once, so a
frame only compares), the star's rays (as long as its flare), the snow. Colour `ramp(LO + (1-LO)
q)`, LO 0.2: the ember stays a colour on true black.

## The light (`_tick`)

- Growing: GROW_S 6 s. Away over 1.5 s and back: lit again from the star.
- A note (new, or the same one on a new onset after RELIGHT_S) sets its class's flash to 0.65-1;
  flashes fade over BULB_S.
- Bulb level: BULB_DARK + idle (music on: 0.2 + chord + loudness) + twinkle + 0.85 flash + half
  the wave. A glow only above GLOW_FROM, so the idle string does not bloom.
- Beat: a wave (size by the conductor's intensity), 0.6 s from the snow to the star; on arrival
  the star flares, a downbeat's fully, others at 0.6. A drop: every bulb and the star.
- Silence over HUSH_S: the night goes out (bulbs to bare glass, sky stars off), NIGHT_OUT_S.

## On the GPU (`christmas_tree_gpu`)

The points path, id 44, `GPU_FINE` 4. `_gpu_scene` builds the same parts at the design size and
drops the covered ones by their middle. Per frame, the grown parts lit by `_light` (the same
light as the cells): segments as lines, discs as `100 + r` points (solid), balls as `200 + r`
(shaded from the upper left in the shader), bulbs' and star's glows as `10 + r` (dithered by a
hash in the shader, thinning to the rim: a smooth glow floors at the table's first colour and
showed as a disc), the rays as lines, the snow as discs. 18k lines and 2.9k points at the
tablet's size, about 480 KB a frame, 2.2 ms of Python on the desktop. Not yet measured on the
tablet.

## Numbers (desktop, 2026-12-09)

Build at fine (190x50, 8x16 dots a cell): geometry 41 ms, dots 68 ms, glows 15 ms. At double
(braille 2x4): 32 + 16 + 8 ms. A frame, grown: 0.5 ms at braille, 4.2 ms at fine; 4.6 ms while it
grows (redrawn 15 times a second).

## Tests

`tests/test_christmas_tree.py`: grows star first; a note lights only its bulbs; a beat flares the
star; silence puts bulbs and stars out; back after a while it grows again; the GPU's lines and
discs cover 90% of the terminal's tree dots; Android knows it; a frame at fine is cheap.

## The trunk up the middle (2026-12-09)

The tree did not show in the centre. The trunk only ran from the snow to under the
lowest boughs, and the middle present stood on its foot. Now it runs up to the leader, flared at
the snow and thin at the top, two bark lines all the way and four low down. The needles and twigs
over it are left out where they are made (`_bare`): all of them on it, fewer out to 1.5 of its
half width. The spines stay, so the boughs grow out of it. Same for the GPU, which takes the same
segments. The presents moved apart (-0.345, -0.2, -0.11 | 0.13, 0.265 of the tree's height) so the
foot stands in the snow between them. `_bare` has its own generator: the baubles and the rest keep
the places they had.

## Its own colours (2026-12-10)

Green for the branches, red for the bulbs, gold for the star, presents in different
colours, a theme only this mode has. A theme is one ramp, and a mode only says how bright a cell
is, so the tree brings its own paint table: `PAINT_COLOURS`, ten groups of `PAINT_LEVELS` (17)
steps, dark to full to a little pale (`PAINT_PALE`: the reds barely, or a lit bulb reads pink).

Every part carries a tint, the last column of the segment, disc, ball and speck arrays: `_Geo.tint`
when the builder sets one (each bauble `BAUBLE_TINTS`, its cap silver; each present `GIFT_TINTS`),
else its kind's (`KIND_TINT`). `_dots` and `_draw` carry it to each cell (the front-most dot's).
`_paint(..., tints=True)` also gives each cell's tint for the frame: where a glow, ray or flake
lights a cell more than its own dot, the tint is that light's (a bulb's glow red, the star's gold,
snow white). With `ctx.paint == "christmas"` the mode returns `tint * PAINT_LEVELS + level`; the
widget paints those with `xmas_palette` (ui/widget.py). Without it, the old ramp as before.

On the GPU (`christmas_tree_gpu` with `ctx.paint`): every light goes as `_gpu_tint`, `tint *
GPU_TINT_STRIDE + light`, and float 7 of the frame is 1. PointsGpu's point and line shaders split
it again and write `level * 10 + tint` into their R8 picture; GL_MAX keeps the brightest step, the
higher tint on a tie. OUT_FS turns that into `tint * 17 + level`, and GridRenderer paints the frame
with the tree's table (`EngineManager.treePalette`, from the bridge's `tree_hexes`). No rainbow
turn on those frames. The bridge's `set_tree_colours` is the desktop's `christmas_colours`.

## The backdrop, and dark without music (2026-12-10)

The background read as Space and Snow pasted behind the tree; and the tree should not
light up with no music (terminal only: the app shows a preview before capture).

- Nothing behind the tree but the night: no stars (kind SKY is unused now; its tint still colours
  the shooting star's tail). A far hill with firs was tried and removed.
- `_ground`: the bank stippled by the blue-noise rank mask (even, not random static): dense at the
  crest (`exp(-7 d)`), thicker near the tree.
- `_spend`: the draws the old sky and ground took from the tree's rng, still taken, so the boughs and
  baubles stay put (checked equal at three sizes).
- `_snow`: three depths (`SNOW_SHARE/SPEED/SWAY/LIGHT`); a near flake is a 2-block square, on the
  GPU a bigger disc. Its third column is the depth now.
- `_meteor_tick` (from `_tick`): a drop or a strong downbeat, none flying, `METEOR_GAP_S` since the
  last: a shooting star from near the top, beside the star, down and away to one side. `_meteor`
  places it; the terminal draws it only over the sky (not over tree dots), head end two dots thick.
- Terminal: `_draw` once at p 1 (the whole tree); `_paint` lights a part only once it is born
  (`born <= p`) and scales the tree, bulbs (their unlit-glass floor too) and star by `night`;
  the ground keeps `_base`. `_tick(wait=True)` grows `p` only while music plays; a silent start
  begins hushed. The GPU path is as it was (ember in silence).
- `paint_table` starts darker (0.07 linear) so the unlit tree reads unlit.
- The string of lights starts at phase -pi/2 - 0.06: the left edge, just coming round to the front.
  Begun at 0.6 it started mid-front at the narrow top: a stub of two bulbs, then behind the tree.

## `in_theme`

The tree's own numbers (`tint * PAINT_LEVELS + level`, 170 of them) mean nothing in a theme's table of 64. A change to
another mode is painted with the theme, so the tree goes into it through `in_theme`: the tint is dropped, the level
becomes the theme's colour for the same light, as the tree is drawn without `ctx.paint`.
