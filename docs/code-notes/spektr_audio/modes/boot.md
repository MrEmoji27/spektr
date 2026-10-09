# `spektr_audio/modes/boot.py`

**Boot**, rebuilt 2026-10-03 (the user: "the boot needs an overhaul"). The old Boot typed a
loop of fake log lines and barely listened. This one boots a PC in four acts, each driven by
the music, then reboots on a drop.

## The admin

`ADMIN = "zemo"` (the user's name, asked for 2026-10-08). POST lists an Administrator device,
the log starts `Session 1 of user zemo` (last of `SERVICES`), htop's USER column is `zemo` for
every process except the kernel worker and Xorg (`ROOT_PIDS`), and the reboot stops the
session. Bootleg reuses `ADMIN`.

## The acts

1. **POST.** A BIOS screen. The memory count climbs at a rate set by energy and drive, up to
   1 GB (`POST_MEMORY_K`). Then one device line per beat, and the lines are live readings:
   the tempo, the key, the drums, the band count, the screen size and theme. The Energy Star
   corner is the spectrum in twelve bars.
2. **Loader.** A boot menu. "Executed automatically in 3s" counts down one beat a second,
   then a progress bar fills an eighth a beat, faster when loud.
3. **Log.** systemd lines, `[  OK  ] Started ...` one a beat, the services named after
   spektr's own parts. Onsets add kernel lines with real numbers: onset strength, the loudest
   band, the drums, the key and its confidence, the tempo and beat. Silence prints a WARN.
   After 22 beats (`LOG_LINES`): htop.
4. **Top.** An htop. The CPU meters are the bands (two columns when the screen is 70 or
   wider), shaded low to high like htop's. Load average is energy on 1, 5 and 15 second
   clocks. The process list is the analysis: kick.d, snare.d, hihat.d, the band ranges, the
   onset detector, the beat tracker, the key finder, and twelve `chroma.<note>` processes,
   one per pitch class. It re-sorts every frame, so the busiest part of the music climbs to
   the top. TIME+ adds up each one's share.

After 40 s in htop (`REBOOT_AFTER_S`), a hard onset with drive over 0.5 and no quiet
before it halts the machine: four `Stopped` lines, a white flash, and POST again. After
150 s (`REBOOT_MAX_S`) it reboots anyway.

## Clocks

Beats come from the tracker: a beat is `beat_phase` wrapping. With no tempo a quiet clock
ticks every 0.5 s (`QUIET_BEAT_S`), so every act still runs in silence; the audit counts
Boot as a mode that animates by itself. Everything is a function of `ctx.t`, `ctx.dt` and a
seeded generator, so the golden fingerprints are stable.

## Sizes

Under 40 x 10 there is no room for a screen of text, so Boot draws htop's meters only, one per
row (`_compact`). That is also what a banner shows. Text is clipped at the edges, never
wrapped.

## Colour

Four levels (`DIM`, `TEXT`, `BRIGHT`, `HOT`) through the theme ramp; odd rows are 8% dimmer,
the scanline look the old Boot had. New log lines glow for 0.6 s.

## Cost

0.6 to 1.2 ms a frame at 80 x 24 to 160 x 40. Against the median mode in `tests/bench.py` it
sits where the old Boot did (0.21x beside Bars at 0.28x, against a recorded 0.13x and 0.17x),
so the baseline was left alone.

## The panel under htop's summary (2026-10-04)

The user, with a screenshot of the htop screen: "we need to fill in the bottom right space in the boot
mode, take Evangelion and Akira as your reference." With two meter columns, the right half under the
Tasks/Load/Uptime/Tempo lines was empty down to the F-keys. `_panel` fills it (only when it is at least
36 wide and 11 tall), in box-drawing characters, all in the theme ramp:

- **spektr's own source**, the easter egg (the user, later the same day: "instead of the MAGI system
  why don't we create a div there and stream spektr's source code"). `_stream` types it out line by
  line in a box titled with the file's path, starting with `boot.py` itself and going on through the
  package. It types 40 to 360 characters a second by loudness, with a 14-character burst on every
  beat; finished lines scroll up, the line being typed has a blinking cursor. `_code_level` lights
  `def`/`class`/decorators hot, imports and returns bright, comments and docstrings dim. `_source`
  lists the files once (`rglob`); `_read` reads one only when the stream reaches it (cached, eight at
  a time), so entering htop costs no more than one file. A frozen build has no `.py` files: then it
  streams the loaded modules' docstrings. The window takes 60% of the corner's free rows, the graph
  the rest (none if fewer than two are left).
- **SYNC RATIO**: the level as a three-digit percentage, over a harmonics graph of three traces, one
  per band group, each swinging as far as its band is loud. The graph takes whatever rows are left.
- **PSY LEVEL** (Akira): a bar that climbs on a six-second clock with the level and flashes CRITICAL
  above 85%.
- A **hazard stripe** that steps along on every beat, EMERGENCY in the middle when it is loud and
  NOMINAL when not, flashing on the first beat of a bar.

`_top` takes the frame's beat count to drive it. Cost: about 2.5 ms a frame at 160x40, most of it the
graph's per-dot writes; the first htop frame, which lists the source files, up to 8 ms.

## Faster text and meters (2026-10-09)

Profiling Bootleg at 300x80 found two thirds of the frame in `boot._meter` and `boot._put`, writing
one cell at a time in Python, about 380 `_put` calls a frame. `_put` now writes a row slice from
`str.encode("utf-32-le")`; `_meter` writes its bars and tail as slices; `_column` draws a frame's
side in one assignment (Bootleg's window and side panel used two `_put`s a row). The golden
fingerprints did not move: the pictures are the same cells. Bootleg at 190x50: 1.76 -> 0.95 ms.
