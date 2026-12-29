# `spektr_audio/audio/analysis.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Spectrum analysis, on its own clock, with cava's band distribution.

Two independent problems are solved here, and it is worth keeping them apart.

**Timing.** The old code called ``_analyse()`` from inside the frame timer, so a
2048-sample block at 48 kHz (23.4 blocks/sec) was being sampled by a 30-45 fps
render loop. A third of frames re-read a buffer they had already seen, and when
the adaptive pacer sped up, blocks were dropped outright. The result was
beat-rate aliasing — bands appearing to stall and then jump — which no amount of
easing can hide, because the target sequence itself is stepped. So the analyser
owns a thread and runs on a fixed hop, faster than any sane frame rate.

**Band distribution.** The first version spread 32 log-spaced bands over
20 Hz-20 kHz and read them from a single 2048-point FFT. At 48 kHz that is
23.4 Hz per bin, which means the bands below ~90 Hz were all reading the *same
two bins*: five of the thirty-two were exact duplicates of an earlier band and
nine were under two bins wide. The bottom quarter of the display was one number
drawn four times, which is why the bass moved as a slab. Meanwhile three bands
sat above 10 kHz, where music has almost nothing, so the right-hand end never
moved.

cava (github.com/karlstav/cava) solved this years ago, and the parts worth
taking are its band plan and its sensitivity loop:

* **two FFT sizes** — a long window for the bass, where frequency resolution
  matters and time resolution does not, and a shorter one above 100 Hz, where
  the reverse is true. At 48 kHz that is 8192 (5.9 Hz per bin) and 4096.
* **50 Hz to 10 kHz**, not 20 Hz to 20 kHz. Both ends of the wider range are
  places where music is silent and hardware is noisy.
* **strictly disjoint bin ranges** — where the exponential distribution clumps
  two bars onto one bin, the plan pushes the later bar up by one rather than
  letting them read the same data.
* **an eq tilt of f^0.85** — spectra fall off with frequency, so without a tilt
  the treble bars barely leave the floor.
* **sensitivity from overshoot, not loudness.** This is the subtle one. The old
  auto-gain normalised on frame RMS, so a kick raised the RMS, which lowered
  the gain, which shrank *the whole display on the beat* — backwards. cava never
  looks at loudness: it scales down 2% per frame while any bar is clipping and
  creeps up 0.1% per frame when none is.

What is deliberately not taken is cava's smoothing. Its gravity falloff and
integral filter are framerate-dependent by construction (``framerate_mod =
66 / framerate``), and spektr already solved that with a spring integrated in
seconds — see :mod:`spektr_audio.motion`.

*Line 58, on `N_BANDS = 32`:*

internal resolution; modes downsample for chunky looks

*Line 59, above `from . import accent as _accent  # noqa: E402`:*

Analysis stride — ~188 analyses/sec at 48 kHz.

This was 512, i.e. ~94/sec, which put a hard ceiling on how much of the
audio the picture could actually resolve: above that frame rate consecutive
frames read the same spectrum, and the waveform modes (Scope, Gonio, ECG)
draw a genuinely identical trace because they only step when
``frame.seq`` changes.

Halving it costs no frequency resolution — that is set by the *window*
(``bass_size``/``mid_size``), not the hop, so the extra work is redundant
overlap and nothing else. What it buys beyond frame headroom is onset
precision: every hit detector in the codebase runs a ~30 ms fast envelope
(``ctx.dt / 0.03``), which contained about three analyses at 94 Hz and now
contains six, so transients land sooner and more sharply.

Cost is linear in the rate: measured at 0.447 ms per analysis, 4.2% of one
core at 94 Hz and ~8.4% at 188 Hz.

*Line 83, above `ANALYSES_PER_SEC = analyses_per_sec()`:*

Analyses per second at a nominal 48 kHz. Only used to size the ceiling on
"unlimited" frame rate — past roughly twice this, consecutive frames read
the same spectrum and the extra ones are interpolation, not new audio. The
real device rate is whatever the capture reports; this is a planning figure.
Hops a second at the rate the detector was tuned at. The live rate comes
from the device through :func:`rates.analyses_per_sec`; this stays for
callers that only need the design figure (the fps probe, for one).

*Line 91, on `WAVE_POINTS = 512`:*

downsampled scope trace

*Line 93, above `TEMPO_MIN_S = 1.0 / 3.0     # 180 BPM`:*

The range tempo is folded into: 180 BPM down to 60 BPM.

The old range stopped at 150 BPM, which halved everything above it --
house at 128 was fine, but the corpus's own 174 BPM breakbeat, and drum
and bass generally, came back at half speed. Since ``beat_phase`` and the
``ctx.pulse`` every mode is pointed at are both derived from this, a track
reported at half its tempo makes every mode in the app pulse on every
other beat.

The cost is at the other end: a 50 BPM piece now reports 100. That is the
better trade for a music visualiser, where the fast half of the range is
where the material actually is.

*Line 105, on `TEMPO_MIN_S = 1.0 / 3.0`:*

180 BPM

*Line 106, on `TEMPO_MAX_S = 1.0`:*

60 BPM

*Line 108, above `CHROMA_FOLLOW = 0.08`:*

How fast the pitch classes follow the spectrum, per analysis hop. Slow
enough that a held chord reads as one steady colour, quick enough that a
change of chord is on screen within a beat.

*Line 113, above `SAME_HIT_S = 0.07`:*

How close two onsets have to be before the second is treated as the tail
of the first hit rather than as a new drum.

A drum is identified by its attack. Fifty milliseconds later what is left
is filtered noise, and filtered noise looks like a snare whatever struck
it -- a hi-hat with 99.6% of its energy above 3.5 kHz fired a second onset
52 ms after its own attack, and that tail overwrote a correct "hat" with
"snare". The detector is right to report both (its refractory is 50 ms and
they were 52 ms apart); it is the naming that must not be fooled.

Only a *weaker* follow-up is absorbed, so a genuinely louder hit landing
this soon still renames the beat. Below the 86 ms between sixteenths at
174 BPM, so real fast drumming is never merged.

*Line 128, above `FORGET_AFTER_S = 1.5`:*

How long the gate has to stay shut before the musical state -- the last
hit, the chord, the bar grid -- is thrown away. Longer than the gap between
two drum hits at any tempo anyone plays, and short enough that a new track
does not inherit the last one's metre.

*Line 134, above `ACCENT_WINDOW_S = 0.023`:*

The window the accent meter reads energy over, in seconds. About a hop
and a half at 44.1 kHz: short enough to separate a hit from the tail of the
one before it, long enough to hold a whole cycle of a kick's fundamental.

*Line 139, above `MAX_HOPS_PER_WAKE = 64`:*

Most hops drained in one wake-up of the analyser thread.

The analyser runs far faster than real time, so in steady operation there
is never a backlog — the catch-up bound exists for stalls (suspend/resume,
a device hiccup) that deliver a burst of old audio at once. Beyond this
many hops the backlog is stale and we jump past it rather than grinding
through seconds of it; the old loop dropped backlog the same way.

*Line 148, above `LOW_CUT_HZ = 50.0`:*

cava's defaults, and they are the right ones. Below 50 Hz you are looking at
room rumble and DC offset; above 10 kHz there is nothing in most material
loud enough to move a bar.

*Line 154, above `BASS_CUT_HZ = 100.0`:*

Bands whose lower edge falls below this are read from the long window.

*Line 157, above `_PCM_SCALE = 32768.0`:*

cava works in the amplitude range of 16-bit PCM and its eq constant (1/2^28)
is scaled for that. spektr's samples are floats in ±1, so they are scaled
into cava's units rather than re-deriving all of its constants.

*Line 162, above `_KNEE = 2.0`:*

How far above the noise gate a signal must be before it is drawn at full
strength. Kept deliberately narrow: the gate already rejects digital silence
outright, so this only has to cover the sliver just above it. An earlier
value of 6x was far too wide — it crushed quiet-but-real sources, which is
exactly the case auto-gain exists to rescue.

*Line 169, above `GATE_RMS = 8e-5`:*

The default noise gate, in RMS of a float sample. Anything at or below this
reads as silence to the analyser, and the capture status line uses the same
value — same statistic, same threshold — so "listening" and "the display is
moving" can never disagree.

## `Frame`

One analysis result. Treated as immutable once published.

*Line 181, above `sample: int = 0`:*

The absolute sample position at the end of the hop this frame was
computed from. The recording's own clock, for tools that line frames
up with labelled audio; 0 before any analysis.

*Line 192, above `confidence: float = 0.0`:*

0..1 — how far above the noise gate this frame sits. Anything near zero
is hugging the floor, which is worth surfacing when someone is trying to
work out why the display is twitching at nothing.

*Line 197, above `onset_seq: int = 0`:*

── rhythm ──

A *count*, not a flag, and that is the whole design. The analyser runs at
187.5 Hz while the widget reads only the newest Frame per rendered frame;
at 60 fps that discards two analyses in every three. A boolean ``onset``
would therefore be missed most of the time it was true, and missed
differently at every frame rate — the exact class of bug the dt work went
in to kill. A monotonic counter cannot be missed: a reader compares it to
the last value it saw and learns how many beats happened in between, no
matter how long it looked away.
Monotonic count of onsets detected since start. Never resets, including
across silence — a reset would read as a burst of beats to anyone
differencing it.

*Line 211, above `onset_strength: float = 0.0`:*

0..1 strength of the most recently detected onset.

*Line 213, above `accent_seq: int = 0`:*

Like :attr:`onset_seq`, but counting only the hits that stand out from
the passage around them -- the kick and snare rather than the hats and
ghost notes under them. This is the count modes are given as their
beats; see :mod:`spektr_audio.audio.accent`. Never goes backwards either.

*Line 218, above `accent_strength: float = 0.0`:*

0..1 accent of the most recent hit that counted: how far it jumped
against the biggest recent jumps.

*Line 221, above `flux: float = 0.0`:*

0..1 raw onset-detection-function value for this hop, before peak
picking. Continuous, so it is safe to read at any rate; useful for
modes that want "how percussive is right now" rather than discrete hits.

*Line 225, above `drums: dict = field(`:*

What the most recent onset sounded like: ``{"kick", "snare", "hat"}``,
each 0..1. All three zero in silence, and on music with no drums in it.
Likelihoods rather than verdicts — see :mod:`spektr_audio.audio.drums` for why
a bass note reads much like a kick. Carried between hits, like
:attr:`onset_strength`.

*Line 233, above `chroma: np.ndarray = field(default_factory=lambda: np.zeros(12, dtype=np.float32))`:*

The twelve pitch classes, C first, each 0..1 against the loudest. Twelve
zeros when there is nothing tonal to report. See
:mod:`spektr_audio.audio.chroma`.

*Line 237, above `bar_phase: float = 0.0`:*

0..1 across the bar, 0.0 on the downbeat. 0.0 whenever
:attr:`bar_confidence` is 0.0, so the two are read together.

*Line 240, above `beat_in_bar: int | None = None`:*

Which beat of the bar the last onset landed on, 0 for the downbeat, or
``None`` when the drums do not say. See :mod:`spektr_audio.audio.bars`.

*Line 243, above `bar_confidence: float = 0.0`:*

0..1 in how sure the downbeat is. Zero is common and not a failure:
plenty of music has no downbeat anything can find.

*Line 246, above `key: str | None = None`:*

``"C major"``, ``"A minor"``, or ``None``. See
:attr:`key_uncertain` for the difference between the two ways of
having no key.

*Line 250, above `key_confidence: float = 0.0`:*

0..1 in how sure the key is. Low is normal for a relative major and
minor, which share every note.

*Line 253, above `key_uncertain: bool = False`:*

True when enough has been heard and no key fits — atonal, chromatic,
or percussion only. With ``key`` ``None`` and this ``False``, not
enough has been heard yet.

*Line 257, above `tempo_bpm: float = 0.0`:*

Estimated tempo. 0.0 means unknown, which is a state modes must handle —
never divide by this without checking.

*Line 260, above `beat_phase: float = 0.0`:*

0..1 position within the current beat, 0.0 on the beat. 0.0 whenever
:attr:`tempo_bpm` is 0.0.

## `(module)`

*Line 269, end of block:*

── band plan ────────────────────────────────────────────────────────────────

## `_fft_sizes`

cava's window sizes for a sample rate: (bass, mid+treble).

The steps are cava's, so the plan matches bar for bar. 48 kHz and 44.1 kHz
both land on 8192/4096 — 5.9 Hz and 11.7 Hz per bin respectively, against
the 23.4 Hz of the single 2048 window this replaces.

## `BandPlan`

Which FFT bins each bar reads, and what to multiply the sum by.

A near-line-for-line port of the loop in cava's ``cava_init``. It is written
out longhand rather than vectorised on purpose: the interesting part is the
corrections — the clump push-up, the hand-off between the two windows — and
those are sequential by nature. It runs once per sample rate.

## `BandPlan.__init__`

*Line 318, above `frequency_constant = math.log10(low / high) / (1.0 / (bars + 1) - 1.0)`:*

distributes the bars exponentially between the two cut-offs

*Line 330, on `rel[n] = cutoff[n] / (rate / 2)`:*

remember nyquist

*Line 340, above `first_bar = True`:*

the hand-off: this bar is the first on the short window,
so the previous bar's upper edge still belongs to the long
one and has to be expressed in its bins

*Line 353, above `if lower[n] <= lower[n - 1]:`:*

Where the exponential distribution clumps — several bars
landing on one bin down in the bass — push each bar up to
the next free bin instead of letting them read identical
data. This is the fix for the duplicate-band problem.

*Line 366, above `half = bass_half if n < bass_bar else mid_half`:*

the cut-off actually achieved, after all of the above

*Line 376, above `eq = np.full(bars, 1.0 / 2.0 ** 28)`:*

cava's hard-coded eq. The 1/2^28 normalises the raw FFT magnitudes;
f^0.85 is the treble boost that stops the top bars flatlining; the
last two divisions make bars comparable across window sizes and bin
counts. The exponent is the one number here you might taste-tune.

## `OnsetDetector`

Turns a per-hop spectrum into discrete beats.

Half-wave rectified spectral flux with an adaptive threshold. Flux, rather
than level, is the whole reason this exists: three modes previously rolled
their own beat detection out of ``ctx.energy`` — the mean band level — and
a mean cannot tell a kick drum from the track simply getting louder. Put a
sustained pad under a four-on-the-floor and an energy detector either fires
continuously or not at all, because total energy barely dips between hits.
Flux asks a different question: *how much of the spectrum just got louder
than it was*. A steady pad contributes nothing to that however loud it is,
because it is not changing. Only the attack does.

Rectified because only increases are onsets. A note ending is a large
spectral change and not a beat, so the negative half is discarded rather
than taken as magnitude.

Peaks are picked per sub-band and merged, not from one collapsed curve.
A mean over the spectrum is owned by whatever moves the most bands at
once, which on dense percussion is the hi-hats, and a kick that moves
only the bottom of the spectrum disappears into it however hard it hits.
Splitting the bass off and giving it its own threshold is what lets the
two be heard at the same time. See :attr:`SUB_SPLITS` and :meth:`feed`.

Log compression before differencing. Raw magnitudes make the flux scale
with absolute level, so a quiet passage detects nothing and a loud one
detects everything; comparing log spectra measures *proportional* change,
which is roughly what a listener hears and roughly level-independent.

Deliberately a class rather than a function: this is stateful — previous
spectrum, a moving threshold, a refractory clock — and hiding that in
module globals would make two analysers in one process share it silently.

*Line 432, above `REFRACTORY_S = 0.05`:*

Shortest gap between two onsets, seconds. Below roughly this a single
drum hit's attack and its body register as two events. 50 ms also caps
detection at 1200 BPM, far above any real pulse.

*Line 436, end of block:*

Measured across 0.04-0.07 against the evaluation corpus: total F moved
by 0.004 and dense-material recall not at all, so this is the standard
value rather than a tuned one. The limit on fast material is PEAK_FRAC,
not this.

*Line 441, above `PEAK_SPAN = 4`:*

Half-width of the peak-picking neighbourhood, in hops. A peak must be
the largest flux value within this many hops either side. Costs that
many hops of latency (5.3 ms each), which is the price of not reporting
one drum hit as two.

*Line 447, above `MIN_HISTORY = 8`:*

Seconds of flux history behind the adaptive threshold. Long enough to
span a bar at slow tempi, short enough to follow a track that changes
density. Too long and a quiet intro sets the bar for a loud chorus.
How long the adaptive threshold remembers. 0.76 s rather than the 0.7
it used to read: the old code sized this in hops at a hard-coded
187.5 a second whatever the device ran at, which on the 44.1 kHz test
corpus meant 131 hops — 0.76 s. Sizing it in seconds at the device's
real rate and keeping 0.7 shortened it to 120 hops and put false
onsets into the tonal corpus, so 0.76 is what the detector was
actually tuned with.
Flux-history entries needed before a peak can be judged at all.

*Line 462, above `GAMMA = 1000.0`:*

Log compression constant. Standard in the onset literature; large
enough that quiet spectral detail still registers.

*Line 466, above `K_MAD = 3.0`:*

Threshold is the running median plus this many mean-absolute-deviations.
Median and MAD rather than mean and standard deviation because onsets
are exactly the outliers being looked for, and they drag a mean upward
until the detector stops being able to see them.

*Line 472, above `PEAK_FRAC = 0.3`:*

A peak must also reach this fraction of the recent peak flux.

Median-plus-deviation alone collapses on sparse percussive material. A
four-on-the-floor kick is a short event in a mostly quiet bar, so the
median flux sits near zero and the deviation with it, and the threshold
goes to roughly nothing -- at which point every faint ripple between
hits clears it. Measured: a spurious detection 278 ms after every kick,
in the same place every bar, giving exactly two detections per beat.
Requiring a candidate to be a real fraction of how hard things have
recently hit is what a bare median cannot express.

The bar sat at 0.65 until the region gates arrived. Those gates now
carry the precision — they reject exactly the decay-era ripples, held
notes and pads the fraction was hedging against — so the bar can drop
to 0.3 and stop throwing away marginal attacks. Measured with the
gates in place: 0.65 -> 0.3 takes the corpus from 156 to 158 true
positives and still zero false positives.

*Line 491, above `WHITEN_MIX = 0.35`:*

How much of the detection function comes from per-band whitening
rather than from the flat sum of flux. See :meth:`feed`.

Swept against the evaluation corpus: 0 (pure flat) scores F 0.805,
0.35 peaks at 0.855, and it falls off a cliff after that — 0.45 is
0.793 and 0.50 is 0.746, because whitening alone lets every quiet band
vote as loudly as the kick.

*Line 500, above `WHITEN_FLOOR = 0.8`:*

Floor under a band's running mean flux, as a multiple of the current
frame's mean. Without it, a band that has been silent divides its own
numerical noise by nearly zero and manufactures detections.

*Line 505, above `RESCUE_BAND = 0.1875`:*

One band gets its own detection curve on top of the whole-spectrum and
sub-band ones, at this fraction of the band index.

Why one band at all: the sub-band curves are *means* over their band
ranges, and a mean can still erase a hit. The corpus's breakbeat
demonstrated the case: a hi-hat landing ~86 ms after a snare is masked
in the flat flux because the snare's tail still fills the window, and
its only surviving signature is a large *whitened* spike in one quiet
band — a jump of 8-10x its own band's mean flux. The sub-band mean over
bands 4-31 averages that spike away, so no cut of the band plan finds
it. A per-band curve for the quiet band itself does.

0.1875 of 32 is band 6, ~143 Hz: the gap between the kick's 110 Hz and
165 Hz harmonics. That is what makes it the quiet band here — the kick
never lights it, so its mean flux stays low and a hat landing on the
snare's tail shows up as a huge ratio. Swept over the neighbouring
bands: band 5 (118 Hz, hugging the kick's second harmonic) and band 7
(174 Hz) both fire false positives on the kick and pad scenarios, while
band 6 keeps precision at 1.000 across the whole corpus.

The band is expressed as a fraction of the index rather than an index
because the band plan is exponential — a fixed fraction of the index is
a fixed fraction of the log-frequency range whatever ``set_bands`` was
asked for.

*Line 531, above `RESCUE_PEAK_FRAC = 0.15`:*

The rescue curve's own peak-fraction floor. The whole-spectrum and
sub-band curves keep :attr:`PEAK_FRAC`; this one is lower (0.15) so a
hit that clears its band's median-and-deviation bar is not thrown away
for being small next to a snare that lives elsewhere in the spectrum.
Swept 0.1-0.3 against the corpus: 0.15 and below recover all eight
breakbeat hats, 0.3 recovers six, and nothing below 0.3 admits a false
positive.

*Line 540, above `RESCUE_SPREAD = 4`:*

A rescue-curve candidate must also be broadband: at least this many
bands lit together in the linear hop-to-hop difference. A real hit is a
transient — it lights several bands at once even when its flux is
masked — while the kick body, pad blips and note-stream pitch moves
that the per-band curve would otherwise fire on light two or three.
Swept 3-6: 3 admits false positives on four_on_floor, 4 and above keep
precision at 1.000.

*Line 549, above `RESCUE_PAST = 3.0`:*

The rescue curve's region must also have been this much quieter
REGION_PAST_LO to REGION_PAST_HI seconds ago. This is the same
past-quietness test the region gates use, applied independently: a hit
landing on a decay tail fails the rise gate (its region is still full
of the previous drum), but its region *was* silent a fraction of a
second earlier. Swept 3-100 with no change — the masks sit at 1e7 to
6e11, so the exact bar is not critical.

*Line 558, above `SUB_SPLITS = (0.125,)`:*

Where the spectrum is cut into sub-bands, as fractions of the band
index. See :meth:`feed`: each sub-band gets its own detection function,
its own threshold and its own peak picking, and a hit found in any one
of them is a hit.

Fractions of the *index* rather than frequencies, because the band plan
is exponential by construction — a fixed fraction of the index is a
fixed fraction of the log-frequency range whatever ``set_bands`` was
asked for. 0.125 lands on band 4 of the default 32, i.e. 97 Hz, just
under the ``BASS_CUT_HZ`` the band plan itself hands over at: the kick
fundamental below, everything else above.

One cut, because that is all the corpus supports. Swept over the band
it falls on: band 2 (65 Hz) costs precision — the bottom two bands are
too narrow to be anything but rumble, and they fire on breakbeat and
note_stream alike; bands 3 and 4 both score F 0.884 on breakbeat and
0.948 overall; band 5 (118 Hz) gives two hits back and band 6 seven,
because 118-194 Hz carries as much hi-hat and snare energy as it does
kick and the separation is lost. Band 4 is taken over band 3 for the
frequency it names.

Further cuts were measured and do nothing: two, three, five and seven
of them all score exactly 0.948, because above 97 Hz no sub-band ever
raises a candidate the whole-spectrum curve missed. They are left out
rather than kept as insurance — every extra curve is another chance to
peak on noise, and each one roughly doubles the candidate load the
region gates have to reject.

*Line 587, above `SPEC_HISTORY_S = 0.7`:*

Seconds of linear band-sum history kept for the region gates. Long
enough for the past-quietness window (REGION_PAST_HI) plus the peak
span, with slack; entries are pruned from the front as they age out.

*Line 592, above `REGION_HALF = 2`:*

Half-width of the *region* around the loudest rising band, in bands.

The region gates compare frequency regions rather than whole-spectrum
level, because a sustained pad defeats level: measured on the corpus,
a pad under four-on-the-floor spans total level 0.93-1.14 while the
melody's sustained notes span 1.02-1.16, so no whole-spectrum ratio
separates them. A region is what the ear does: "something in this
frequency range just started".

*Line 602, above `REGION_RISE_RATIO = 2.0`:*

The candidate's region must have risen this much against the previous
hop. Real attacks measure 2.0-2.6 here; the false positives this gate
exists to kill — a whitened-noise blip after a click, the pad-kick
whose change concentrates in the pad's own band — sit at 1.0-1.4.

*Line 608, above `REGION_RISE_MIN = 0.15`:*

The candidate's region must also be this fraction of the loudest
frame in the preceding REGION_RISE_S. Without it, a band drifting
quietly upward while everything else sits still satisfies the rise
ratio without being an attack.

*Line 614, above `REGION_RISE_RATIO_LO = 1.2`:*

Lower bound on the rise ratio for an attack that is layered over a
steady bed. See :meth:`_region_ok`: when the candidate is a broadband
transient with real energy, a rise of this much on the loudest band is
accepted even though it clears neither REGION_RISE_RATIO nor the
past-quietness gate.

Measured on pad_under_kick: the kick under a constant pad whose own band
is the *loudest* riser registers rises of only 1.24-1.38 in that region,
because the pad mass inside the region dilutes the hop-to-hop ratio.
(The pad at bands 4-8, the kick's leakage at 0-3.) The bare gate at 2.0
rejected those three kicks outright, dropping recall from 0.938 to
0.750. The attacks that still fail the full gate only pass here when a
spread test confirms they are broadband, so held notes and pitch moves -
which rise narrowly - stay out.

*Line 630, above `REGION_RISE_FILL = 0.45`:*

An attack on a steady bed must also be holding at least this fraction
of the loudest recent frame. This is the REGION_RISE_MIN equivalent for
the low-rise arm: without it, the pad's own fade-in ripple (which rises
slowly but measures 1.26 on the rise ratio and lights several bands)
would sail through. Measured: the ripple sits at 0.29 here, the kicks
at 0.71-0.79, and the accepted kicks that clear the full gate as low as
0.46 - so 0.45 keeps every kick and drops every ripple.

*Line 639, above `REGION_SPREAD_MIN = 4`:*

How many bands must be lit at once for the low-rise arm to admit an
attack. A transient layered on a bed is broadband - it lights many
bands for a few hops - while a note moving to the next pitch moves one
narrow region. Counted on the same hop-to-hop diff as the rise gate:
bands at or above half the loudest band's rise.

Measured: pad_under_kick kicks light 5-6 bands this way (with the
breakbeat at 10-13), while note_stream's pitch moves - the false
positive this arm must not admit - light at most 3. Four is the split.

*Line 650, above `REGION_RISE_S = 0.040`:*

How far back the region-rise gate looks for the spectrum it
differences the candidate against, seconds. The previous hop is the
strongest comparison: an attack's band gains energy at every hop of
its 85 ms window slide, a held note's does not.

*Line 656, above `REGION_PAST_RATIO = 3.0`:*

The candidate's region must be this many times louder than the
quietest it was in the window between REGION_PAST_LO and
REGION_PAST_HI seconds ago.

This is the gate that separates a real attack from a note stepping
to the next pitch. Both clear the rise gate: the boundary between
two held notes keeps both tones inside the analysis window for
~186 ms, so its flux hump is as loud as a beat's. But a note that
stepped *from somewhere* has its region still lit 0.2-0.6 s back —
measured 2.0-2.9x the past minimum — while a fresh attack finds
silence there. The 0.2-0.6 s span is deliberately narrow: shorter
and the window still contains the 85 ms slide, longer and a melody
that returns to a band re-lights it (1-2 s lookbacks measured worse).

*Line 673, above `REGION_PAST_HALF = (6, 4, 1)`:*

Half-width for the past-quietness gate, adaptive on the rising band
``b0``: ``(threshold, half at or above the threshold, half below)``.

The melody walks the 440-784 Hz bands (~12-17 of 32), so a rising
band up there needs a region wide enough that the *previous* note of
the walk is inside it — otherwise the walk re-lights the min window
and the gate cannot see the gap. The pad sits around bands 5-9 and
the kick at 0-2, so a low rising band keeps a tight region and the
pad cannot leak into the comparison.

## `OnsetDetector.__init__`

*Line 685, above `self.hop_rate = analyses_per_sec(samplerate)`:*

Hops a second, from the capture device. Every constant below is in
seconds and is converted through this, so a 96 kHz device gets the
same time constants as a 48 kHz one rather than half of them.

*Line 690, above `self._peak_decay = 0.996 ** (analyses_per_sec() / self.hop_rate)`:*

Per-hop decay of the peak memory, scaled so it always spans the
same half second of audio. 0.996 a hop is that at 48 kHz; at
96 kHz twice as many hops arrive, so each must decay half as much.

*Line 696, above `self.last_t = 0.0`:*

When the most recent onset actually landed, on the analyser's
clock. This is the middle of the peak-picking window rather than
the hop that noticed it, so anything building a grid out of onsets
is working from when the hit happened.

*Line 701, above `self.rise: np.ndarray | None = None`:*

This hop's rectified per-band rise — the flux the peak picker is
about to read, kept so a caller with the band frequencies can ask
what the hit sounded like. Reading it costs nothing and cannot
change what the detector finds. ``None`` until the first hop.

*Line 713, above `self._from_silence = False`:*

True when the next spectrum follows silence rather than the start
of the stream. Set by :meth:`reset_continuity`.

*Line 716, above `self._seed_history = False`:*

Seed the flux history with silence on the first hop out of a gap,
for the same reason the peak window is seeded: the recent past
really was nothing, and a peak cannot be judged until the history
holds at least ``MIN_HISTORY`` entries. Without this the first
attack of every track waits for the history to fill and is missed.

*Line 722, on `self._hist: np.ndarray | None = None`:*

circular flux history

*Line 725, above `self._win: list[tuple[float, np.ndarray]] = []`:*

last ``_span`` (time, curve) samples — a peak is picked from the
middle one, so detection lags by ``PEAK_SPAN`` hops (~5.3 ms each)
in exchange for not firing on the leading edge of every slow swell.
``curve`` is one value per detection function: the whole spectrum's
first, then one per sub-band.

*Line 732, above `self._edges: np.ndarray | None = None`:*

Where each sub-band starts, as indices into the band vector, with
the end appended. Built on the first spectrum, since the band count
is settable and only the spectrum knows it.

*Line 737, above `self._rescue_idx = 0`:*

Index of the rescue band, from RESCUE_BAND. Built alongside the
sub-band edges so a ``set_bands`` resize picks the same log-frequency
slot.

*Line 744, above `self._spec_hist: list[tuple[float, np.ndarray]] = []`:*

(time, linear band sums) for every open hop, for the region gates.
The linear spectrum, not the compressed one: the gates ask "how
much energy is in these bands", and the log compression exists
only to make flux proportional, which a sum of magnitudes is not.

## `OnsetDetector.feed`

Consume one hop's magnitude spectrum, taken at time ``now``.

``now`` is passed rather than read from a clock here so the caller
owns the timeline — an offline harness drives this on the signal's
clock, and onsets are judged to within tens of milliseconds.

*Line 757, above `self._spec_hist.append((now, spectrum.copy()))`:*

Remember the linear spectrum for the region gates, which compare
the candidate against what the same bands held up to ~0.6 s ago.
Appended before the early returns so the history covers every
open hop, including ones too early to produce flux.

*Line 765, above `total = float(spectrum.sum()) / max(spectrum.size, 1)`:*

Normalise before compressing, or the compression is not compression.

log1p(GAMMA * x) only behaves logarithmically once GAMMA * x is
comfortably above 1; below that it is very nearly linear. So the same
code measures *relative* spectral change at ordinary listening levels
and *absolute* change on a quiet track — two different detectors
chosen by volume, which is the opposite of the level independence
this was supposed to provide. Measured on a track at -40 dB:
precision 0.06, sixteen false positives and fifteen misses in one
scenario, while the identical material at full level scored 0.91.

Dividing by a slow running mean of the spectrum's own magnitude puts
the input to log1p in the same range whatever the track's level. The
follower is deliberately sluggish: it should track "how loud is this
recording" and not "how loud is this beat", or it would normalise
away the very transients being detected.

*Line 789, above `self._prev = cur`:*

The window changed size under us — a sample-rate change rebuilds
the plan — so there is nothing meaningful to difference against.

*Line 797, above `self._prev = cur`:*

Starting mid-stream: the music was already playing when
spektr opened, so the first hop is not an attack and
differencing it against nothing would invent one.

*Line 803, above `self._prev = np.zeros_like(cur)`:*

Coming out of silence, which is what a track beginning looks
like. The gate was shut, so the previous spectrum really was
nothing, and the first hit is a hit like any other. Without
this the first attack of every track is structurally invisible.

*Line 816, above `if self._band_avg is None or self._band_avg.shape != diff.shape:`:*

Two readings of the same flux, mixed.

The flat sum asks "how much did the spectrum move", and whatever
moves the most bands at once dominates it -- so an event confined to
a few bands, however hard it hits inside them, never clears a bar
the broadband one has set. Recall on dense fast material was 0.396
that way. (Which instrument loses depends on the material, and it is
worth not guessing: on the corpus's breakbeat the hi-hats are the
broadband ones and the 55 Hz kick is what disappears. See the
sub-band note below, which is what actually fixes this; the mix
below only softens it.)

The whitened reading divides each band's flux by a slow mean of its
own, asking instead "how unusual is this, for this band". That gives
a narrow event a voice. On its own it is much worse overall: every quiet
band gets a vote as loud as the kick's, so the gaps between beats
fill with detections. Pure whitening scored F 0.706 against the flat
sum's 0.805, with false positives going from 28 to 101.

Neither question is the right one alone. A third of the whitened
reading on top of the flat one keeps the loudest mover in charge
while letting a narrow one be heard: F 0.855, better than either,
and better than the reference detector in the corpus at 0.817.

*Line 844, above `flat = float(diff.sum()) / diff.size`:*

── one curve for the whole spectrum, one per sub-band ──

Collapsing the spectrum to a single number *before* picking peaks is
what put a ceiling on dense material, and it is a structural ceiling
rather than a threshold that wants lowering. Whichever part of the
spectrum moves most owns the scalar, and on a breakbeat that is the
hats: a hi-hat is a broadband noise burst that lights all thirty-two
bands at once, so its mean flux towers over a 55 Hz kick, which
moves a third of them and leaves the rest untouched.

Measured on that material: all eight kicks and half the snares
landed *below the track's own median flux* — not marginal candidates
a looser bar would admit, but events the mean had already averaged
away. Lowering the threshold cannot reach them and neither can more
whitening; the information is destroyed by the mean itself.

So peaks are picked per sub-band and merged. Each sub-band carries
its own history, its own median-plus-deviation threshold and its own
decaying peak, which is what lets a kick be judged against other
bass rather than against a cymbal. A hit found in any of them is a
hit, subject to the one shared refractory and the region gates, so
one drum cannot be reported once per sub-band it happens to touch.

The whole-spectrum curve is kept as the first of them rather than
replaced. It is the one that hears a broadband transient no single
sub-band owns, it is what :attr:`flux` continues to publish so modes
reading a continuous "how percussive is now" see no change, and
keeping it makes the change purely additive: every onset the scalar
used to find is still on the table.

*Line 890, above `band_whit = diff / np.maximum(self._band_avg, 1e-6)`:*

── the rescue curve ──
The last slot is one band's own curve, whitened against its own
mean, for the case the means above cannot see: a hit landing on a
previous hit's tail (the breakbeat hat 86 ms after the snare) whose
flat flux is masked but whose *whitened* flux is a large jump in a
band that stays quiet between drums. A sub-band mean over a range
that includes it averages the jump away; a per-band curve for the
quiet band itself does not. It only fires with the extra
broadband-and-past-quietness tests of :meth:`_rescue_ok`, so a band
that is simply noisy cannot raise candidates through it.

*Line 905, above `if self._peak is None or self._peak.shape != curve.shape:`:*

Peak decays so ``strength`` means "hard, for this passage" rather
than "hard, compared with the loudest thing since startup". Half a
second-ish of memory: 0.996 per hop at 187.5 Hz is ~0.47 a second.

*Line 920, above `self._filled = max(self._filled, self.MIN_HISTORY)`:*

Out of a gap: the history is empty and the peak picker will not
judge anything until it holds MIN_HISTORY entries. The gap was
silence, so those entries are zeros — the same reasoning that
seeds the peak window below.

*Line 929, above `step = self.hop_step`:*

Seed the left half of the peak-picking neighbourhood with
silence rather than waiting for it to refill.

A candidate cannot be judged until there is history either side
of it, so an empty window costs PEAK_SPAN hops before anything
can fire. That is invisible in continuous music and fatal for
sparse percussion: the noise gate shuts between widely spaced
hits, and the next attack arrives *during* the refill and is
never tested. Measured on an impulse track at 120 BPM — sixteen
gate closures for sixteen beats, and none of the sixteen
detected.

Seeding zeros is not a trick to dodge the wait; it is what the
recent past actually contained. The gate was shut, so the flux
was nothing, and a transient arriving now genuinely does tower
over the silence behind it.

*Line 957, above `n_h, k_h = hist.shape[0], hist.shape[0] // 2`:*

The median, by partition rather than np.median. Identical
results — np.median partitions too — but it is asked for one
column per curve now, and np.median's axis machinery costs
19 us against this 3 us. That is a third of the whole hop's
budget for a number that has not changed.

*Line 969, above `peak_frac = np.full(curve.size, self.PEAK_FRAC)`:*

The peak-fraction floor is per curve: the rescue band gets its
own (RESCUE_PEAK_FRAC) so a hit that clears its band's median
bar is not rejected for being small next to a snare that lives
elsewhere in the spectrum.

*Line 979, above `win = np.stack([v for _, v in self._win])`:*

A peak has to dominate a whole neighbourhood, not merely beat its
two neighbours. The analysis window is 4096 samples -- 85 ms --
so a single drum hit slides through it over many hops and its
flux forms a broad hump, not a spike. Testing only the adjacent
pair finds several maxima inside one hump and reports one hit as
two: measured precision 0.49 against recall 0.97, almost exactly
double-counting.

Strictly greater on the left and not less on the right, so a
plateau resolves to its first sample rather than firing twice.
Every curve is tested at once and any one of them may raise the
candidate; the refractory below is what keeps a drum that shows
up in two sub-bands from being reported twice.

*Line 996, above `if (`:*

The rescue curve does not go through the region gate; it has
its own tests (see :meth:`_rescue_ok`), which exist precisely
because a hit on a decay tail fails the region gate's rise test
no matter how real it is.

*Line 1011, above `self.strength = float(min(`:*

Strength comes from whichever curve found it, measured
against that curve's own peak — a kick heard by the bass
sub-band is a hard hit even when the whole-spectrum reading
it was drowned in says otherwise.

## `OnsetDetector`

*Line 1026, above `def _plan_sub_bands(self, n: int) -> None:`:*

── sub-bands ──

## `OnsetDetector._plan_sub_bands`

Cut ``n`` bands into the sub-bands named by SUB_SPLITS.

Runs once per band count, not per hop. Splits that collapse onto each
other at a small band count are dropped rather than left empty, so the
detector degrades to the whole-spectrum curve alone rather than
dividing by zero.

## `OnsetDetector`

*Line 1042, above `def _rescue_ok(self, spectrum: np.ndarray, t_mid: float) -> bool:`:*

── rescue gate ──

## `OnsetDetector._rescue_ok`

True when the rescue curve's candidate is a real onset.

The rescue curve exists for hits the region gates cannot accept: an
attack landing on a previous attack's tail, whose region is still
full of the earlier drum (measured rise ~1.2-1.5 against the 2.0 the
strict gate wants, and 0.1-15% of the loudest recent frame against
the 45% the low-rise arm wants). It would also admit anything else
its band happens to hear, so it is held to its own two tests instead:

Broadband. At least RESCUE_SPREAD bands must be lit together in the
hop-to-hop difference. A real hit is a transient — it lights several
bands even when masked — while the kick body, pad blips and
note-stream pitch moves that would otherwise fire the band light two
or three. Measured: the breakbeat hats light 6-9 bands, the false
candidates 1-3.

Past quietness. The loudest rising band's region must have been
RESCUE_PAST times quieter REGION_PAST_LO to REGION_PAST_HI seconds
ago. A hit on a decay tail still found its region silent a fraction
of a second earlier (measured 1e7-6e11 on the corpus); a pad or a
melody re-lights it (measured 1-3).

Both tests default open at the start of a track, matching the region
gates: there is no history to judge against, and saying nothing on
the first beat is worse than risking a false positive on it.

## `OnsetDetector`

*Line 1103, above `def _region_ok(self, spectrum: np.ndarray, t_mid: float) -> bool:`:*

── region gates ──

## `OnsetDetector._region_ok`

True when the loudest rising band is a real attack.

Two comparisons, each of a *region* of bands around the loudest
change rather than the whole spectrum:

Rise. The band where the spectrum moved most in the last hop, plus
REGION_HALF either side, must have grown more than REGION_RISE_RATIO
since the previous hop, and be more than REGION_RISE_MIN of the
loudest frame in the preceding REGION_RISE_S. This is what separates
an attack — whose bands climb at every hop of the analysis window
sliding over it — from a pad swelling or a whitened-noise blip,
which climb little hop to hop.

A fallback arm admits attacks that fail the strict rise test because
their own region is diluted by a steady bed (a kick landing inside a
pad region, where the pad's mass holds the hop-to-hop ratio near
1.3). The fallback requires a smaller rise, a strong fill of the
recent loudest frame, and a minimum number of bands lit at once —
the signature of a broadband transient, which a note moving to the
next pitch does not have. See the constants for the measured split.

Past quietness. The same region must have been much quieter
REGION_PAST_LO to REGION_PAST_HI seconds ago. Both a real attack
and a note crossing to the next pitch clear the rise gate; only the
attack finds its region silent a fraction of a second earlier. The
region width adapts via REGION_PAST_HALF so a bass attack is not
compared against the pad sitting next to it, while a melody note
is compared against a window wide enough to include the note it
stepped from.

Both gates default open at the start of a track, where there is no
history to judge against; a detector that says nothing on the first
beat of a song is worse than one that risks a false positive on it.

*Line 1146, on `old = sp`:*

newest entry in range

*Line 1159, above `def _rise_pass(ratio: float, fill: float) -> bool:`:*

The rise gate, with one fallback.

An attack normally registers as its loudest region jumping well over
REGION_RISE_RATIO since the previous hop while holding at least
REGION_RISE_MIN of the loudest recent frame. But when the attack
lands on a steady bed - a kick whose leakage is inside a region
filled by the pad - the bed's mass dilutes the hop-to-hop ratio to
~1.3 even though the kick is unmistakably there (it lights most of
the spectrum at once). Those candidates are admitted by the low-rise
arm instead: a rise of REGION_RISE_RATIO_LO, a strong fill
(REGION_RISE_FILL, replacing REGION_RISE_MIN - a *weak* ripple that
also lights several bands sits at 0.29 here, the kicks at 0.71+),
and a minimum number of bands lit simultaneously
(REGION_SPREAD_MIN) so anything narrow - a note moving to the next
pitch, a single held tone - stays rejected even though its rise
ratio is comfortably high.

The low-rise arm also skips the past-quietness gate below, and
deliberately: that gate asks whether the region was started from
silence, and the whole point of an attack on a bed is that its
region is never silent - the pad was there 0.2-0.6 s ago too. The
spread test is the discrimination in its place; a pitch step lights
too few bands to pass it even though it clears the past gate's
barn-door ratio.

## `OnsetDetector`

*Line 1213, above `def _note_beat(self, t: float) -> None:`:*

── tempo ──

## `OnsetDetector._update_phase`

Estimate tempo from inter-onset intervals, and phase from the last.

Deliberately conservative. A histogram of gaps between recent onsets
is a crude tempo tracker — it has no notion of metre and will happily
lock to eighth notes — so it reports 0.0 (unknown) unless a clear
plurality of intervals agree. Saying nothing is much better than
handing a mode a confident wrong number to sync animation to.

*Line 1234, on `gaps = gaps[(gaps > 0.25) & (gaps < 2.0)]`:*

30..240 BPM

*Line 1240, above `med = float(np.median(gaps))`:*

Cluster around the median gap rather than averaging: a missed beat
produces a double-length interval, and a mean quietly splits the
difference between right and twice-right.

*Line 1251, above `while period < TEMPO_MIN_S - 1e-6:`:*

Fold into a musically plausible range. A detector that fires on
every eighth note is not wrong about the music, but 240 BPM is the
wrong number to hand something trying to pulse on the beat.

The epsilon is not decoration. The old floor was 0.4 s exactly,
which is 150 BPM exactly, and a 150 BPM track measures 0.39999...
-- so it fell through the floor, doubled, and was reported as 75.
A boundary that halves one of the most common tempos in dance music
has to be nudged off it.

## `OnsetDetector.set_rate`

*Line 1276, above `self._hist = None`:*

The flux history is sized in hops, so it has to be rebuilt at the
new rate rather than reinterpreted at the old one.

## `OnsetDetector.reset_continuity`

Called when the input goes silent.

Drops the history used for differencing without touching :attr:`seq`.
The first hop after a gap must not be compared against the spectrum
from before it — that difference is the size of the whole silence and
would fire a spurious onset on every un-pause. The count itself has to
survive, or a reader differencing it sees the gap as beats.

## `Analyser.__init__`

*Line 1306, above `self._drums = {"kick": 0.0, "snare": 0.0, "hat": 0.0}`:*

What the last onset sounded like, carried between hits the way
``onset_strength`` is, and cleared when the gate closes.

*Line 1309, above `self._bar_track = _bars.BarTracker()`:*

Where the bar starts, from the pattern the drums make.

*Line 1311, above `self._key = _key.KeyEstimator()`:*

What key the tonal content settles into, over seconds.

*Line 1313, above `self._drums_seq = 0`:*

The onset counter as of the last classification, so a hit is
classified once rather than on every hop that follows it.

*Line 1316, above `self._drums_t = -1e9`:*

When the classification in force was made, and how strong that
onset was. See :data:`SAME_HIT_S`.

*Line 1320, above `self._accent = _accent.AccentMeter()`:*

Which hits are the beat rather than only in it, and the running
count of those. See :mod:`spektr_audio.audio.accent`.

*Line 1326, above `self._band_hz: np.ndarray | None = None`:*

Centre frequency of each band, rebuilt with the plan.

*Line 1328, above `self._chroma: np.ndarray | None = None`:*

The eased pitch classes. ``None`` until the first tonal frame.

*Line 1330, above `self._chroma_at_onset: np.ndarray | None = None`:*

The chroma as it stood at the previous onset, so the bar tracker
can be told how far the harmony moved between one hit and the next.

*Line 1333, above `self._quiet_since: float | None = None`:*

When the gate last shut, or ``None`` while it is open. See
:data:`FORGET_AFTER_S`.

*Line 1336, above `self._clock = clock`:*

Injectable so an offline harness can drive the analyser on the
*signal's* timeline rather than the wall's. Onset detection is
judged on timing to within tens of milliseconds, and a corpus that
renders twenty seconds of audio in two hundred milliseconds of CPU
would otherwise have every event compared against the wrong clock.

*Line 1347, above `self._at = 0`:*

Absolute sample position of the newest hop the analyser has consumed.
This is the analysis schedule: the analyser walks the ring forward
:data:`HOP` frames at a time no matter how the capture backend pushes,
which is what keeps the hop rate a property of the analyser rather
than of the device's block size.

*Line 1358, above `self._bars = N_BANDS`:*

How many bands to resolve. Raising this past the default rebuilds
the plan so the extra bars are real bin ranges; lowering it is left
to the modes, which resample and can do it without a rebuild.

*Line 1363, above `self._sens = 1.0`:*

── cava's autosens ──
Multiplies every bar. Moves down fast while anything is clipping and
up slowly when nothing is, so it settles wherever the material sits.

*Line 1367, above `self._sens_init = True`:*

Until the first clip, climb ten times faster — this is what makes a
quiet source reach full height in a second instead of two minutes.

*Line 1371, above `self._env = 1e-4`:*

── loudness handling, for the waveform only ──
The band path no longer uses this. The scope modes still need a quiet
source scaled up to a visible trace, and that is a time-domain
question with a different answer to the spectrum's.

*Line 1378, on `self._gate_abs = GATE_RMS`:*

fixed absolute gate; see note below

*Line 1381, on `self.sensitivity = 1.0`:*

manual trim, [ and ]

## `Analyser`

*Line 1383, above `def start(self) -> None:`:*

── lifecycle ──

*Line 1397, above `def nudge_sensitivity(self, factor: float) -> float:`:*

── tuning ──

## `Analyser.set_bands`

Ask for ``n`` resolved bands. Returns what was actually taken.

Below the native 32 there is nothing to gain from a rebuild — a mode
asking for 12 bars resamples 32 down and gets the same picture — so the
plan stays put and only the drawing changes. Above it, the plan is
rebuilt so each extra bar is its own range of FFT bins rather than an
interpolated copy of its neighbour, which is the whole difference
between more bars and more detail.

*Line 1432, on `self._plan = None`:*

rebuilt on the next analysis

## `Analyser._ensure_plan`

*Line 1445, above `self._bass_win = np.hanning(self._plan.bass_size)`:*

periodic Hann, matching cava's 0.5*(1-cos(2*pi*i/(N-1)))

*Line 1448, above `edges = np.asarray(self._plan.cutoff[:self._bars + 1], dtype=np.float64)`:*

The drum classifier reads the same per-band flux the peak picker
does, so it needs to know what frequency each of those bands sits
at. The plan already worked that out; using its cut-offs rather than
a nominal spread keeps the two in step when the bar count changes.

## `Analyser`

*Line 1459, above `def _run(self) -> None:`:*

── main loop ──

## `Analyser._run`

*Line 1464, above `self._ring.wait(0.05)`:*

Sleep until the capture thread pushes, rather than polling.
A poll had to run finer than the hop period (5.3 ms at
HOP=256/48 kHz) to keep the analysis interval steady, which
meant a thousand wakeups a second whether anything was
playing or not. Woken by the push itself there is no
quantisation at all. The timeout only keeps stop() prompt.

## `Analyser._analyse_hops`

Drain the ring in HOP-sized hops, one analysis per hop.

This is where the hop rate is decoupled from the capture block size.
A backend that hands the ring a 512- or 1024-frame block at once is
not one analysis: it is two or four hops, each read from the window
ending exactly at that hop's own sample position and timestamped on
the signal's clock, so the detector sees the same hop sequence at
every block size — and a hop's worth of latency, not a block's.

*Line 1491, above `self._at += (hops - MAX_HOPS_PER_WAKE) * HOP`:*

A stall (suspend, a device hiccup) leaves a backlog we will
never catch up on; skip past it rather than grind through it.

*Line 1500, above `self._at = self._ring.written`:*

one bad hop must not wedge the loop or flood it

## `Analyser._band_sums`

Sum the magnitudes in each bar's bin range, inclusive of both ends.

A running sum turns 32 slices into two gathers. cava loops; at 94
analyses a second and three signals, the loop is worth avoiding.

``spec`` is one spectrum, or several as rows, summed along the last
axis either way.

The two gathers use indices of numpy's own index type (`np.intp`), made once in
`_prepare_sums`. The plan keeps its edges as int64, and `np.take` with `out=` will
not cast int64 down where `intp` is 32 bits: in WebAssembly and on 32-bit ARM every
hop raised, `_analyse_hops` swallowed it, and the bands sat at zero.

## `Analyser._analyse_once`

*Line 1525, above `end = self._ring.written`:*

The newest window, pinned to the position it ends at so the
frame can say which sample it was computed from.

*Line 1530, above `buf = self._ring.window(plan.bass_size, end)`:*

Read the window at the hop's own position rather than the newest
one: when several hops arrive in one backend push, each must see
the data ending at its own sample, or the extra hops would all
read the same trailing window and the hop rate would halve again
(two identical analyses per push instead of two real ones).

*Line 1546, above `if rms > self._gate_abs:`:*

Noise gate: a *fixed* absolute threshold, deliberately. An adaptive
floor collapses onto the music when playback is already running as
spektr starts, which shuts the gate on real audio. Real inputs leave a
wide gap between idle hiss and music, so a constant threshold
separates them cleanly and can never self-close.

*Line 1554, above `quiet = np.zeros(self._bars)`:*

zeros at the *current* band count: a silent frame that is a
different length to a live one would resize the springs on every
pause

*Line 1558, above `self._onset.reset_continuity()`:*

The onset counter is carried through silence rather than left at
its default. Publishing 0 here would look like the count going
backwards, and anyone differencing it across the gap would read
the recovery as a burst of beats that never played.

*Line 1563, above `if self._quiet_since is None:`:*

What the music *was* is only forgotten once the silence has
lasted. The gate shuts in the gaps between sparse drum hits --
half a second of near-nothing between a snare and the next kick
is ordinary -- and forgetting there would clear the last hit,
the chord and the whole bar grid several times a bar, which is
how the bar tracker ended up with one onset of evidence and
never found a downbeat at all.

*Line 1580, above `self._publish(Frame(`:*

The musical state rides through a shut gate rather than
blinking to zero in every gap between hits. Once the silence has
outlasted FORGET_AFTER_S the state above has already been
cleared, so these are zeros by then anyway -- which is the
difference between "nothing is playing right now" and "there is
no music".

*Line 1606, above `self._quiet_since = None`:*

The gate is open, so whatever silence there was has ended.

*Line 1609, above `knee = float(np.clip((rms / self._gate_abs - 1.0) / (_KNEE - 1.0), 0.0, 1.0))`:*

Soft knee above the gate.

A hard gate plus aggressive gain is a bad pair: a signal one part in a
thousand above the threshold still gets scaled up and drawn at full
height. Idle hiss from a loopback tap sits exactly there, and the
display ends up dancing to the noise floor. Fading in over the first
couple of doublings above the gate means real audio (which is orders
of magnitude louder) is untouched, while anything hugging the floor
stays visibly small.

*Line 1620, above `bass = np.stack((left, right)) * _PCM_SCALE`:*

── spectra ──
Both windows end at the newest sample: the long one reaches further
back for bass resolution, the short one stays responsive up top.
Left and right together, one row each: one FFT call per window size
instead of one per channel, and one pass of band sums over both. The
arithmetic is row by row and identical; what goes is the per-call
overhead, which on transforms this small is most of the cost. This
runs 170-190 times a second whatever is on screen.

*Line 1636, above `raw = np.empty((2, len(lower)))`:*

sized from the plan, not the module constant — the band count is
settable and the plan is the only thing that knows the current one

*Line 1647, above `self._onset.feed(raw_l + raw_r, now)`:*

Rhythm comes off the band sums here, and the position in the chain is
the point.

*After* the eq, because that is a fixed per-band constant: it cannot
create change where there was none, and it lifts the treble where
transients actually live.

*Before* autosens, because that is not constant. It walks up and down
continuously to keep the display in range, and a detector watching a
signal multiplied by a moving number sees change that is not in the
music.

And band sums rather than the raw spectrum, which was the first
version and was wrong. Differencing 2049 FFT bins meant ~2000 of them
sat at the noise floor, where log1p(1000 x) amplifies numerical
jitter enormously, and summing that much rectified noise swamped the
few bins carrying an actual attack. A dead-steady drone scored 72
onsets. Thirty-two band sums average that jitter away, and cost less.

*Line 1669, above `scaled_l = raw_l * self._sens`:*

── cava's autosens ──
Judged before the manual trim, so pressing ] actually makes the bars
taller instead of being cancelled out over the next second. That is a
deliberate departure: cava has no manual trim to fight with.

*Line 1677, on `rate = sr / HOP`:*

analyses per second

*Line 1690, above `bands = (bands_l + bands_r) * 0.5`:*

Mono is the mean of the two channels' magnitudes rather than the
spectrum of L+R: summing in the time domain cancels out-of-phase
content, which would make a wide stereo mix look thinner than it is.

*Line 1695, above `if rms > self._env:`:*

── waveform ──
Still normalised on a loudness envelope, because a scope trace is
about amplitude over time and has no bars to overshoot.

*Line 1699, on `self._env = rms`:*

jump up instantly

*Line 1701, on `self._env += (rms - self._env) * 0.02`:*

ease down slowly

## `Analyser._classify_drums`

Name the hit the detector just found, if it found one.

Only on the hop an onset fired: in between, the last hit stands, the
way its strength does. Classifying every hop would report whatever the
decay tail happened to look like, which is not a drum.

*Line 1762, above `return`:*

The tail of the hit that is already named. Naming it again would
describe the decay rather than the drum.

*Line 1767, above `period = 60.0 / self._onset.tempo_bpm if self._onset.tempo_bpm > 0 else 0.0`:*

The tracker only ever sees hits, which is what a bar is made of.

## `Analyser._judge_accent`

Feed this hop's energy, and count the onset just found if it is one.

Energy over the last :data:`ACCENT_WINDOW_S`, not the whole analysis
window: that is 85 ms or more, long enough that a hit and the one
before it blur into one reading.

## `Analyser._harmony_move`

How far the chord moved since the previous onset, 0..1-ish.

The bar tracker needs this because the drums alone cannot resolve a
symmetric pattern, and a chord change is what a listener uses instead.
Distance between the pitch-class vectors rather than anything
cleverer: a chord change moves several classes at once and a repeated
chord moves none, which is the whole of the signal.

## `Analyser._chroma_now`

This frame's pitch classes, eased so they do not flicker.

A chord held across a bar should read as one steady colour rather than
twelve bins arguing every few milliseconds, so the classes follow the
spectrum with a time constant the way the bands do.

*Line 1817, above `self._key.feed(now, hop_seconds(rate))`:*

The key estimator gets the raw fold rather than the eased one: it
does its own averaging over seconds, and easing first would only
smooth what is already being smoothed.

## `resample_bands`

Downsample the internal 32 bands to however many a mode wants to draw.

Uses area-averaging rather than nearest-neighbour so that widening the
terminal doesn't make bars pop between values.

## Making the hop cheaper without changing it (2026-09-29)

One hop, every 5.3 ms, about 187 a second. The whole thing has to come out
bit for bit the same, or it is not an optimisation. So it was built backwards:
first `tools/analyser_equivalence.py`, which replays the first 45 s of five real
songs through the real Analyser with no threads and no wall clock, writes down
every field of every frame, and then re-runs and compares with `np.array_equal`
and `==`. 38600 frames, five songs, one answer. Every change below was checked
against the recording made before any of them. A change that moves one bit is
not committed.

What that bought, on the same machine, the same window, both engines in one
process so the noise cancels: **0.619 ms to 0.464 ms a hop, 25.1% less.** Every
song landed between 24.6% and 25.9%.

The tool's own `--time` reads 0.94 ms before and 0.50 ms after, which is a
bigger drop than the truth. The before numbers were taken on a quiet machine and
the after numbers on a busy one. Trust the paired run, not the two separate
ones; `--time` is here to catch a change that moves the number a lot, not to
compare across days.

**The scale rides in the window.** `bass` was built by stacking the two channels,
scaling by 32768, then multiplying by the hanning window: three passes over a
128 KB array to produce one. 32768 is a power of two, so `x * 32768` is exact
and `x * (32768 * w)` rounds to the same float64 as `(x * 32768) * w`. Folding
it into the window removes the middle pass and the stack.

**The long windows live in buffers.** The stereo pair, the mono sum, the raw
bar sums and the two spectra are allocated once per plan, not once per hop. The
channel conversion writes straight into a `(2, n)` float64 array with
`np.copyto`, so `left` and `right` come out contiguous instead of strided. The
indices, the running total and the two gathers for the bar sums are prepared
with the plan too.

**The running total stops early.** `_band_sums` summed all 4097 bins of the bass
spectrum and all 2049 of the middle one. The bars do not go that high: at 48 kHz
the last bass band reaches bin 19 of 4097, and the last middle band reaches 854
of 2049. A prefix sum of a prefix is that prefix, so the total is now cut to the
last bin any bar reaches. The bass total is 0.5% of what it was.

**`np.mean` is `sum` over a count.** Five calls a hop, and each one is a Python
function that does the reduction, counts the items, then divides. The reduction
is the same reduction and the division is the same division, so
`x.sum() / x.size` gives the identical float, and it skips the Python in
between. Worth about 5 microseconds a call.

**The onset threshold keeps its scratch.** The median, the deviation, the scaled
peak fraction and the threshold are four numbers wide and were rebuilt every
hop. `frac` never changes at all, so it is built once. The `abs` and the sums
run into memory that is already the right shape.

`np.roll` in the beat envelopes went too; see `tempo.md`.

Left alone on purpose: `HOP`, both FFT sizes, the two `rfft` calls and their
`abs`, every threshold and constant, and the order of every operation that
feeds a decision. Sums taken in a different order give different bits, and a
bit that moves a median can move a beat.

### Tried and dropped

- **`collections.deque` for `_spec_hist` and `_win`.** What the notes here asked
  for. It measures 0.02 microseconds a hop: the history is 131 entries and
  `pop(0)` moves 131 pointers. Reverted, not committed. A list was the right
  answer all along.
- **Reusing the arrays that go into the Frame** (`wave`, `stereo`, the bands).
  They are handed to modes, and a mode that kept one would watch it change under
  its feet. That is a change to what is published, so it is out of bounds here
  whatever it saves.
- **Truncating the chroma fold to the bins the weights use.** Only 6 to 195 of
  the middle spectrum's 2049 bins are non-zero, so most of the multiply adds
  nothing. It would reorder the accumulation, and the bits would move. That is
  the one thing this work is not allowed to do.

## Less Python per hop (2026-11-05)

- `_rfft_rows(a)`: on numpy 1.x, `numpy.fft._pocketfft_internal.execute(a, True, True, 1.0)`,
  which is what `rfft` calls after its argument checks; on numpy 2, plain `rfft`. On the Android
  tablet (numpy 1.26, ARM) the wrapper cost more than the transform. The bridge checks at
  startup that the two agree bit for bit and switches the direct path off if they ever do not.
- Windows go into `_win_bass` / `_win_mid` with `np.multiply(..., out=)`, not a new temporary.
- `np.clip` became `np.minimum(np.maximum(...))` (identical, NaN included) and the knee a
  Python `min/max`; the stereo trace is filled into a fresh array instead of `np.stack`; the
  onset window is `np.array` of the list, not `np.stack`.
- `tools/analyser_equivalence.py --compare`: IDENTICAL, 38,600 frames. Desktop 0.45 -> 0.42 ms
  a hop.

## The hits (2026-11-07)

`_analyse_once` feeds `Hits` (audio/hits.py) after the onset detector, from the same `mono`; it is
built on the first hop and again when the rate changes, and reset on the gate's silence. Every
frame carries `hits`, a copy from `_hits_now` (the analyser thread keeps changing its own). The
onset detector, the trackers, drums and accents are untouched: the analyser equivalence record
still holds for every field it records.


## `_fast_shape`, `Frame.transient`, `Frame.drop_seq`, `SENS_RISE` (2026-11-25)

The bars under `BASS_CUT_HZ` come from 8192 samples, the rest from 4096 (170 and 85 ms at
48 kHz). In the kick band of a 156 BPM EDM track the swing from before a beat to after it was
0.1 dB at 8192, 2.8 at 4096, 6.0 at 2048, 10.1 at 1024. The bar layout needs the long window
(a 1024 window has 47 Hz bins), so the long window stays and the fast envelope rides beside it.

`_fast_shape` runs after `hits.feed`. It keeps the hit detector's 40 mel powers for the last
bass_size worth of hops, weighs them as each long window sees them (Hann squared over its own
span), and for each mel band takes log(power now / power as smeared), with a floor of
`TRANSIENT_FLOOR` of the mean under quiet bands. Mapped onto the bars by log-frequency
interpolation, halved (bars are magnitudes) and exponentiated: `Frame.transient`, clipped
`TRANSIENT_MIN`-`TRANSIENT_MAX`. None until the history is full and on silent frames. The onset
detector still reads the raw bars: the beat tracker is untouched.

It also feeds the kick band (35-130 Hz) and the total to `BassReturn` (sections.py), with the
frame's own clock (`now`, not `_at`: tests and Android pass their own). `drop_seq` and
`drop_strength` go out on every frame, silent ones too.

`SENS_RISE` 0.0004 (was cava's 0.001): through a 12 s build the gain climbed 2.2x and the drop
came in on full bars; now about 1.4x. The overshoot cut is unchanged.

`voice` (the widget sets it on the microphone): the band plan spans `VOICE_LOW_HZ`-
`VOICE_HIGH_HZ` (plan key includes it), the gate is the larger of the user's and
`VOICE_GATE_X` times a learned room floor (`_room`: falls by `VOICE_ROOM_FALL` a hop, climbs by
`VOICE_ROOM_RISE`), tempo and beat phase go out as 0, and no drops are fed.

## The learned beat detector hook (2026-11-28)

`_learned_step`, `LEARNED_MIX`, `LEARNED_LAG_S`, `LEARNED_LEAD_S`, `LEARNED_BUDGET_S`,
`OnsetDetector.learned`: see code-notes audio/learned.md. The hit detector moved ahead of the onset
detector in `_analyse_once`; without weights every frame is as before (analyser_equivalence
IDENTICAL).

## Bar confidence between onsets

Age the bar on every hop, including when the gate is closed. On active hops,
check the updated beat position and epoch before filing any new hit. That way
a stale grid cannot contribute votes to the new one. See [bars](bars.md).
