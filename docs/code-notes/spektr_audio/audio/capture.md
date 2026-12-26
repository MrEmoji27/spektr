# `spektr_audio/audio/capture.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

System audio capture into a ring buffer.

Two changes from the original design, both of which matter downstream:

1. **Stereo is preserved.** The old callback did ``indata.mean(axis=1)`` and
   threw away the channel difference before anything could use it. Half the
   information in a stereo mix was being discarded at the door; the goniometer
   and stereo meters need it.

2. **A ring buffer instead of a single slot.** The old callback overwrote
   ``_fft_buf`` unconditionally, so any block that arrived between two renders
   was lost, and any render that arrived between two blocks re-analysed stale
   samples. With a ring the analyser reads on its own clock and can overlap
   windows, which is where the smoothness comes from.

The device probing logic is kept close to the original — it was tuned against
real WASAPI quirks and the fallback order earns its keep.

*Line 31, on `BLOCK = 256`:*

callback granularity; small, so the ring stays current

*Line 34, above `PUSH_LOG = 4096`:*

How many recent pushes the ring buffer remembers the arrival time of: a
few seconds at any block size. The real-music scorer maps its taps and the
analyser's frames onto the recording's sample clock through this log.

*Line 39, above `_HRESULTS = {`:*

HRESULTs worth translating, because "Error 0x800401f0" tells you nothing.

## `load_soundcard`

Import ``soundcard``, with the shutdown crash patched out.

soundcard's ``_COMLibrary`` sets ``self.com_loaded`` inside a ``try`` in
``__init__`` and reads it in ``__del__``. When the attribute never gets set
— a failed construction, or an instance dict already torn down at
interpreter exit — the destructor raises, and Python prints

    Exception ignored in: <function _COMLibrary.__del__ ...>
    AttributeError: '_COMLibrary' object has no attribute 'com_loaded'

as spektr closes. Harmless, but it is the last thing a user sees, and in
the frozen exe it looks exactly like a crash on exit.

A class-level default fixes it at the source rather than hiding the
message, and the fallback value is the correct one: if the flag is missing,
this object never initialised COM, so the destructor must not uninitialise
it. Guarded so a future soundcard that has already fixed this is untouched.

*Line 73, on `from soundcard import mediafoundation as _mf`:*

Windows only

## `install_shutdown_filter`

Swallow destructor noise from the audio libraries at interpreter exit.

``__del__`` failures are routed to :func:`sys.unraisablehook`, which prints
them and carries on. During shutdown, module globals are already being set
to None, so any destructor that touches one can raise through no fault of
its own — soundcard has several. Nothing in this class of error can be
acted on, and the process is going away regardless.

Deliberately narrow: only unraisables raised from inside the audio
libraries' own destructors are dropped, and everything else is handed to
whichever hook was installed before. A blanket hook would hide real bugs.

## `_pkg_version`

Version of an installed package. soundcard has no ``__version__``.

## `_com_init`

Give the calling thread a COM apartment. Returns True if we made one.

COM apartments are per-thread, and ``soundcard`` initialises COM once at
import time — on whatever thread imported it. A recorder opened from any
other thread fails with CO_E_NOTINITIALIZED (0x800401F0), which is exactly
what happens when the capture pump runs in its own thread. So it has to be
done here.

*Line 143, on `COINIT_MULTITHREADED = 0x0`:*

matches what soundcard itself uses

*Line 145, on `if hr in (0x0, 0x1):`:*

S_OK, S_FALSE (already initialised)

*Line 147, above `return False`:*

RPC_E_CHANGED_MODE: this thread is already in a different apartment,
which is fine — we just must not uninitialise it on the way out.

## `default_tap`

Loopback of whatever the OS currently calls the default output.

This is cava's model, and it is the whole selection strategy: ask the
system which device is playing and record that one. cava's PulseAudio
input takes the default sink's monitor; its Windows capture takes the
default render endpoint. Neither auditions devices looking for signal.

The previous approach here enumerated every loopback endpoint and sorted
the one whose ``name`` equalled ``default_speaker().name`` to the front.
That comparison is fragile — WASAPI reports endpoint names that do not
always match the render device's name character for character, and when it
misses, the "default" ends up being whichever endpoint enumerated first,
which on a laptop with HDMI attached is routinely a device that never
plays anything. ``get_microphone`` does soundcard's own id resolution
instead, which is the documented way to ask this question.

## `Source`

One candidate capture device.

``kind`` matters more than it looks. A loopback tap that is silent is
reporting the truth — the speakers are not playing anything — whereas a
microphone always has *something* on it. Treating "carries signal" as the
only selection criterion picks the microphone every time spektr is launched
while nothing is playing, and then cheerfully visualises the room.

*Line 216, on `kind: str`:*

"loopback" | "monitor" | "mic"

*Line 217, on `backend: str = "sd"`:*

"sd" = sounddevice/PortAudio, "sc" = soundcard/WASAPI

## `_LoopbackStream`

A soundcard loopback recorder, pumped into the ring by its own thread.

Why a second audio library at all: **PortAudio cannot do WASAPI loopback**,
and neither can sounddevice on top of it. ``WasapiSettings`` exposes only
``exclusive``, ``auto_convert`` and ``explicit_sample_format`` — there has
never been a ``loopback`` argument, and PortAudio has no such flag to wrap.
An earlier version of this file assumed otherwise and reported "sounddevice
too old", which sent people chasing an upgrade that could not help.

``soundcard`` talks to WASAPI directly and sets AUDCLNT_STREAMFLAGS_LOOPBACK
itself, so it captures whatever an output endpoint is playing. It records
by blocking rather than by callback, which suits us fine — the ring buffer
already decouples capture from analysis.

## `_LoopbackStream.__init__`

*Line 249, above `self.pushed = 0`:*

frames handed to the ring, and whether the recorder ever opened

*Line 255, above `self._ready.wait(timeout=5.0)`:*

surface an open failure to the caller rather than in a dead thread

## `_LoopbackStream._pump`

*Line 261, above `mine = _com_init()`:*

must happen on *this* thread, before touching the recorder

*Line 272, above `self.pushed += len(data)`:*

Counted so a stream that opens cleanly but never
delivers can be told apart from one that failed to
open. On WASAPI loopback those look identical from
the outside and have completely different causes.

## `RingBuffer.__init__`

*Line 305, above `self._fresh = threading.Event()`:*

Set by every push, for :meth:`wait`.

*Line 307, above `self._pushes: deque = deque(maxlen=PUSH_LOG)`:*

(samples written after the push, monotonic time of the push), for
mapping the monotonic clock onto the stream's own sample clock.

## `RingBuffer.push`

block: (n,) mono or (n, ch). Mono is duplicated across L/R.

*Line 340, above `block = np.where(np.isfinite(block), block, 0.0)`:*

A non-finite sample from the device would flow straight into
the FFT, the springs and the scope trace, and because nothing
downstream raises on it, the display would stay NaN forever —
the widget's mode quarantine never sees it because nothing
raised. Every capture backend funnels through this one method,
so zeroing here is the single guard point.

## `RingBuffer.wait`

Sleep until the next :meth:`push`, or ``timeout`` seconds.

For a consumer that would otherwise poll :attr:`written`. The analyser
used to, every millisecond -- a thousand wakeups a second, in silence
as much as in music, each one costing a little and all of them keeping
the processor out of its idle states. A caller must still check
:attr:`written` after waking: this says something arrived, not how much.

## `RingBuffer.window`

``n`` frames ending at absolute frame index ``end`` (exclusive).

``end`` counts frames since capture started, on the same scale as
:attr:`written`, so a consumer that drains the ring on its own
schedule can read the window ending at exactly the hop it has already
claimed rather than only ever the newest one. Returns None when those
frames have not been written yet, or have already wrapped out of the
ring.

## `Capture.__init__`

*Line 419, above `self.on_mic = False`:*

True when we ended up on a microphone rather than an output tap

*Line 423, above `self._skip = 0`:*

how many sources to step past — bumped by `d`

*Line 425, above `self._skipped: list[str] = []`:*

sources that would not open, with the reason. Shown in the status
when we end up somewhere other than a loopback tap.

*Line 428, above `self._cands: "list[Source] | None" = None`:*

candidates resolved by start(); None means "not enumerated yet"

*Line 430, above `self.notes: list[str] = []`:*

why enumeration produced what it did — surfaced by --monitor

*Line 433, above `self._session = 0`:*

Bumped by every ``start()``. ``_reopen`` flips ``_running`` back to
True the moment the new thread starts, so an old thread's settle
loop that only watches ``_running`` never sees the gap and stays
alive forever — each press of `d` leaked another thread. Loops in
the capture thread remember the session they belong to and stop
when it changes.

## `Capture`

*Line 441, above `def start(self) -> None:`:*

── lifecycle ──

## `Capture.start`

*Line 443, above `try:`:*

Enumerate here, on the caller's thread, rather than inside the
capture thread.

This is not a style preference. Device discovery goes through COM,
and on at least one real machine ``soundcard`` returns *no loopback
endpoints at all* when it is first imported and queried from a
freshly created MTA thread, while the identical call from the thread
that started the process returns three. ``--diagnose`` enumerated
from the main thread and saw everything; the app enumerated from its
capture thread, silently got an empty list, and fell through to
Stereo Mix — which is muted by default on Realtek hardware, so the
display sat flat with no error anywhere.

Opening still happens on the capture/pump thread, exactly as before.
Only the question "what devices exist" moves, and that is the call
we know works, because it is the one --diagnose has been making all
along.

## `Capture.reset_source`

Forget manual picks and go back to the OS default output.

`d` is sticky for the rest of the session, which is right — a manual
choice should not be silently undone — but there has to be a way back,
otherwise cycling past the device you wanted means restarting spektr.

## `Capture`

*Line 513, above `def candidates(self) -> "list[Source]":`:*

── device discovery ──

## `Capture.candidates`

*Line 539, above `self.notes = []`:*

1. WASAPI output endpoints, default first — loopback hears the speakers.

Everything here is reported into self.notes rather than swallowed. An
earlier version wrapped this whole block in one try/except, so a single
unsupported endpoint — or a sounddevice too old for loopback — silently
discarded *every* loopback candidate and left spektr quietly falling
back to Stereo Mix. The failure was invisible because the explanation
went to a status line that the next message immediately overwrote.

*Line 549, above `try:`:*

── 1a. soundcard: the only path that actually does WASAPI loopback ──

*Line 553, above `default_src = default_tap(self.notes)`:*

The default output's own loopback, resolved the way soundcard
documents it. See default_tap() for why this is not the same as
picking the endpoint whose name matches the default speaker's.

*Line 568, on `continue`:*

already first in the list

*Line 583, above `loopback_settings = None`:*

── 1b. sounddevice/PortAudio loopback, if it ever gains support ──

*Line 588, above `pass`:*

Expected on every sounddevice released so far. Not a version
problem — PortAudio has no loopback flag to expose at all.

*Line 612, above `try:`:*

per device: one awkward endpoint must not cost us the rest

*Line 638, above `try:`:*

2. monitor-style inputs (Stereo Mix, BlackHole, PulseAudio monitor)

*Line 662, above `out.append(Source(None, 48000, 1, None, "microphone (NOT system audio)", "mic"))`:*

3. the microphone. Last resort only — see the note on Source.kind.
   Never selected automatically while any output tap is available.

## `Capture._open`

*Line 681, above `rates = [sr] + [r for r in (48000, 44100, 96000) if r != sr]`:*

a loopback endpoint only yields audio at the rate windows is actually
running it at, which is often not the rate it reports

## `Capture._run`

*Line 706, above `mine = _com_init()`:*

The capture thread enumerates devices as well as opening them, and
both go through COM. Give this thread an apartment for its lifetime.

## `Capture._run_inner`

*Line 721, above `cands = self._cands if self._cands is not None else self.candidates()`:*

Enumerated in start(), on the thread that asked us to run — see
the note there. Only re-enumerate if that could not be done.

*Line 725, above `self._say(backend_help(exc).splitlines()[0])`:*

a missing library used to kill this thread silently, leaving the
status stuck on "starting capture…" forever

*Line 733, above `taps = [c for c in cands if c.is_tap]`:*

Take the first source that opens, and stay on it.

This used to audition: open each tap, measure 2.5 seconds of signal,
and rotate onward if it was quiet, re-sweeping every few seconds
forever. The reasoning was that a silent tap might be the wrong tap.
In practice it is the wrong strategy, for the same reason cava does
not do it: *silence on the default output is the correct answer* when
nothing is playing, and auditioning cannot tell that apart from a bad
device. What it did instead was wander onto whatever endpoint
happened to enumerate first — an idle HDMI output, typically — and
then keep reopening devices, so pressing play produced nothing.

The system already knows which device is playing. Ask it, take that,
hold it. `d` cycles manually when you want something else.

*Line 753, on `order += mics`:*

an explicit request may reach the mic

*Line 764, above `last_err = f"{src.label} -> {explain_hresult(exc)}"`:*

Not swallowed. Falling past the device the OS says is playing
is the single most confusing thing this class can do, and the
reason has to travel with the result — it used to be reported
only if *every* source failed, so landing on Stereo Mix said
nothing at all about the three loopbacks that came first.

*Line 780, above `for src in mics:`:*

No output tap could be opened at all — the only case where a
microphone is a reasonable automatic choice, and it needs saying.

## `Capture._settle`

Hold the chosen source open until asked to stop.

The status line still distinguishes "audio is arriving" from "nothing
is playing", because that is the first question anyone asks when the
display is flat. It just never acts on it — reporting silence and
switching device in response to silence are very different things, and
only the first one is useful.

``session`` is the start() generation this thread belongs to. The loop
stops on either stop() or a new start() (``_reopen`` from `d`), so a
superseded thread cannot outlive its session.

*Line 812, above `why = ""`:*

Anything we had to skip to get here is part of the answer to "why is
it listening to *that*?", so it goes in the status rather than into a
note nobody reads. So is the fact that *you* chose it: `d` is sticky
for the rest of the session, and a manual pick looks identical to a
bad automatic one unless it says so.

*Line 830, above `from .analysis import GATE_RMS`:*

The status and the analyser must use the same statistic and the same
threshold, or the status can say "listening" while the display is
gated to silence. The analyser gates on RMS (8e-5); a peak test would
pass on a signal whose RMS never clears that gate.

*Line 841, on `rms = 0.0`:*

a ring that has not been filled is quiet

## `(module)`

*Line 853, above `def backend_help(exc: BaseException) -> str:`:*

What to tell someone whose audio backend isn't usable. Both the TUI and
``--devices`` route through this, so the advice stays consistent.

## `diagnose`

Open every candidate in turn and report what it actually delivers.

This answers the only question that matters when the display isn't moving:
is audio reaching spektr at all, from which device, and at what level. It
prints raw numbers rather than a verdict, because a level that looks wrong
against the gate is the whole diagnosis.

*Line 903, above `try:`:*

This is now the entire selection rule, so it is the first thing to
check when the display is flat: is the OS pointing at the device you
are actually listening to?

## `monitor`

Run the app's own capture path headlessly and report what arrives.

``--diagnose`` opens each device from the main thread, one at a time, and
measures it. That answers "can this device deliver audio", which is not
the same question as "is the running application receiving any". When the
two disagree — a device that measures fine but a flat display — everything
interesting is in the gap between them, and nothing in the TUI shows it.

So this builds the same :class:`Capture`, on its own thread, exactly as the
widget does, attaches the same analyser, and prints the pipeline stage by
stage once a second:

    frames   samples the capture backend handed to the ring
    rms      level in the ring, which is what the analyser reads
    gate     whether the noise gate is open
    bars     peak band height, i.e. what would be drawn

Where the zeros start is the answer.

*Line 1065, above `cands = cap._cands or []`:*

What the app is actually choosing between. When this disagrees with
--diagnose, the disagreement *is* the bug — enumeration is not returning
the same devices in both places.

## Calming soundcard's record loop (2026-09-29)

Found by profiling the whole app with a synthetic song playing (a 120 bpm
groove fed into the ring): the app took about 60% of a core, nearly the same
for every mode and size, and a quarter of that was one thing, the capture
thread. `soundcard`'s `_Recorder._record_chunk`, while it waits for audio,
loops: ask the device how many frames are ready, ask it for its *period* (a
fresh COM call plus two cffi allocations), sleep a quarter of the minimum
period, repeat. That was about 560 spins a second.

`_calm_soundcard` (called by the capture thread before the recorder opens)
patches two things in `soundcard.mediafoundation`, once: `_AudioClient.deviceperiod`
becomes a per-instance cached property (the period cannot change while a stream
is open), and the module's `time` becomes a proxy whose `sleep` never waits less
than `MIN_POLL_S` (2 ms). Everything else on the proxy passes through. It returns
False and touches nothing when soundcard is missing, is not the Windows backend,
or no longer looks the way it was written against (a property named
`deviceperiod` on `_AudioClient`), so a library update degrades to the old
behaviour, not to a crash.

It cannot move a beat: analysis timestamps come from sample counts
(`self._at / sr`), not from when a block arrived. It adds at most 2 ms of
latency before a block reaches the ring.

Measured, same harness, before and after: Bars at 120x30 went from 59.0% to
49.4% of a core, JP Sequencer from 50.1% to 40.6%.

## `Capture.stop_asked` (2026-11-05)

The app starts capture after its first refresh now (`widget._start_capture`), because finding the
devices costs about 0.4 s on the main thread and the picture should not wait for it. A start that
is put off must not undo a `stop()` that came first (the tests and `tests/render_cost.py` stop the
device right after mount and feed the ring by hand), so `stop()` sets `stop_asked` and the
deferred start checks it. `start()` clears it.


## Source, device, following the default (2026-11-25)

`Capture(source=, source_device=)` and `set_source`: "mic" lists only microphones
(`_mic_candidates`: soundcard's non-loopback inputs, the named or OS default first, then the
sounddevice default input) and opens them through the same `_LoopbackStream` recorder. A named
output goes first among the taps. The microphone is opened only when "mic" was picked; the old
`allow_mic` last resort is unchanged.

`_settle` follows the default: on the system default with no manual pick and no name, every
`FOLLOW_CHECK_S` it reads `default_output_name()`; a different name reopens on a fresh thread
and the old loop returns. `device_names(kind)` feeds the settings page.

Measured live the same day (a probe that hooks the ring, the analyser and the tick): blocks every 10.2 ms
(p99 12.9, max 14.3), no soundcard discontinuity, no skipped hops, 4 ms from landing to the frame
that covers it, the drawn frame 6.4 ms old, with sixel and glow on Chladni and in text on Bars.

## A dead device is opened again (2026-11-27)

Through 0.7.0 a stream that died under spektr (`AUDCLNT_E_DEVICE_INVALIDATED` in the pump, a USB
DAC reset, Bluetooth off, sleep) left `_settle` looping on it, saying "nothing playing", until the
default output's *name* changed. The same device back under the same name: stuck for good. And
`_run_inner` gave up after one failed pass over the candidates.

A loopback pushes even in silence (soundcard hands back zeros: 47,600 samples a second measured on
the Chu2 DSP with nothing playing), so no pushes for `STALL_S` (2 s) means dead, as does a pump with
`error` set, a dead pump thread, or a PortAudio stream with `active` False (`_stream_dead`).
`_settle` then returns "retry"; so does `_run_inner` when nothing opened. `_run` loops on that:
waits `RETRY_S` (2 s, `_wait_retry`, stops early on `stop`), drops the cached candidates (the
device list is read afresh) and tries again. A loop, not recursion: a device gone for an hour is
1,800 tries.

Tests: `tests/test_capture_recovery.py` (dead, stalled, none then plugged, stop ends the retries).
The old `check_takes_the_default_output_and_stays` fake stream pushed nothing; it pushes silence now,
as a real one does.

## Exit with recorders open (2026-12-01)

On Linux soundcard's own exit handler drains and disconnects PulseAudio under the mainloop lock.
A `_LoopbackStream` pump still inside `rec.record` waits on that same lock. With streams left
open the process either never exited (the Linux test run: 4241 passed, then a hang with 54
threads) or aborted (three captures open: SIGABRT, exit 134). Now every stream joins `_OPEN`
and every `Capture` joins `_CAPTURES` (weak sets); `load_soundcard` registers
`_close_open_streams` once, after soundcard's import, so it runs first (atexit is last in, first
out). It stops every capture (no reopen behind it), joins their threads, then stops and joins
every stream. Repro, 6 runs each: 3 and 6 captures left open, all exit 0 (before: 134 and a
hang). Test: `tests/test_capture_exit.py`.

Two more holes, found on the next Linux run (still hung): the handler was registered only by
`load_soundcard`, so a stream made from a device got another way never registered it; now
`_hook_exit` runs from `_LoopbackStream.__init__` too, once soundcard is in `sys.modules`. And a
pump that will not leave `record` after the join still deadlocks soundcard's drain: then
`_close_open_streams` takes `soundcard.pulseaudio._pulse._shutdown` off the exit list
(`atexit.unregister`). It only drains and disconnects; the OS closes the socket at exit.

## Who holds the stream (2026-12-26)

Opening a device takes a moment, and `set_source`, `next_source` and the default-output follower each start a new
session (`_session`) on a thread of its own while the last one may still be opening. `_stream` therefore has one door:
`_keep(stream, session)` puts a stream there under `_own` if its session is still the current one, and closes whatever
loses. `_close` takes the stream out under the same lock before it stops it. `_shut` closes a stream even when stopping
it raises.

A stream dropped without a close is not a leak but a crash: PortAudio's own thread keeps calling the cffi callback after
Python has freed it. Windows says access violation, and no `except` sees it.
