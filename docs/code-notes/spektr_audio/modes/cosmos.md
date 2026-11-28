# `spektr_audio/modes/cosmos.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Cosmology modes — the sky, and things crossing it.

The first of a family, and they share a *scale* rather than a look: the
picture is mostly empty and mostly still, and the music arrives as events in
it rather than as a level being redrawn. That is a different bargain from the
rest of the app, where something is moving in every cell of every frame, and
it is why these get their own file. A mode that is 98% dark has to earn its
reactivity from timing instead of from area, so the onset detector is the mode
here rather than a garnish on it.

Everything draws into the braille dot grid. A terminal cell is twice as tall
as it is wide and braille puts four dot rows and two dot columns in it, so a
dot is square: a streak at 45 degrees is 45 degrees on screen, and none of the
geometry below wants an aspect correction. Modes elsewhere in this codebase
have halved a vertical velocity believing otherwise and been wrong twice over
— see the note in ``particles.fireworks``.

*Line 28, above `_STAR_DENSITY = 1.0 / 260.0`:*

Fixed stars per dot cell. Sparse on purpose: a sky is mostly nothing, and
past a certain density the eye stops reading stars and starts reading haze.

*Line 32, above `_METEOR_CAP = 26`:*

Meteors in flight at once. A shower is not a barrage — more than a handful
on screen stops reading as "something rare just happened", which is the
only thing a shooting star has to say. Sized so a full beat cluster plus
the ambient strays fit without evicting anybody mid-flight.

*Line 38, above `_METEOR_HARD = 0.70`:*

Onset strengths that throw something. At or above ``_METEOR_HARD`` a hit
always breaks a cluster loose; between the two it may throw one meteor;
below ``_METEOR_MEDIUM`` — the hats, the ghost notes — it throws nothing.

## `_sky_colour`

Cell colours for a sky field, where the field value means *brightness*.

Every mode here encodes faint and bright as a number — a dim star, a
fading trail, the galactic band against a shell or a meteor head — and
the ramp does not: it is a hue gradient, and on gruvbox its low end is the
most visible colour it has. Run through ``ctx.ramp``, the faint things came
out as loud as the events, and on screen the band was a yellow slab and a
star-trail exposure a wall. ``contrast_ramp`` measures the ramp against the
theme's background instead, so 0 lands on the quietest visible colour and
1 on the loudest, on every theme.

## `_star_twinkle`

Advance the family's shared scintillation model, return the per-star gain.

Twinkle is atmospheric, so it is slow and shallow and never switches a
star off. Updates land in short, irregular bursts rather than with a
private sine wave per star: most stars stay at their magnitude, and only
a small random subset gets a brief lift. The rate rides ``ctx.drive`` a
little, so percussive passages shimmer without turning the sky into
static. Every sky mode in this file shares it, so they all scintillate
the same way — one idea, stated once.

*Line 73, above `st["tw"] += (1.0 - st["tw"]) * 0.48`:*

Ease old flashes back to normal, then start a few new ones. The
seeded generator keeps this deterministic while still reading as
irregular scintillation instead of a synchronized animation.

## `_sky_lift`

How bright the whole sky sits this frame, 0..1.

Two terms, both bounded before they are summed: how loud the track is,
and a small beat-locked swell on top. The swell is what keeps a sky
answering between events — the family's whole bargain is sparse events,
so the bed it does show has to breathe with the music rather than sit at
one level until something crosses it. ``pulse`` is 0.0 whenever no tempo
is established, so silence and unknown tempo both stay still.

## `_edge_entry`

Where a meteor enters the display, given a direction of travel.

``(ca, sa)`` is the unit direction the meteor moves in. Walking backward
from the radiant ``(rx, ry)`` along ``(-ca, -sa)`` until the boundary is
crossed gives the edge point the meteor enters from: spawn it there and it
crosses the whole screen instead of blinking into existence mid-sky. This
is what keeps a shooting star a *crossing*, never a sudden dot in the
middle of the frame. Vectorised over ``ca``/``sa``; ``rx``/``ry`` are the
shared radiant.

## `_blur_merge`

Smear the accumulated field toward its neighbours, in place.

Motion blur for a spinning sky: blend each dot toward its four
neighbours so bright trails lighten, widen and flow into one another.
``amount`` is 0..1; at 0 the field is left exactly as it is (a slow sky
stays a pin-sharp set of arcs), and at 1 it becomes the local average.
Done with strided slices rather than a convolution so it stays a handful
of vectorised adds on the dot grid. Writes back into ``acc`` (the field
is the long-lived exposure), so the smear accumulates from frame to frame.

The quarter is not a taste knob and must not be nudged: the field is
fed back into itself every frame, so the kernel has to conserve energy
exactly. Each of the four neighbours carries ``amount / 4`` and the
centre keeps ``1 - amount``, which sums to one. Give the neighbours a
half each and the weights sum to ``1 + amount`` — a compounding gain
that outruns the exposure's own fade, and a single lit dot floods the
whole screen to full white inside ten seconds with no stars stamped
at all.

*Line 143, above `s[:, 1:] += acc[:, :-1] * w`:*

horizontal smear

*Line 146, above `s[1:, :] += acc[:-1, :] * w`:*

vertical smear

## `_sky`

*Line 157, above `"sy": rng.integers(0, dr, n),`:*

Fixed stars. The positions never change: a sky that reshuffles
itself is a sky nobody believes, and ``Dune``'s grain texture
shimmering every frame already made that lesson expensive here.

*Line 162, above `"mag": rng.uniform(0.10, 1.0, n) ** 2.2,`:*

Magnitude, skewed dim. Squaring a uniform draw gives many faint
stars and a few bright ones, which is roughly the real distribution
and — more to the point here — spreads the picture across the ramp
instead of bunching it into two or three steps.

*Line 167, above `"tw": np.ones(n, dtype=np.float32),`:*

Scintillation is updated in short, irregular bursts rather than with
a private sine wave per star. Most stars stay at their magnitude;
only a small random subset gets a brief lift.

*Line 173, above `"my": np.full(_METEOR_CAP, -1.0),`:*

Meteors. y < 0 is the free-slot sentinel, the same convention Rain,
Snow, Bubbles, Fireworks and Ember all use.

*Line 185, above `"ay": np.zeros(_METEOR_CAP),`:*

A meteor leaves a short-lived afterimage when it burns out. These
have their own arrays so a newly spawned meteor can reuse its slot
without erasing an afterglow from another slot.

*Line 195, above `"rad": float(rng.uniform(0, 2 * math.pi)),`:*

The radiant: the point on the sky a shower appears to diverge from.
Real meteors travel parallel and only look otherwise, which is the
whole reason a shower has one. It drifts, because the sky turns.

## `shooting_star`

A sky that is mostly empty, and a beat that puts something across it.

Every other mode answers to the current level: louder is taller, brighter,
faster. This one answers to *events*. The stars do almost nothing — they
twinkle, and the whole field lifts a little when the track is loud — and
the music's job is to throw meteors, which is a thing that either happened
or did not.

So the base rate is deliberately low. There is one, because a silent
passage should not be a still image, but it is slow enough that the eye
goes on reading a streak as a beat rather than as weather. A mode built on
events is ruined by a steady supply of them.

A hard onset throws a brighter, longer, faster meteor from further out.
That is ``ctx.onset_strength`` doing the work rather than ``ctx.energy``,
because a fireball should answer to how sharp the hit was and not to how
loud the bed underneath it is — the two come apart exactly where it
matters, on a quiet track with a crisp snare. And since the rework, a
winning beat does not throw one: it breaks a *cluster* loose — 3 to 6
fragments of one body sharing a line, a parallax and a lifetime, laid
out head to tail along their path with a little sideways scatter. The
head burns brightest and the train dims behind it; they arrive together,
cross together and burn out together. The harder the hit, the more
fragments come away.

*Line 240, above `tw = _star_twinkle(st, ctx)`:*

── the fixed stars ──

*Line 245, above `st["rad"] = (st["rad"] + ctx.dt * 0.035) % (2 * math.pi)`:*

── the radiant, drifting ──

*Line 247, above `rx = dc * (0.5 + 0.42 * math.cos(st["rad"]))`:*

Kept well off-centre: a radiant in the middle of the screen throws
meteors symmetrically in every direction, which reads as an explosion
rather than as a shower.

*Line 253, above `st["acc"] += (0.06 + ctx.energy * 0.14) * ctx.dt`:*

── spawning ──
Base rate stays low and the energy term carries the loudness, but a
percussive passage that isn't necessarily loud throws more too: at
equal level a busy snare-and-hat groove should cross more sky than a
held pad, which is the difference between energy (how much) and drive
(how attacked).

*Line 263, above `beat = False`:*

Admission is still a strength-weighted draw — a beat throws something
only if it wins it, and the sky stays empty about two frames in three.
What a winning beat throws changed: not one meteor but a *cluster*,
fragments of one body breaking loose along a shared line. A single
meteor is an event; a cluster falling together is an event you tell
someone about, which is the whole register this mode lives in. The
harder the hit, the more fragments come away (3..6).
What a hit throws follows how hard it was, and a hard one always throws.
This used to be a strength-weighted coin toss for every onset, hats
included: in the live terminal a groove's kicks and snares went by with
the sky mostly empty, and whether any given hit had thrown something was
a guess. Now a hard hit (``_METEOR_HARD`` and up) always breaks a cluster
loose, a medium one throws a single meteor about half the time, and the
quiet onsets a hi-hat pattern lands several times a bar throw nothing —
they would turn a shower into weather. A short refractory keeps a flam
or a double-detected hit from throwing twice.

*Line 297, above `aim = math.atan2(dr * 0.5 - ry, dc * 0.5 - rx)`:*

Outward from the radiant, in a wedge rather than all round: a
shower seen from the ground covers part of the sky, not all of
it.
The wedge points from the radiant *into* the sky. It used to be
centred on the radiant's own drift phase, which is also what
places the radiant, so the two agreed: with the radiant on the
right of the screen the wedge pointed right, and the meteors it
threw left the grid on their first frame having never been
drawn. How badly depended on the radiant's random starting angle
and on nothing else — 85% of spawns landed on the grid for one
draw of it and 48% for another, a coin toss deciding how alive
the mode looks. Aiming at the middle of the sky costs the
picture nothing: a radiant is the point meteors diverge *from*,
so they have to travel away from it across the sky to read as
one at all.

*Line 313, above `ang = aim + rng.uniform(-0.66, 0.66, k)`:*

Tighter than it used to be (±0.9 rad read as a fan). A real
shower concentrates: most members land within about twenty
degrees of the radiant's axis, with a few strays for variety.

*Line 318, above `ex, ey = _edge_entry(rx, ry, ca, sa, dr, dc)`:*

Not from the radiant itself, and never from the middle of the
sky: a meteor enters where its line of flight crosses the edge
of the display, then crosses the whole screen. Spawning any
distance out from the radiant put a meteor on screen already
partway through its run, which reads as something appearing
mid-frame rather than as a crossing.

*Line 327, above `depth = rng.uniform(0.75, 1.35, k)`:*

One draw decides how *near* a meteor is, and speed, tail length
and brightness all follow it. They used to be three independent
rolls, which happily produced slow long bright meteors — a
combination nothing in the sky produces, and exactly the one the
eye reads as wrong. Correlated, they are parallax: near means
fast, long and bright together; far means the opposite.

*Line 334, above `speed = (0.45 + 0.55 * hard) * dc * depth`:*

Speed scales with the grid so the time to cross is the same on
any terminal, which is the same reason Ember and Rain do it.

*Line 337, above `st["mvy"][free] = sa * speed`:*

Isotropic, and this is the one place it matters most. Halving
the vertical component here — the reflex this module's docstring
warns about — does not merely flatten the trajectory: the meteor
then travels along a different line from the one it spawned on,
so it stops radiating from the radiant and the whole conceit
goes with it. Dots are square; there is nothing to correct.

*Line 349, above `bolide = (hard > 0.86) & (rng.random(k) < 0.16)`:*

A bolide is rare and reserved for the hardest hits. It is a
flare around the head, not another meteor or a denser shower.

*Line 356, on `fam = min(int(3 + round(hard * 3.0)), _METEOR_CAP)`:*

3..6 fragments

*Line 360, above `axis = math.atan2(dr * 0.5 - ry, dc * 0.5 - rx) + rng.uniform(-0.24, 0.24)`:*

One family axis inside the wedge, members within about nine
degrees of it. The first cut allowed twelve per member and the
widest legal family fanned past half a radian end to end — at
that spread the eye files them as separate meteors that
happen to share a frame, not as one thing coming apart.

*Line 368, above `depth = rng.uniform(0.75, 1.35)`:*

Fragments share one body, so they share one parallax draw:
speed, tail and brightness all hang off the same depth, with
only small per-member jitter. Independent draws produced
families whose members disagreed about how near they were,
and the group fell apart visually exactly because of it.

*Line 375, above `away = np.sort(rng.uniform(0.06, 0.40, k) * min(dr, dc))`:*

Staggered head to tail along a train that enters at the edge.
Every member's own line of flight crosses the screen boundary,
so it is anchored there; the head sits at the entry point and
each fragment behind it trails a little further off-screen
along the shared path, so the group crosses together rather
than materialising across the middle of the frame. The per-
member angle jitter above already gives the train its width.

*Line 385, above `st["my"][free] = ey + sa * trail`:*

Head-first, and just inside the boundary rather than behind it.
The train used to hang off the entry point with each fragment a
little further out of frame, so a beat landed as the head alone
and the rest arrived over the next third of a second, one at a
time — churn measured 1.07 because what the beat *did* was never
in the four frames it is measured over. Laid along the path from
the boundary inward, the whole family is on the sky when the beat
lands, which is what a shower looks like: it is the same train at
the same angles, entering where it always entered. Nothing
appears in the middle of the frame — the tail is still at the
edge, and ``trail`` is the same set of offsets it always was.

*Line 401, above `fade = np.linspace(0.72, 1.0, k) if k > 1 else np.ones(1)`:*

The train dims towards its tail: the head is the parent body
and each fragment behind it is a little poorer. ``away`` was
sorted ascending above, so train rank runs with the array —
the first cut wrote the ramp descending in slot order, which
attached the brightest value to whichever slot held the tail,
i.e. exactly backwards.

*Line 411, above `st["mage"][free] = 0.0`:*

They burn up together: one life for the family, lightly
jittered. Independent draws had fragments winking out one by
one mid-fall, which dismantles the group as surely as any
angular spread.

*Line 416, above `life = rng.uniform(0.35, 0.85)`:*

Shorter than the weather meteor's 0.45-1.1 s, and for the same
reason the train moved inside the boundary: a family that is
still crossing when the next one is thrown is a shower, not an
event. At 0.85 s the longest burn is about one bar of a
four-on-the-floor, so the sky the next beat arrives to is the
empty one the mode's own docstring asks for. Measured with the
train laid inside: 1.32 on four_on_floor and 1.48 on kick_snare,
against 1.18 and 1.27 with the original burn, and churn 0.018
against 0.023 — the sky is emptier between beats and the beat
itself is unchanged.

*Line 428, above `bolide = np.zeros(k, dtype=bool)`:*

A bolide is rare and reserved for the hardest hits — and for
the head alone. The flare is the parent body's; scattered down
the train it is confetti, not an event.

*Line 435, above `alive = st["my"] >= 0.0`:*

── flight ──

*Line 441, above `dead = alive & (`:*

Off the grid only counts as gone when the meteor is heading further
out. A cluster's trailing fragments are *placed* off-screen, behind
the entry point, so the train crosses together — and a plain bounds
test killed them on their first frame: a hard hit meant to break
three to six fragments loose put two on screen.

*Line 465, above `live = np.flatnonzero(st["my"] >= 0.0)`:*

── the streaks ──

*Line 468, above `age = st["mage"][live] / np.maximum(st["mlife"][live], 1e-3)`:*

Bright on arrival and dimming as it burns up. The reverse — fading
in — reads as a light being switched on, which is not what this is.

*Line 477, above `steps = int(np.clip(st["mlen"][live].max() + 1.0, 3, 52))`:*

One sample per dot along the longest tail, plus one, so consecutive
samples land on adjacent dots. The cap used to be 26, which is under
the tail a hard onset produces — up to 46 dots — so the samples came
more than a dot apart and the streak was drawn as a dotted line:
over one dot of spacing on 80% of the frames a meteor was on screen.
A shooting star is a streak; a dashed one is a different object.

*Line 485, above `f = np.linspace(1.0, 0.0, steps)[:, None]         # furthest row first`:*

Every sample of every streak at once, rather than a pass per step.
The arrays here are tiny — at most 52 steps by a handful of live
meteors — so a stepped loop spends its time in numpy's per-call
overhead and nothing else, and doubling the step count above would
otherwise have cost more than the whole mode saves.

*Line 490, on `f = np.linspace(1.0, 0.0, steps)[:, None]`:*

furthest row first

*Line 496, above `w = glow * (1.0 - f) ** 2`:*

Falling away as the square is what makes the leading dot read as
the object and everything behind it as what it left. The head is
the last row, so where a streak writes over itself the head wins.

*Line 503, above `hy, hx = py[-1], px[-1]`:*

The head then gets a little more than the tail's own peak, so the
front of the streak is a point rather than wherever the gradient
happens to stop. Subtle by design — enough to aim the eye, not
enough to read as a second object riding the streak.

*Line 514, above `flare = st["mflare"][live]`:*

A hard onset occasionally makes a small flare around the head. It
stays sparse and is visually distinct from a merely long meteor.

*Line 529, above `after = np.flatnonzero(st["aage"] >= 0.0)`:*

Afterimages are dim and short, but remain aligned with the old path long
enough to read as persistence rather than a second meteor.

*Line 550, above `dots = field > 0.04`:*

Every contributor is bounded to 0..1 and every write above maxed
against what was already there, so no full-grid clip is needed.

## `(module)`

*Line 558, end of block:*

── the rest of the family ───────────────────────────────────────────────────

Three more skies, each answering a different question the first mode left
open. Shooting Star is about *motion* — something crosses. These are about
structure and accumulation: lines drawn between fixed points (Constellations),
an exposure that builds up over seconds (Star Trails), and one rare event
violent enough to own the screen for a while (Supernova). All three keep
the family bargain — mostly empty, mostly still, music as events — and all
three lean on the same shared sky: seeded stars, the scintillation model,
the lift.

*Line 569, above `_CHART_DENSITY = 1.0 / 200.0`:*

Stars per dot cell for Constellations. Denser than a bare night sky:
edges need anchors within reach of each other, or every beat ends in a
failed search instead of a line.

*Line 574, above `_EDGE_TAU = 9.0`:*

How long a drawn edge survives, seconds, and how many live at once.
The cap is sized for a busy build racing ahead of the fade, since the
whole point of the change is that music visibly outruns the sky.

*Line 580, above `_CHART_BASE = 0.12`:*

Edge-drawing rate, edges per second. The base keeps a constellation on
screen even in silence — a chain is forever being built, just slowly —
and the energy/drive terms are what make music *speed it up*: a loud,
percussive passage draws several times as fast. An onset drops an extra
edge on top the moment it lands, which is the hard-hit burst.

*Line 587, above `_CHART_ONSET = 1`:*

Whole edges dropped the moment an onset lands, on top of the accumulator:
one for a medium hit, two for a hard one. Beats are what draw a figure; the
accumulator is only the slow hand that keeps a quiet sky from being bare.

*Line 593, above `_CHART_FIGURE_EDGES = 6`:*

A figure is a handful of stars, not a wire: it grows to at most this many
edges, only ever to one of the ``_CHART_NEAREST`` nearest stars it has not
already used, and then the next figure starts somewhere else. Before these
rules a chain hopped anywhere inside a 48-dot reach and revisited its own
stars freely; on screen it tangled into knots and long crossing wires, and
at the cap it stayed a knot for the whole fade.

*Line 602, above `_CHART_RAMP = 0.8`:*

Seconds over which the first edge of a new figure fades in, so the
handoff from one constellation to the next is a dissolve rather than a
line popping into a far corner of the sky at full brightness.

## `_chart`

*Line 617, above `"edges": [],`:*

Edges as [x0, y0, x1, y1, born, strength, ramp]; oldest trimmed
past the cap, dead ones dropped by age. ``ramp`` marks the first
edge of a new figure so it can fade in. A list because it holds a
few dozen tiny rows, and array bookkeeping would outgrow the data.

*Line 622, above `"tail": int(rng.integers(0, n)),`:*

Index of the star the next edge grows from. A constellation is a
*chain* — each beat extends the last figure — not independent
pairs flashing at random across the sky. Seeded at creation so
the very first accumulated mark draws a line immediately rather
than spending its turn choosing a starting star.

*Line 628, above `"acc": 0.0,`:*

Fraction of an edge to draw per second, accumulated across frames
so a base rate can lay edges without waiting for an onset.

*Line 631, above `"fresh": True,`:*

True when the next edge starts a brand-new figure, so it fades in.

*Line 633, above `"used": set(),`:*

Stars already used by the figure being drawn, and how many edges
it has, so a figure never doubles back through itself.

## `constellations`

The music as a surveyor of the sky.

A chain of lines grows between fixed stars, one edge at a time, always
in progress — there is always a constellation on screen, whether or not
anything plays. Music is the *speed*: energy and drive multiply how fast
the surveyor draws, so a quiet passage builds a figure slowly and a loud
percussive one races through it. A landed onset adds a burst of edges on
the beat. The figures fade over about nine seconds, so a long silence
still dissolves back toward a sparse skeleton, but never to a bare sky.
When a chain runs out of neighbours it restarts elsewhere, and the first
edge of the new figure eases in — the subtle handoff between
constellations rather than a line popping into a far corner.

Onset strength sets how bright the new line burns in, on top of a floor
that keeps the always-on figure readable. A figure that runs out of
neighbours restarts rather than drawing one long jump, because a line
across half the sky reads as an artifact, not a figure.

*Line 673, above `rate = (_CHART_BASE + _CHART_ENERGY * ctx.energy) * ctx.dt`:*

── growth ──
Drawn from a continuous accumulator, not only on onset. A base rate
keeps a figure building even in silence (so the sky is never bare), and
energy and drive multiply it — that is what makes music speed the
surveyor up. A landed onset drops an extra edge straight away, a hard
burst on top of an already-fast groove. The chain rules are unchanged:
every edge extends the last, and a figure that runs out of neighbours
restarts elsewhere.

*Line 701, above `cand = cand[np.argsort(d2[cand])[:_CHART_NEAREST]]`:*

The nearest few, not anything in reach: nearest-neighbour
steps keep a figure compact and stop it crossing itself.

*Line 705, above `s = max(0.55, float(np.clip(ctx.onset_strength, 0.0, 1.0)))`:*

Strength is the onset's own, but never below a floor: a
figure drawn by the quiet accumulator still has to read.

*Line 717, above `live = st["edges"]`:*

The figure is finished, or cannot grow: start the next one at a
star away from everything still on screen, so figures sit apart
instead of knotting into each other.

*Line 732, above `if st["edges"]:`:*

── fade and draw ──

*Line 739, above `if ramp and age < _CHART_RAMP:`:*

The first line of a new constellation eases in rather than
appearing: the transition between figures is a dissolve. The
ramp is a per-edge flag, so only the figure's opening edge
brightens slowly, and only for its first moment on screen.

*Line 753, above `for vy, vx in ((y0, x0), (y1, x1)):`:*

The endpoints get a little more than the line, so vertices read
as stars the figure is hung on rather than places a line passes.

## `(module)`

*Line 766, above `_TRAIL_TAU = 3.2`:*

Exposure persistence, seconds — the *ceiling*, not the value used. The
accumulated buffer *is* the picture, and this tau decides how long an
arc's tail stays on the film after the star has moved on.

It also decides whether the mode reads as arcs at all: the angle a star
sweeps while its mark survives is ``omega * tau``, and when that exceeds
the gap between neighbouring stars the arcs fuse into a filled annulus —
measured, not hypothetical. A fixed tau cannot hold that line, because
omega is not fixed: the sidereal floor is 0.055 rad/s but drive, pulse,
kick and beat together carry it past 0.6 on ordinary material, which at
this tau is a 110-degree arc per star and a screen of solid white. So tau
is a ceiling that :func:`star_trails` shortens as the sky speeds up —
which is what a photographer does anyway: a faster subject wants a
shorter shutter. See ``_TRAIL_FILL``.

*Line 782, above `_TRAIL_FILL = 0.65`:*

How much of the gap between neighbouring stars an arc may fill. This is
the whole invariant: the exposure is cut short so ``omega * tau`` never
exceeds ``_TRAIL_FILL * gap``, whatever the music does. At 1.0 an arc may
reach the next star's trail and never pass it, which is exactly the line
between a sky of arcs and a filled annulus. Measured across silence,
pad, groove and loud beats at several sizes: the silent sky is unchanged,
and a driven one goes from 85% of the screen lit to 39%, still reading as
separate curves. Lower it for a sparser sky; above ~1.4 the arcs start to
touch and the picture closes up again. Held at 0.65: at 1.0 a driven sky
still covered about 40% of the cells in the live terminal and pad, groove and
drop were indistinguishable walls of arcs.

*Line 795, above `_TRAIL_SUBSTEPS = 8`:*

Most sub-steps the swept arc is sampled at in one frame. A star is stamped
along the arc it travelled this frame rather than at the single point it
ended on, because a point stamp draws a *dashed* arc the moment the star
moves more than a dot between frames — which it does at any of the lower
frame rates the app offers. The cap bounds the cost on a huge terminal
spun hard; past it the arc dashes again, but only in a corner of the
parameter space nothing reaches in practice.

*Line 804, above `_TRAIL_OMEGA = 0.055`:*

Sidereal rate plus what percussion adds, rad/s. The base is a real sky
turning — slow enough that a still track still lives — and ``drive`` is
the timelapse knob: percussive material visibly spins the heavens up.
Bumped so a beat-heavy groove reads as an actual acceleration rather than
a gentle drift.

*Line 812, above `_TRAIL_PULSE = 0.06`:*

Beat-locked and per-onset spin additions, rad/s. ``pulse`` keeps the whole
exposure shivering on the tempo between onsets; ``kick`` is the lurch from
a single hit. ``_TRAIL_BEAT`` is the per-onset spin the sky keeps building
toward — each beat nudges it up, it coasts back down.

*Line 819, above `_TRAIL_BLUR_BASE = 0.0        # the sidereal floor's own blur, per second`:*

Motion blur, as a rate *per second*, scaled by how fast the sky is
turning. This is what makes a fast spin read as speed rather than as a
crisp ring: the accumulated field is smeared toward its neighbours, so
trails lighten, widen and merge into a smooth glow, and because the ramp
is a function of brightness, a softened field reads as *blended* colours
instead of separate hard arcs. Near zero on a slow sky, so a still night
stays pin-sharp.

Per second, not per frame, and the distinction is the whole point. The
smear is fed back into the exposure every frame, so a per-frame amount
compounds with the frame rate: the same music rendered at 240 fps came
out twice as dense as at 24 fps, which made the picture a property of the
terminal rather than of the track. Everything else here already scales by
``ctx.dt``; this now does too.

There is no blur at the sidereal floor. There used to be 0.9 per second of
it, which over a three-second exposure diffused every arc about a dot and a
half either side; with the marks max-stamped on top, the smeared edges stayed
above the film's threshold and in the live terminal every arc was three or
four dots thick — pad, groove and drop all read as the same wall of rings,
and it was still a wall five seconds after the music stopped.

*Line 840, on `_TRAIL_BLUR_BASE = 0.0`:*

the sidereal floor's own blur, per second

*Line 841, on `_TRAIL_BLUR_GAIN = 3.5`:*

blur per second, per rad/s above the floor

*Line 843, above `_TRAIL_STAR_FROM_RADIUS = True`:*

Star count scales with the *radius* available rather than the area: what
separates arcs from each other is angular spacing, and spacing comes from
how many stars share a circle, not from how big the screen is. Roughly
one star per fifteen dots of circumference at the rim.

## `_angular_gap`

Typical angular spacing between stars that share a radius, radians.

What decides whether a long exposure reads as separate arcs is how far a
star can sweep before it runs into the trail of its neighbour — and only
a neighbour at nearly the same radius counts, because arcs a couple of
dots apart in ``r`` are separate lines on the dot grid however long they
both get. So the spacing is measured inside a shell two dots deep, and
the median is taken: the odd tight pair fusing is what a real sky does,
a fused majority is the failure. Called once per layout, so the O(n^2)
pass costs nothing on the frame path.

*Line 869, above `return float(np.median(near)) if near.size else 2 * math.pi`:*

A layout so sparse that no star shares a shell with any other cannot
fuse at all, so it gets no ceiling beyond a full turn.

## `_exposure`

*Line 876, above `px = dc * 0.5`:*

The pole sits close to centre so the rotation reads as a wheel rather
than a target. r_max is the *circumscribed* radius — the distance to the
nearest corner — so the outermost stars actually reach the edges of the
terminal and the trails sweep the whole screen instead of stopping at
an inscribed circle that leaves the corners dark.

*Line 884, above `n = int(np.clip(2 * math.pi * r_max / 10.0, 18, 420))`:*

More stars than the inscribed layout needed: the arc length a star can
sweep grows with its radius, so a bigger field wants roughly one star
per ten dots of rim circumference rather than fifteen, to keep the
separate trails from thinning into a handful of sparse curves.

*Line 892, above `"r": r,`:*

Inner radius above zero: stars huddling on the pole draw circles so
small they stack into one bright blob beside Polaris, and the pole
star stops reading as the still point everything else rounds.

*Line 897, above `"gap": _angular_gap(r, th),`:*

The spacing the exposure length is held against. Measured within a
shell rather than across the whole disc: two stars only fuse if
they share a radius, since arcs a couple of dots apart in r sweep
past each other without ever touching. Computed once here — it is
a property of the layout, and the layout only changes on resize.

*Line 903, above `"mag": rng.uniform(0.30, 1.0, n) ** 2.5,`:*

Skewed faint, harder than the other skies: a trail photo is a
handful of bright arcs over many barely-there ones, and every star
here becomes a line rather than a dot, so the dim end has to stay
near the film's threshold or the whole exposure turns to mush.

*Line 910, above `"r_max": float(r.max()),`:*

The outermost star's radius, which is the one that moves furthest
per frame and so decides how finely the sweep has to be sampled.

*Line 916, above `"tau": _TRAIL_TAU,`:*

The exposure length actually used last frame, seconds. Written
every frame by :func:`star_trails` purely so the ceiling it
enforces can be read back and checked.

*Line 920, above `"beat": 0.0,`:*

Spin accumulated over recent onsets, rad/s. Each beat nudges it up
and it decays, so a run of hits winds the sky up and a quiet passage
lets it settle back to the sidereal floor.

## `star_trails`

Astrophotography as a visualiser.

The camera shutter is the accumulator: every frame stamps where the
stars are now onto a field that fades over several seconds, so motion
leaves arcs behind it the way light burns film. Nothing here is drawn as
a shape — the streaks are simply where things have been, which is why
the picture keeps its composure however busy the music gets: more drive
means longer arcs, never more clutter. The pole sits near centre and the
star field reaches the corners, so the trails fill the whole screen.

The spin has several parts. A sidereal floor, so the sky turns whether or
not anything plays (a frozen night sky is a poster); ``ctx.drive`` as
the timelapse term; a beat-locked pulse shiver on the tempo; a kick per
onset; and a ``beat`` term that builds while the hits keep coming, so a
busiest stretch genuinely winds the sky up and a quiet one lets it coast
back. One star does not move: the pole sits still while everything wheels
round it, and is the anchor that makes the rotation read as rotation.

As the sky spins faster it blurs: the accumulated exposure is smeared
toward its neighbours in proportion to how fast it is turning, so a fast
arc softens and merges into a smooth glow — and because the ramp is a
function of brightness, the softened field reads as *blended* colours
flowing together rather than as separate hard streaks. A slow sky turns
the blur off entirely, so it stays a pin-sharp set of arcs.

*Line 966, above `st["beat"] = min(0.5, st["beat"] + _TRAIL_BEAT * (0.5 + ctx.drive))`:*

Each hit adds a little to the standing spin, so a run of beats
winds the sky up rather than each one being a transient.

*Line 975, on `dth = omega * ctx.dt`:*

the sky turns; direction is taste

*Line 978, above `blur = min(1.0, (_TRAIL_BLUR_BASE + _TRAIL_BLUR_GAIN`:*

Blur scales with how far the spin has left the sidereal floor: a still
sky stays sharp, a fast one smears. Applied to the accumulated field so
the exposure itself softens and the colours merge. The rate is per
second and ``dt`` turns it into this frame's share, so the amount of
smear an arc collects over its life is the same at 24 fps and at 240.

*Line 986, above `tau = min(_TRAIL_TAU, _TRAIL_FILL * st["gap"] / max(omega, 1e-6))`:*

The exposure is cut short in proportion to the spin, so the arc a star
sweeps before its mark fades stays just inside the gap to its
neighbour however fast the sky turns. Without this the mode has no
ceiling at all: omega rides past 0.6 rad/s on ordinary percussive
material, every star draws a 110-degree arc, and the exposure fuses
into the filled annulus the whole design exists to avoid.

*Line 993, on `st["tau"] = tau`:*

kept so the ceiling is observable

*Line 995, above `np.clip(acc, 0.0, 1.0, out=acc)`:*

The smear averages neighbours, so a bright dot can momentarily read
above 1.0; clip it so the ramp always gets a well-defined 0..1 norm and
no NaN/inf survives into the colour lookup.

*Line 1001, above `nsub = int(np.clip(math.ceil(dth * st["r_max"]), 1, _TRAIL_SUBSTEPS))`:*

Stamp the arc the star swept this frame, not the point it stopped on.
A single point per frame is only continuous while a star moves less
than a dot between frames; at 24 fps the rim stars move two or three,
and the exposure records a dotted line instead of a trail. Sampling
the sweep finely enough that consecutive marks touch makes the picture
a property of the music rather than of the frame rate — at 24 fps the
sky was a third emptier than the same passage at 240.

*Line 1009, above `steps = 1.0 - np.arange(nsub, dtype=np.float32) / nsub`:*

Each frame covers its own sweep down to, but not including, where the
next frame starts, so the marks tile the arc without doubling up.

*Line 1022, above `np.maximum.at(acc, (py[ok], px[ok]), np.clip(val[ok], 0.0, 1.0))`:*

``maximum.at`` rather than ``acc[sel] = maximum(...)``: the sweep
puts several marks on one dot routinely, and plain fancy-index
assignment resolves a repeated index by last-write-wins, so a
bright star could be overwritten by a faint one landing after it.

*Line 1028, above `pole_val = 0.75 + 0.25 * lift`:*

Polaris. Not subject to the fade: it is stamped onto the picture, not
exposed onto it, and its stillness is the reference everything else
moves against.

*Line 1033, above `dots = acc > 0.07`:*

A slightly higher film threshold than the other skies: every star here
becomes a line, so the faintest tails are what turn a set of arcs into
haze, and they are the first thing to let go.

## `(module)`

*Line 1046, above `_NOVA_DENSITY = 1.0 / 300.0`:*

Stars per dot cell behind Supernova. Sparse even by this file's standards:
the flash needs darkness to be violent, and the band below exists to give
the quiet stretches some depth without competing with it.

*Line 1051, above `_NOVA_FLASH_S = 0.30`:*

Flash duration, shell lifetime, and remnant decay. The shell is the show
(~5.5 s); the core it leaves behind glows on for about twice that,
which is what makes the sky remember the event after it has passed.

*Line 1058, above `_NOVA_STRENGTH = 0.66`:*

A nova fires on a hard onset — but only sometimes, and only when the sky
is clear. Rarity is the entire effect: a supernova every bar is fireworks.
The threshold and draw are tuned so the hardest hits land a catastrophe
noticeably more often than the bare floor, without becoming predictable.

## `_night`

*Line 1069, above `ang = rng.uniform(0.0, math.pi)`:*

The band: a galactic plane through the field, dimmest thing in the
picture by design. It exists so the mode has structure before anything
happens and depth behind the shell when it does — pure black makes the
wait read as a broken mode rather than a held breath. Static on
purpose: it is geography, not weather. Two measured guards keep it a
suggestion rather than a wall: the falloff stays narrow (an earlier
sigma ate half the screen), and roughly half its dots are dropped to
grain — a solid stripe of lit braille reads as fog, not as sky.

*Line 1083, above `grain = noise((dr, dc), 556) < 0.18`:*

Grain keeps under a fifth of the band's dots, over a narrower band. At
a half the band lit a quarter of every cell on screen, and in the live
terminal it was a slab across the sky rather than a suggestion of one.
Colour alone cannot push it back: on a theme like gruvbox even the
quietest colour on the ramp stands well clear of the background, so the
band has to recede by carrying less ink.

*Line 1099, above `"next": float(rng.uniform(25.0, 40.0)),`:*

The first idle event is a long way off. It used to be four to eight
seconds, so the mode's first catastrophe landed on its own clock —
in the middle of a pad, or of silence — before any hit had asked
for one, which is exactly the thing the mode exists not to do.

## `supernova`

One event, and everything else waits.

This is the family bargain taken to its limit. Shooting Star spends its
budget on frequent small motions; Supernova spends all of it on a single
occurrence — a hard hit tears a hole in the sky, a shell expands across
it for five-odd seconds, and the core it leaves glows for several more
while the field drifts back to sleep.

Two guards keep it rare enough to mean something. Strength: only hits
the detector scores above ``_NOVA_STRENGTH`` may fire one, and even then
only win a draw. Concurrency: one event at a time — a second blast
during the first shell would halve both, and the mode says nothing the
rest of the time anyway. The idle clock that also fires one is a long
fallback — tens of seconds — so a catastrophe answers a hit, not a timer.
Between events the sky is not idle filler:
variable stars twinkle on their own clock, and a faint galactic band
gives the shell somewhere to expand across.

The shell is ragged through stable per-event noise, so it reads as
ejecta ploughing through uneven medium rather than a clean ring from a
circle renderer — geometry supplies the circle, texture supplies the
object.

*Line 1146, above `ev = st["ev"]`:*

── scheduling ──

*Line 1160, above `"s": max(hard, 0.55 + 0.25 * float(st["rng"].random())),`:*

Idle-scheduled events still carry real weight: a nova that
fires in a quiet passage at the bare floor would read as a
smudge, and the mode's whole promise is catastrophe.

*Line 1167, above `"gate": noise((dr, dc), int(ctx.t * 1000.0) & 0xFFFF) < 0.72,`:*

Stable per event, so the shell's ragged holes travel with
the ring instead of boiling frame to frame — built once
here rather than per frame, which measured as most of the
mode's cost.

*Line 1174, above `st["next"] = ctx.t + st["rng"].uniform(25.0, 45.0) \`:*

A busy passage invites the next event sooner: drive (attack)
shortens the idle, and a tempo-locked pulse does too, so a
groove that keeps landing beats fires more often than a held
drone without ever coming close to a fixed bar. Floor kept at
0.20 so even the busiest stretch stays a wait, not a metronome.

*Line 1182, above `if ev is not None:`:*

── the event ──

*Line 1190, above `f = max(0.0, 1.0 - age / _NOVA_FLASH_S) if age < _NOVA_FLASH_S else 0.0`:*

Flash: a core too bright to look at, with diffraction spikes
along both axes — the one place the mode allows itself theatre.

*Line 1201, above `np.minimum(field + 0.10 * f, 1.0, out=field)`:*

The whole sky catches the light for a blink, held at one.

*Line 1204, above `if age < _NOVA_SHELL_S:`:*

Shell: expanding, thinning, ragged.

*Line 1214, above `glow = 0.9 * math.exp(-age / 6.0) * s`:*

Remnant: the core cools for three times the shell's life.

## Star Trails, a disc of rings (2026-11-07, fifth cut)

Set aside the same day: the user preferred the longer-trails exposure below; the code is that one again.

The packed sky (below) was "too big and not in sync; think of it as a bunch of rings together, with
a trail". In a real exposure every star turns at the same rate for the same time, so every arc spans
the same angle: that is the order the packed cut lacked (each arc had its own length and its band
stretched it). Now:

- a disc inside the screen: rings from 2 dots out to `_TRAIL_DISC` (0.96) of the room, every
  `_TRAIL_SPACING` (3) dots; 2 dots made the near-whole rings at the top and bottom fuse into
  scanlines;
- `_TRAIL_PER_RING` (2) stars on each ring (1 under 6 dots), so every ring shows the same share of
  arc to gap; one per 80 dots of ring closed the outer rings into full circles;
- one angle for every arc, `st["arc"]`, easing from `_TRAIL_QUIET_ARC` (1.0 rad) to
  `_TRAIL_LOUD_ARC` (2.0) with loudness; the beat flares every head at once;
- solid near the star, thinning toward the tail; colour by radius, as the packed cut.

At 120x36: quiet 3.5% of dots, 13% of cells; loud 7%, 25%; 0.5 ms a frame.

## Star Trails, a packed sky (2026-11-07, later)

The user, after a star-trail timelapse: the whole sky covered with trails, no space between, the
colours forming one spectrum; slow and gentle at idle. The exposure design (an accumulation
buffer fading with tau) could not: a trail was only as long as omega * tau, so a slow sky never
filled, and the old tests capped exactly what was now wanted. Rewritten (`_rings`):

- rings every `_TRAIL_SPACING` (1.3) dots from the pole past the corners; on each ring one star per
  `_TRAIL_ARC_GAP` (56) dots of circumference, evenly spaced, random phase per ring;
- every frame each star draws its arc behind it: length = its share of the ring x `len` (0.75-1,
  per star) x fill, fill easing from `_TRAIL_QUIET_FILL` (0.55) to `_TRAIL_LOUD_FILL` (0.95) with
  loudness, each ring's own band stretching it (`_TRAIL_BAND`);
- an arc is solid for its front part and thins out (fixed noise, `_TRAIL_SOLID`) toward the tail:
  braille has no brightness, so the fade is density;
- colour = the ring's radius on the contrast ramp: one spectrum, pole to edge; quiet, only up to
  `_TRAIL_QUIET_HUE` (0.4) of it;
- spin as before, slow at rest (`_TRAIL_OMEGA` 0.055 rad/s), the kick capped at 0.10.

Measured at 120x36: quiet 22% of dots, 64% of cells; loud 50% of dots, 96% of cells; 1.5-3 ms a
frame. The blur and the exposure are gone (`_blur_merge`, `_angular_gap`, `_exposure`).

## Shooting Star, trails and clusters (2026-11-07)

The user: meteors "blaze past"; wanted the anime look, a fast head leaving a visible trail that
fades slowly toward where it went, a bunch of small ones following as a cluster, a gentle one on
lo-fi, one now and then at idle. Each meteor is a dict with its own `trail` (where the head has
been, with times); every point fades on the meteor's own `fade` time (0.2-0.3 s; a fragment's
0.6 of its lead's), so the old end goes first and the trail outlives the head. The fade shows as
thinning (fixed noise below `_SHOOT_SOLID`); the newest stretch behind a lead is two dots wide.

What asks: `_ask` = 0.55 hit + 0.25 loudness + 0.20 drive. Cluster (lead and 3-8 fragments) at
`_SHOOT_CLUSTER` (0.66) and up, at most every 1.8 s; single (one or two fragments) from 0.48,
every 0.7 s; gentle from 0.30, every 3.5 s; an onset under 0.5 (hats) never more than gentle.
Silence: a gentle one every 8-12 s. Simulated: a minute of silence 5; 30 s of lo-fi 8 gentle; 30 s
of a drop 16 clusters and 16 singles.

## Two skies: Shooting Star, calm, and Static Shooting Star, the scene (2026-11-15)

First cut the same day turned Shooting Star itself into a scene. Wrong reading. The user: the
trouble was that the meteors were too fast and too often; it should move at a scene's pace, not
become one. And the scene was good, so keep it under its own name.

So `_shoot(ctx, key, scene)` draws both. `_sky(dr, dc, scene)` picks the numbers.

**Shooting Star** (cosmos): `_CALM_KINDS`, `_CALM_GAPS_S`, `_CALM_IDLE_S`. About half the speed,
twice the head life (a meteor still crosses), trail fade 0.45-0.55 s against 0.2-0.3, waits of
6 s gentle, 2.5 s single, 5 s cluster against 3.5, 0.7 and 1.8, silence one every 16-24 s against
8-12. No ridge, no melody. The rules of who asks for what are unchanged.

**Static Shooting Star** (lofi, after Lighthouse): the fast numbers, plus the scene below. It
listens the way Lanterns and Lighthouse do, through the same `_hear` (lanterns.py).

- Melody note: one meteor (`note` kind: slow, no fragments), at most every `_SHOOT_NOTE_GAP_S`
  (0.9 s). Pitch is height. `_throw(..., pitch=)` aims the meteor through a point that high in
  the sky: a high note crosses high, a low one skims the ridge. A note also resets the gentle
  timer, so soft hits do not pile on top of a melody.
- Chord: a glow behind the ridge, dithered with the fixed grain, thinning upward.
- Beat: when the bar is sure, each beat swells the glow and lifts the stars; the downbeat most.
- Ridge: hills along the bottom (`_SHOOT_RIDGE`, 0.86 of the height), built once per size in
  `_sky`. Stars behind it are dropped. Meteors go down behind it. One faint line marks its top.

Silence is as before, plus the ridge line. Cost 0.45 ms at 110x30, 3.1 ms at 380x96.
Tests: `tests/test_cosmos_family.py`, the block for both modes.

## The rare meteor (2026-11-16)

The user: a twinkle at the end of a few shooting stars, their trail a bit brighter, "only a very
few and not all". Both modes, same code.

`_throw` rolls `_SPARK_ODDS` (0.12) for the lead. Fragments never. A winner gets `star` True and a
cut `life`, so it stops inside the sky instead of leaving it: 40 to 70% of its way across, or near
the note's point for a melody meteor. No star if the stop would be under a quarter of the diagonal
away, off the screen, or on the ridge. Measured over 20 minutes of steady hits at 190x50: 12 of 87
leads twinkled (calm), 12 of 94 (scene).

In `_shoot` a star's head does not dim as it ages (`head` 1.0), its trail values are times
`_SPARK_TRAIL` (1.35, capped at 1) and `_throw` gave it `_SPARK_FADE` (1.3) times the fade. A
brighter trail in dots means more of it is two wide and the thin old end is longer.

When the head is spent, `lit` takes the time. If it left the screen first, `star` goes False and
nothing happens. For `_SPARK_S` (1.3 s) `_twinkle` draws a four-point star at the stop: arms up to
`_SPARK_REACH` (4%) of the short side, diagonals under half that, swelling and shrinking
`_SPARK_BLINKS` (3) times inside a half-sine envelope. The meteor is kept alive until the twinkle
and the trail are both gone.

The roll comes from the sky's own rng, so the golden frames of both modes moved.

## Star Trails, longer trails (2026-11-07)

The user: longer trails, more of the screen filled. `_TRAIL_TAU` 3.2 -> 7.0 s, `_TRAIL_FILL` 0.95 ->
2.5 star gaps (arcs now run into each other along a ring), `_TRAIL_BLUR_GAIN` 3.5 -> 1.2 (with long
trails the blur smeared the outer rings into bands). Measured on the acid track at 160x45: 11% ->
28% of dots lit. Tried 3 gaps (38%, nearly whole rings) and 6 (59%, solid rings, no stars left).
The fill test now measures dots (20-40%), not cells: thin arcs light many cells for few dots.

## Star Trails, fuller and calmer (2026-11-05)

The user asked: fill more of the screen, more responsive, slower "shooting stars". Done as:

- stars: `dr * dc * _TRAIL_DENSITY` (1 per 190 dots), radius `sqrt(uniform)` so they spread evenly
  over the area, from `_TRAIL_INNER` of the way out. Was one per ten dots of the outer
  circumference, leaning inward. Arcs fill 95% of their gap (`_TRAIL_FILL`, was 65%). A driven
  sky covers 28% of the cells (test ceiling 32%).
- responsive: each ring's stars follow their own band (`_TRAIL_BANDS`, bass at the pole, treble at
  the edge), `_TRAIL_BAND` of their brightness; the beat's flare is a bit stronger.
- the "shooting stars" were the beat spinning the sky: kicks added up to 0.5 rad/s and the outer
  stars streaked. Kick, beat and drive terms cut (`_TRAIL_KICK*`, `_TRAIL_BEAT*`): the fastest
  spin at full drive went from 1.34 to under 0.45 rad/s (a test holds it).

## Static Shooting Star split for the GPU (2026-11-24)

`_shoot` is now `_shoot_advance` (hear, twinkle, throw, fly, fade; returns `now`) and
`_shoot_heat` (every dot's light). Shooting Star uses the same two. Both pictures did not move
(`tools/mode_speed.py`: 0.000%).

`static_shooting_star_gpu` hands the Android app `GPU_FLOATS` (513): a 16-float head, up to 40
meteors of 12, the colour table. No trail points cross: a meteor flies straight at one speed,
so a point `s` dots behind its head was passed `s / speed` seconds ago, and its light is
`bright * exp(-(since + s / speed) / fade)`. Twelve floats a meteor say it all: head, direction,
speed, seconds since the head was there, trail length, brightness, fade, head weight, flags, and
the head's light or how far through its twinkle.

`GridRenderer.STAR_FS` draws it. The ridge, the glow and the stars come from formulas and a hash.
`tests/test_static_shooting_star_gpu.py` runs a numpy copy of the shader with the Python grain.
The terminal inks trails by sampling between points, so its lines are a little jagged. The test
asks that a dot lit on one side has a lit dot at or next to it on the other (0.35% stray; a 1.5x
fade or a 2-dot shift gives five to thirty times that). Tablet: 60 fps, render 2.3 ms, engine
1.0 ms a frame.

## The rest of the family on the GPU (2026-11-24)

Every mode here is now split: music in `_x_advance`, picture in `_x_heat`. The terminal pictures
did not move (`tools/mode_speed.py`: 0.000% for all five).

- **Shooting Star**: `shooting_star_gpu`, the same 513 floats as Static Shooting Star with head
  slot 8 at 0; `STAR_FS` then skips the ridge, its glow and its rim (id 7, same shader).
- **Supernova**: `_nova_advance` / `_nova_heat`; `supernova_gpu`, 33 floats (sizes, time, lift,
  drive, the galaxy band's angle and width, the event: on, age, strength, centre, the seed of its
  shell's gaps). `NOVA_FS` draws band, stars and gaps from a hash (id 8).
- **Constellations**: `_chart_advance` / `_chart_heat`. Lines join real stars, so the stars are
  not a hash: `constellations_gpu_bytes` sends each star's light every frame and, once, which star
  owns each design dot (16 bits). 321 floats: up to 36 lines of eight (two whole vec4s for the shader). `CHART_FS` (id 9) draws each
  star as a round dot on its design dot and the lines as thin strokes.
- **Star Trails**: `_trails_advance` / `_trails_heat`. The picture is a long exposure, so the GPU
  keeps one (`TrailsGpu`): the stars go once as bytes (radius, angle before any turn, magnitude,
  band), then 49 floats a frame (how far the sky has turned in all and this frame, blur, fade,
  lift, flare, the 12 bands, the colours). `st["turned"]` is new: the total turn, so a star's
  place is its first angle less that. Id 10.

Tests: `tests/test_shooting_star_gpu` lives in `test_static_shooting_star_gpu.py`;
`test_supernova_gpu.py`, `test_constellations_gpu.py` (fed the real bytes) and
`test_star_trails_gpu.py` (the vertex maths against Python's star places and light).

## `constellations_gpu(ctx, thin)` (2026-11-28)

`thin` goes in head slot 4 (1 = as the terminal draws). The Android bridge passes 3 (`GPU_THIN`):
the tablet's shader draws the same chart with lines a third as thick and stars smaller. Not a
finer grid: `_chart` sets the star count by the grid's area, so a 3x grid would be another sky.
