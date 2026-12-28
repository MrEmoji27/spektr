<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/spektr-dark.png">
  <img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/spektr.png" width="96" alt="spektr icon" />
</picture>

<sub>logo by Roshan (RRDOJ)</sub>

**spektr**, a terminal spectrum analyser for whatever your speakers are doing.

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-00c853)](https://github.com/MrEmoji27/spektr/blob/main/LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20·%20Linux%20·%20macOS-546e7a)](#how-it-captures-audio)
[![Modes](https://img.shields.io/badge/render%20modes-93-ff6d00)](#modes)
[![Themes](https://img.shields.io/badge/themes-80-7c4dff)](#themes)
[![Built with Textual](https://img.shields.io/badge/built%20with-Textual-5e35b1)](https://textual.textualize.io/)

<img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/hero.avif"
     alt="spektr starting in Windows Terminal: the startup screen, the listening banner, then Lanterns" width="900">

</div>

Play music anywhere, from Spotify to a browser tab to a game, and spektr draws it in your
terminal. You do not point it at a file or sign in to anything. It listens to whatever your
speakers are playing.

**Ninety-three render modes. Eighty themes. 60 fps, or your display's.**

**Try it in your browser: [mremoji27.github.io/spektr](https://mremoji27.github.io/spektr/).** Nothing
to install. It is the real engine, the same Python, with seven of the modes and every theme. Play the
demo beat, share a tab, or pick a file. What you play stays on the page.

There is an Android build too: the same engine on a tablet, as an ambient display for your
desk. It has been tested on one device, an 11.2-inch 2560x1536 tablet, and it is made for a big
screen turned sideways. See [spektr on Android](#spektr-on-android).

**Like it? I make other things too: [see my portfolio](https://portfolio.mremoji47.workers.dev/).** A light web browser, a private
diary, and more.

## Install

> [!IMPORTANT]
> **Hotfix, 24 December 2026.** The first 0.7.0 downloads for Windows and Linux stopped seconds after they
> started: `No module named 'spektr_audio.platform.windows'`, or `.linux`. They were packed without one
> file. Our fault, not your machine. The files were replaced on 24 December 2026 at 10:28 UTC. New downloads are fine.
>
> **Got yours before that?** It still says 0.7.0, so the install line thinks it is up to date. Tell it to
> install again:
>
> ```powershell
> $env:SPEKTR_FORCE = 1; irm https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.ps1 | iex
> ```
>
> ```bash
> curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh | SPEKTR_FORCE=1 sh
> ```
>
> Took `spektr.exe`, the setup or the zip by hand? Download it again. pip, macOS and Android were never
> affected. Your settings stay.
>
> <details>
> <summary><b>The four swaps in between</b>, 24 to 26 December 2026</summary>
>
> **Linux file again, 24 December 2026 at 12:31 UTC.** Only the Linux download changed, and it still says 0.7.0. New in it:
> real pixels in kitty and Ghostty (`spektr --pixels kitty`), lyrics for videos playing in a browser, and a
> plain message when the lyrics site cannot be reached. Use the `SPEKTR_FORCE=1` line above to get it. Mac
> and pip installs get the same in the next version.
>
> **Windows and Linux files again, 25 December 2026 at 17:25 UTC.** All four, and they still say 0.7.0. New in them:
> a font that cannot show says why, in the font list and in the settings. The Windows files also get what the
> Linux file got the day before: lyrics for videos playing in a browser, and the plain message about the lyrics
> site. Use the `SPEKTR_FORCE=1` line above to get them.
>
> **Windows and Linux files again, 26 December 2026 at 04:56 UTC.** All four, still 0.7.0. Fixed in them: nothing
> covers the welcome question any more, and `q` quits from it. A notice while spektr closes no longer ends it with an
> error. Lyrics are found for a song called Brave. One wrong font style in the settings file no longer resets the
> rest. The same `SPEKTR_FORCE=1` line gets them.
>
> **And once more, 26 December 2026 at 06:19 UTC.** Leaving Christmas Tree closed spektr with an error:
> open the tree, wait a second, press `m`. Fixed. Changing the sound source quickly could close it too, and so could a
> tiny window with a list open. Fixed. All four files, still 0.7.0, same `SPEKTR_FORCE=1` line.
>
> </details>
>
> **Newest files: 28 December 2026 at 15:50 UTC. Get these.** On YouTube Music spektr could say "No lyrics found"
> for every song: it looked for the browser tab's name, "Song | YouTube Music". Fixed. On Linux, songs playing in Chromium
> have their title and lyrics. When the lyrics site refuses, spektr says that, not "no lyrics". All four files, still
> 0.7.0, same `SPEKTR_FORCE=1` line.
>
> **Installed with pip?** PyPI has the first 0.7.0, with the Christmas Tree error and without these lyrics fixes, until the next version. This puts the
> code as it is today over it:
>
> ```bash
> pip install --force-reinstall --no-deps https://github.com/MrEmoji27/spektr/archive/refs/heads/main.zip
> ```

> [!TIP]
> **Windows, one line, no Python needed.** Paste this into PowerShell:
>
> ```powershell
> irm https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.ps1 | iex
> ```
>
> It installs spektr in your user folder and puts it on your PATH and in the Start
> Menu. No admin rights needed. Run it again to update: the new one is checked before
> it replaces the old one, so a bad download cannot break the spektr you have.
> `spektr-uninstall` removes it and keeps your settings.
>
> The name plays while it works. At the end, press Enter to start spektr, or `n` to stop.
> To pick the folder, the version, or leave PATH alone, see
> [installer settings](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md#installer-settings).
>
> Or run it without installing anything: this downloads spektr next to you and
> starts it, and deleting the file is the uninstall.
>
> ```powershell
> irm https://github.com/MrEmoji27/spektr/releases/latest/download/spektr.exe -OutFile spektr.exe; ./spektr.exe
> ```
>
> You can also grab `spektr.exe` from the
> [latest release](https://github.com/MrEmoji27/spektr/releases) and double-click it. A
> black window opens with the visualiser in it. That is a terminal, and it is meant to
> happen. Windows may warn that it does not recognise the app: choose **More info**, then
> **Run anyway**. The build is unsigned because certificates cost money. There is an
> installer in the same release too. Installed spektr starts at once; the single
> `spektr.exe` unpacks itself first, about two seconds every time. For a quick start with no
> install, unzip `spektr-windows.zip` from the release and open the `spektr.exe` in it.

> [!TIP]
> **Linux or macOS, one line.** This installs spektr in `~/.local/bin` (the Linux
> binary, or from PyPI on macOS, see [docs/macos.md](https://github.com/MrEmoji27/spektr/blob/main/docs/macos.md) for what a Mac needs). On Linux it checks the new one before it replaces an old one. It tells you if an audio library is missing or `~/.local/bin` is not on your PATH. Run it again to update:
>
> ```bash
> curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh | sh
> ```
>
> **Linux, by hand, no Python needed.** Download the `spektr` binary from the
> [latest release](https://github.com/MrEmoji27/spektr/releases), then:
>
> ```bash
> chmod +x spektr
> ./spektr
> ```
>
> Run it from a terminal, because it is a terminal program. You also need your system
> audio libraries: `libpulse.so` (PipeWire provides it through `pipewire-pulse`) and
> PortAudio. Arch: `sudo pacman -S portaudio`. Debian and Ubuntu:
> `sudo apt install libportaudio2`. Fedora: `sudo dnf install portaudio`. spektr tells you
> if any are missing.
>
> The binary is built against glibc 2.28, so it runs on Ubuntu 18.10 and newer, Debian 10
> and newer, and Fedora 29 and newer. The Windows `spektr.exe` will not run on Linux.

**With Python 3.10+**, on Windows, Linux or macOS:

```bash
git clone https://github.com/MrEmoji27/spektr
cd spektr
pip install -e .
spektr
```

Or from PyPI, with whichever tool you use:

```bash
pipx install spektr-audio     # its own environment; the safest
uv tool install spektr-audio  # the same idea, with uv
pip install spektr-audio      # into the Python you are in
spektr
```

In a fresh environment on Windows:

```powershell
py -3.13 -m venv myenv        # or the version you have, 3.10 or newer
myenv\Scripts\python -m pip install spektr-audio
myenv\Scripts\spektr
```

The command is `spektr`; `spektr-audio` runs the same program, for when another tool has taken the short name. `pipx` and `uv tool` give spektr an environment of its own. Plain `pip` is fine too, with one rare catch: an unrelated logging package on PyPI is also called `spektr`, and if both are pip-installed into the same environment they overwrite each other's files. The chance of that is very low, and `pipx`, `uv tool` and the installers above avoid it entirely. To update later: `pipx upgrade spektr-audio`, `uv tool upgrade spektr-audio` or `pip install -U spektr-audio`.

If pip says `from versions: none`, your Python is older than 3.10. If it dies with `metadata-generation-failed` while building numpy, you are in Python 3.13t, the free-threaded build; use the normal one, `py -3.13`. If a school or work PC says `Access is denied` or deletes `spektr.exe`, it does not let you run downloaded programs. All three have a way round in [docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md#installing).

> [!NOTE]
> The package is `spektr-audio`, because `spektr` on PyPI belongs to an unrelated
> project. The command is still `spektr`.

## Modes

> [!WARNING]
> **Flashing light.** Some modes flash a large part of the picture more than three times a second when
> the music is fast. If flashing light can start a seizure for you, leave these alone: Arcs, Bars, Bricks, Chladni Extreme, Chladni Flow, Columns, Dither Storm, Dither Storm Extreme,
> Flame, JP LED Wall, Ladder, Mirror, Pulse, Radial, Scatter and VU.
> The others can flash too: we measured this on a few songs, nobody certified it. Shuffle picks from all
> of them, so make a loadout (`l`) of the ones you trust first. The setting **react to: beat** does not
> make a mode calmer.

<img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/modes.avif"
     alt="twelve modes in turn, each in its own theme" width="900">

<sub>Lanterns, Skyline, Lighthouse, Breakers, Static Shooting Star, Star Trails, Supernova, JP Bars,
JP Pulse, JP LED Wall, JP Stack and JP Sequencer. Pixels and glow on, Windows Terminal.</sub>

Press `v` for a picker that previews each mode live as you arrow through it, and `/` to
filter. They are listed here in the order the picker cycles them, down the left
column and then the right.

| | | | |
|---|---|---|---|
| **Bars** | the classic, bars with peak markers | **Lyric Gonio** | the goniometer's beam writes the line being sung, shaking with the music; between lines the figure plays, a kick echoes the words |
| **Bricks** | chunky, no partial cells | **Lyric Gonio Hollow** | Lyric Gonio turned inside out: the words are hollow, the beam runs round them and the figure plays all around |
| **Columns** | gapless, interpolated across the full width | **Lyric Rain** | the song's lines fall down the screen, each waiting in the middle, bright and swept, until it is sung; any script; frozen while paused |
| **Ladder** | segmented LED stack | **Spectro** | scrolling waterfall, frequency up, time across |
| **Mirror** | grows out from the centre line | **Plasma** | solid colour field, warped by the spectrum |
| **Readout** | scrolling numeric ticker, band levels as plain digits | **Chladni** | vibrating-plate figure that snaps between real resonances |
| **Stereo** | per-band L/R meters, mirrored from centre | **Chladni Flow** | the same plate, melting continuously from one figure to the next |
| **Wave** | smoothed waveform | **Chladni Extreme** | the plate driven past its modes, morphs and escalates |
| **Scope** | trigger-synced oscilloscope, the trace holds still | **VFD** | vacuum-fluorescent bargraph with phosphor afterglow |
| **ECG** | scrolling trace, like a heart monitor | **Needle** | analogue VU, one sweeping needle, one red zone |
| **Strings** | plucked strings, bowed by their own band | **VU** | big L/R LED meters with peak hold |
| **Helix** | two strands rotating, split by true L/R phase | **Kaleidoscope** | radial mirror symmetry, the wedge count follows the spectrum |
| **Gonio** | stereo phase scope with a phosphor trail | **Dither** | the spectrum printed as a newspaper halftone |
| **Gonio Beat** | Gonio on the beat: a kick punches the trace out and echoes of its own shape ripple away | **Dither Storm** | the same crosshatch, but moving, each band drives its own wave, and beats throw rings through it |
| **Scatter** | density sparkle, thicker where it's loud | **Dither Storm Extreme** | Dither Storm with nothing holding it back, hits pile up and a dense passage blows the field to white |
| **Flame** | fire, licking upward from each band | **Valentine** | a heart that beats with the track, trailing smaller ones upward |
| **Pulse** | radial pulse with shockwaves | **Locket** | an outlined heart, pulsing rings of hearts outward on the beat |
| **Arcs** | hollow rings, one per band, pushed out by level | **Locket Beat** | the locket heart, sending out a steady stream of rings, bright on every beat |
| **Bubbles** | bubbles from the low end, popping at the top | **Maelstrom** | a real fluid sim, stirred by the music |
| **Radial** | the spectrum wrapped into a circle | **Vinyl** | a record whose grooves light up as a radial spectrum |
| **Sonar** | one sweep, not the whole spectrum, returns fade like a scope | **Rain** | rain on the glass, falling harder when it's loud |
| **Orbit** | bodies on real elliptical orbits; loud bands swing out | **Snow** | snowfall in three planes, gusting and lying in drifts |
| **Fireworks** | beat-triggered launches, bursts, and fall | **Ember** | a coal bed burning by band, sparks off the hot spots |
| **Dune** | sand piles up by band, avalanching past a threshold | **Lanterns** | a lake at night for music with no words: each melody note sends a lantern up from the shore, the chord warms the sky |
| **Murmuration** | a flock wheeling and scattering with the beat | **Skyline** | a city across the water at night for music with no words: each melody note lights windows, the beat blinks the tower lights, the chord warms the sky |
| **Retro** | sunset grid, with the spectrum as the horizon | **Lighthouse** | a lighthouse over a night sea for music with no words: the beam turns once a bar and flashes on the beat, each melody note puts a ship's light on the horizon |
| **Auroras** | a light ribbon whose lower rim rides the spectrum | **Static Shooting Star** | a night sky over a ridge for music with no words: each melody note sends a meteor across, high notes high, and the chord glows behind the hills |
| **Keys** | a lit keyboard; struck bands scroll away as notes | **Breakers** | a beach at night for music with no words: rollers come in from the horizon and break on the downbeat, each melody note is a glint on the water, the chord lights the moon's path |
| **Band** | a little band playing what the onset detector hears: every kick, snare and hat lands on the kit | **Accelerando** | a plain under a turning sky: a day a minute to ordinary music, racing on fast songs (a drop sends days past in streaks); the sundial's shadow sweeps like a clock hand |
| **Boombox** | ASCII art that plays: a boombox in characters picked by their shape; kicks punch the cones and hop the box, the tape turns. No music, and it is a still picture | **Night Train** | a train window at night: a telegraph pole flashes past on every beat and the rail joint jolts the view, every melody note lights a window in the village on the hills, a drop sends a train past |
| **ASCII Orb** | a ringed globe turning in space, all in ASCII: kicks swell it and throw shock rings, the spectrum bulges its rim, the bass widens the ring. It never stands still | **Spider Lily** | red spider lilies on a riverbank at night: every melody note unfurls a flower, every beat rolls a sway through the field, a drop lifts petals into the sky |
| **Tunnel** | flying down a pipe, ribbed by the beat | **Higanbana** | one big red spider lily that opens when it comes up, then the music is its light: loud lights it full, every beat runs a wave of light up the stem and out to the anthers |
| **Tunnel In** | rings thrown out of the centre on the beat, rushing past you | **Christmas Tree** | a giant Christmas tree, lit from the star down when it comes up: every melody note lights its bulbs, the chord warms the tree, every beat runs a wave of light up to the star and it flares |
| **Crosscurrent** | two streams in one spinning tunnel, round rings rushing out, octagons drawn in, sparking where they cross; the turn speeds up with the tempo and a busy track, and spokes strobe on the beat | **Shooting Star** | a night sky: slow meteors with long trails, a cluster of them on the big hits |
| **Riptide** | two currents of wave lines: the kick drives one, the hats the other, the snare bends them all | **Constellations** | beats draw lines between fixed stars; the figures fade like film |
| **Twin Storms** | two whirlpools, flung wide and whipped round on every beat, trading streams across the middle; past 124 bpm they join into one infinity loop | **Star Trails** | a long exposure: the sky turns and leaves its arcs behind |
| **Arc Storm** | lightning: the kick strikes the low arcs, the snare the middle, the hats the top, a bolt every bar | **Supernova** | a mostly dark sky, waiting for the one hit worth a catastrophe |
| **Shatter** | glass: the kick blows it apart, the snare cracks it, a build fills it with cracks, the drop breaks it | **JP Bars** | a segmented LED meter whose crest peels off and rises, with peak lamps that hold and drop |
| **Falling Bricks** | a board of falling blocks that plays itself: a piece locks in on every beat, and kicks and snares choose the shape | **JP Drift** | the meter's top bulb holds where the bar peaked, then falls after it |
| **Falling Bricks Wide** | four boards merged into one wide well, four pieces in the air, landing on different parts of the beat | **JP Stack** | the meter on the floor, its bars built by bulbs that drop in from the top and stack up |
| **Warp** | starfield, accelerating with the music | **JP Pulse** | the meter bent into a ring, a spoke of bulbs per band, flashing and chased on every hit |
| **Matrix** | digital rain, falling faster when it's loud | **JP Sequencer** | a grid of light-up pads: every drum plays its own light show across it |
| **Boot** | a PC booting to the music: BIOS, boot menu, service log, then a live htop | **JP LED Wall** | a DJ pad grid: square pads lit together on the beat, in rings, frames, crosses and wipes |
| **Lyrics** | the song's words scrolling as they are sung, like the streaming apps, looked up by title and artist | **JP Chords** | a synth's chord display: the chord it hears in big letters, lit on a keyboard |
| **Lyric Line** | only the line being sung, as big as fits, in a font you pick (spektr's pixel blocks or one of 21 FIGlet and TheDraw fonts), lit as it is sung; the backdrop, black or faint spectrum bars, is a setting | **JP Panel** | a drum machine's front panel: sixteen pads, a running light, and the drums lighting the pads they land on |
| **Bootleg** | a netrunner's terminal: the line cut out of a live log in big letters, the word being said on fire, the spectrum in a side panel, its own jack-in boot | **JP Tracker** | the song scrolling past like a tracker: the notes on top, the drums in their lanes, the beats marked |
| **TTY** | the song played in a bare terminal: the cursor types the line being sung, big, as it is sung; then it moves up, and the three before it dim |  |  |

The nine **JP** modes are inspired by Japanese audio hardware. They print no labels, scales or
clocks. A meter does not need words. The one thing spelled out is the chord in **JP Chords**, because
that is the picture.

Four are the LED level meter of a car stereo or an equaliser: bars of bulbs in three colour zones, low,
middle and top, with the unlit bulbs as faint dots behind them. What differs is what a bar does when it
moves:

- **JP Bars**: when a bar falls, its top bulbs break off in one block and rise. A peak lamp holds where
  the bar was, then drops.
- **JP Drift**: when a bar falls, its top bulb stays up for a moment, then drops after it and lands on it.
- **JP Stack**: bars are built, not drawn. Bulbs fall in from the top and pile up, so a bar arrives about half
  a second after the sound. That is on purpose.
- **JP Pulse**: the meter bent into a ring, one spoke a band. Every hit flashes the rim and sends a wave of
  light round the ring, and the ring turns faster when the music is loud.

Five are music machines, and the song plays them:

- **JP Sequencer**: eight by eight pads. A kick sends a ring out from the centre, a snare throws a cross,
  then an X, a hat blinks a few pads, and a new bar opens a square from the middle.
- **JP LED Wall**: a DJ controller's pad grid, like a Launchpad. The pads light together, in step, in
  whole-grid shapes (rings, frames, a cross, an X, wipes, a checker) over a level meter. The shapes
  change with the part of the song.
- **JP Chords**: the chord it hears in big letters, its notes lit on a keyboard. The root is the brightest.
- **JP Panel**: a drum machine's sixteen steps, one bar long. A light runs across them, and each drum
  lights the pad it lands on.
- **JP Tracker**: the song scrolling by, the newest at the right edge. Twelve lanes of notes on top, hat, snare and kick
  under them, a line at every bar.

They do not guess. No clear chord, and JP Chords shows a dim N.C., no chord. Not sure where the bar
starts, and JP Tracker draws no bar line.

JP LED Wall flashes: see the warning above. JP Stack and JP LED Wall are not on Android.

**Shooting Star** opens a *cosmos* group, and it is built on a different
bargain from everything above it: the picture is mostly empty and mostly
still, and the music arrives as events rather than as a level being redrawn.
The meteors come from a drifting **radiant**, the point a real shower appears
to diverge from, and each one leaves a trail that lingers and thins out behind it. Silence gets one
now and then, lo-fi a single gentle one, a hard hit a cluster: a lead and a spray of small ones.
They take their time: slow heads, long trails, seconds between them.
About one in eight is the rare one: a brighter trail, and it burns out in the sky with a twinkle.
Three more share the group: **Constellations** grows figures by drawing one line per
beat, **Star Trails** turns slowly round a fixed pole while its arcs build up, each
ring brightening with its own part of the spectrum, and **Supernova** spends its whole budget on rare, hard hits:
a shell that expands for five seconds and a core that glows on after it.

**Riptide**, **Twin Storms**, **Arc Storm** and **Shatter** are the *wild* group:
as wild as **Crosscurrent**, without the tunnel. Each one runs two things against
each other and lets the music collide them: two currents of lines, two storms,
lightning across the whole screen, glass that breaks where a hit lands. They play the drums:
a kick, a snare and a hat each do their own thing, the bar sets the big moments, and they build
with the song and break wide open at the drop.

The wild group (those four and the two brick modes) and Crosscurrent slam on every beat, for
rave, EDM, acid and metal: the picture punches out from the middle and its lit cells flare up the
theme's ramp, harder on the downbeat, hardest on a drop, spent inside a third of a beat so the
next lands clean. The four are struck with a jolt to the side; the falling-block boards do not zoom, so
they stay readable, and flare and bump a row. Crosscurrent hits hardest: every beat also throws
its tunnel forward, kicks its spin and runs a sweep round its spokes. The beat comes from the
beat clock. It is motion and a few steps of colour, never a whole-screen flash.

Vinyl, Rain, Snow, Ember, Lanterns, Skyline, Lighthouse, Static Shooting Star, Breakers, Accelerando,
Night Train, Spider Lily, Higanbana and Christmas Tree are the lofi group, a
shared *look* (warm objects, soft edges, nothing strobing) rather than a
shared reactivity budget. Each one maps real band data into its geometry,
so what the music changes is what the object is doing, not just how bright
the picture is.

Boombox is ASCII art that plays. A boombox drawn in plain characters, each one picked by its
shape, so an edge comes out as `/`, `_` or `|` and not as mush. A kick punches the cones, hops
the box and sends arcs of sound out of its sides. The tape turns while there is sound, faster
when it is loud. Four dials follow volume, bass, treble and balance; the tuner's needle sits on
the loudest note; the level display shows the spectrum; the play key is down. Stop the music
and it is a still picture: nothing on it moves. Desktop only.

ASCII Orb is the moving one. A ringed globe turns in space, drawn in plain characters: the face
shaded from `@` down to `.`, the rim and the ring cut in `/`, `_` and `(`. A kick swells the
globe, flares its rim and throws a shock ring out across the stars. The spectrum bulges the rim,
low notes at the bottom, high at the top. The bass widens the ring. With no music it keeps
turning slowly. Desktop only.

Lanterns is for music with no words: classical, instrumentals, lofi beats. A lake at night,
mountains against a glowing horizon, a moon, the water giving it all back. Each new melody note
(the note rising above whatever has been sounding a while) sends a paper lantern up from the
shore, placed by its pitch, C on the left to B on the right, as big and bright as it was loud. The
chord under it warms the horizon; a clear beat swells the water. In silence nothing new rises,
and after a second and a half the night goes out too: the moon, the stars and the moonlit range
fade, and only the ridges and their reflection stay. The music brings them back.

Skyline is the second scene for music with no words: a city at night, seen from the road. Three
rows of buildings under a thin moon, the towers in the middle row. Each new melody note lights
windows, low notes on the left of town, high notes on the right, and they go out again slowly.
The beat blinks the lights on the tall towers and shoves the traffic along the road; loud music
drives it faster. The chord warms the sky behind the roofs.

Lighthouse is the third: a light on a headland over a night sea. The lens turns once a bar, so a
beam swings through you on the downbeat and again half way, and the lamp flares each time. With
no bar to follow it turns once in eight seconds. Each new melody note puts a ship's light on the
horizon, low notes far out and high notes close in, its light lying on the water. The downbeat
throws spray off the rocks, loud music raises the sea, the chord warms the horizon.
Static Shooting Star is the fourth: the Shooting Star sky standing over a ridge of hills. Every
melody note sends a meteor across, high notes high and low notes just over the hills, the chord
glows behind the ridge and the beat swells that glow.
Breakers is the fifth: a beach at night, the moon half out of the sea. A roller leaves the horizon
on every downbeat and reaches the sand four bars later, so it breaks on a downbeat too; its foam
runs up the sand and slides back. Each melody note is a glint on the water, low notes left, high
notes right. The chord lights the moon's path. With no bar to follow the sea comes in on its own.

Accelerando is the sixth, and the music is its clock. A plain, a stone pillar, a dial round its
foot. Every beat moves time on a step: the sun jumps along its arc and the pillar's shadow ticks
round the dial like a clock hand. Loud parts take bigger steps. A build hurries time; a drop sends
whole days racing past, the sun drawn out into its arc and the stars into rings round the pole;
when the rush is spent time runs on to a new dawn and settles. Each frame is a short exposure, so
light is averaged and nothing flashes however fast the days go. The chord warms the horizon. In
silence time stops. On Android the GPU draws it.

Night Train is the seventh: the view from a train window at night, the frame's rounded corners
round it. The moon stands still; mountains crawl, the moonlit hills and their village go by a
little faster, a black wood of firs faster again, and a telegraph pole flashes through the middle
of the window on every beat, wires dipping and rising between them. Every beat the rail joint
jolts the view. Each melody note lights a window in the village, the house nearest its pitch.
The chord warms the horizon; the moon lights the slopes facing it, and snow on the high peaks. A
drop sends a train past the other way: an engine, then carriages of lit windows with people in
them. In silence the train slows to a stop.

Spider Lily is the eighth: red spider lilies, higanbana, on a riverbank at night. A big moon over a
slow river, its light broken into slices on the water; now and then the current carries a fallen
flower past. A line of tiny lilies along the far bank, a field of them on the near one, and twelve
buds, one for each note: every melody note unfurls its bud, C on the left to B on the right, six
petals curling back and a crown of stamens sweeping out, and the flower stays open a while before
it folds. Big blooms stand in front. Every beat rolls a sway through the field from left to right
and the stamens pulse; a drop throws a gust that bends them all and lifts petals into the sky. The
chord warms the moon and the far bank. In silence the field stands still. On Android the GPU draws it.

Higanbana is the ninth: one red spider lily, big, drawn in 3D. When it comes up a closed bud
swells and opens over eight seconds: seven florets turn out from the top of the stem, their
petals peel back and curl, their stamens unfold, long and sweeping up to the anthers. Then it
holds still, and the music is its light. Loudness takes it from a dim ember to full red; every
beat runs a wave of light up the stem, through the petals and out along the stamens, flashing at
the anthers. In silence it glows faintly. Come back to it and it opens again. On Android the GPU draws it.

Christmas Tree is the tenth: one giant fir, dressed for Christmas, built in 3D and drawn as lines.
Twenty-eight tiers of drooping boughs, every bough and twig set with needles; a string of lights
and a bead garland swagging round it; baubles, shaded, some banded; a faceted star on top; five
wrapped presents in the snow at its foot. Snow falls in three depths, and now and then on a strong
downbeat or a drop a shooting star crosses the sky.
With no music the tree stands dark. When the music starts it is lit from the star down over six
seconds, then the music is its light. Every melody note
lights the bulbs of its pitch class, and they flare and fade. The bulbs go round the circle of
fifths along the string, so a chord lights neighbours and a tune hops about the tree. The chord
and the loudness warm the whole tree and keep the bulbs softly on. Every beat runs a wave of light
up from the presents to the star, and the star flares and throws out rays when it gets there, the
downbeat hardest. A drop lights every bulb. In silence it goes dark again: bulbs, star and boughs;
the snow keeps falling. On Android the GPU draws it, and there the tree keeps an ember in silence,
so the preview before capture shows it.

A ninety-fourth entry, **None**, is registered as the off switch, it draws nothing.
That is why the test output counts 94 against the ninety-three listed here, and 106
in total, because the twelve subcell variants below are registered whether or not
the setting that offers them is on.

### Subcell variants: `(o)` and `(q)`

<img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/chladni.gif"
     alt="the Chladni family, drawn with subcell glyphs" width="900">

<sub>Chladni Extreme with the theme picker open.</sub>

Twelve modes have a second version drawn with subcell glyphs, which split one text cell
into eight or four pieces instead of treating it as one block. A curve then lands inside a
cell rather than on its edge, which is the difference between a curve and a staircase.

They are off by default, because they need a font with Unicode 16 octants. Open settings
with `c` and turn on **subcell modes** to add them to the `v` picker. `spektr --glyph-test`
shows in two seconds whether your terminal can draw them.

| variant | what the extra resolution buys |
|---|---|
| **Scope (o)**, **ECG (o)**, **Sonar (o)**, **Radial (o)** | the trace becomes a continuous stroke instead of separated dots |
| **Plasma (o)**, **Chladni (o)**, **Chladni Flow (o)**, **Chladni Extreme (o)** | nodal lines and gradients resolve between cells rather than on them |
| **Kaleidoscope (o)**, **Kaleidoscope Ultra (o)** | mirror seams stop landing on cell edges |
| **Valentine (o)**, **Maelstrom (o)** | the rim of the shape gets four times the vertical resolution |

The suffix says **which glyphs the mode is drawing with**, and that is a
setting rather than a property of the mode, the **subcell shape** row in
Settings switches all of them at once:

- **`(o)`, octants.** 2x4 pieces per cell, from Unicode 16. The default, and
  what the modes are designed around. Needs a font that has them; run
  `spektr --glyph-test` and you will know in two seconds.
- **`(q)`, quadrants.** 2x2 pieces, from Block Elements, which every terminal
  font has had for decades. The fallback that always works.

So the same mode shows as `Chladni (o)` or `Chladni (q)` depending on that
setting, and both spellings are accepted anywhere a mode is named. Quadrants
are **not** a downgrade in speed, they are faster on the smooth field modes
and slower on the silhouette ones. Pick by what your font can draw.

At a normal terminal size the variants cost about what the originals do. Only
at a maximised window on a large screen does the difference show, and the
heaviest of them is Chladni Extreme.

Still frames of a few of them, straight from the render path: **[docs/gallery.md](https://github.com/MrEmoji27/spektr/blob/main/docs/gallery.md)**.

## Real text lyrics

On Windows, with pixels on sixel, **Lyrics**, **Lyric Line** and **TTY** write real text, like the
Android app. Every script is shaped. Pick a **lyric style** on the lyrics page: clean, bold,
rounded, serif, handwritten, pixel or terminal. spektr takes the face that fits the song's
language: rounded is Baloo for Hindi, Bengali, Gujarati, Punjabi, Malayalam and Odia, and
pixel draws Japanese in DotGothic16, dots for kana and kanji. Lyrics and Lyric Line take every style. TTY has its own **tty style**: pixel, clean or
terminal. The Android app has the same styles on top of its font sheet, the same faces. **Lyric size** goes from normal to huge. Terminal is
the terminal's own letters, and what other terminals and systems always use. A new install starts with
pixels on text, so fonts do not show until you set it to sixel; the font list says so at its top.

**Your own fonts.** Put a .ttf or .otf file in the `fonts` folder inside spektr's config folder
(on Windows `%APPDATA%\spektr\fonts`), then press **Shift+F** on a lyric mode: it is listed under the
styles by its name. Lyrics and Lyric Line take any font; TTY takes only one with every letter the
same width. The font list warns over itself what the mode leaves out, your own fonts by name.
The help (`h`, last page, "your own fonts") says the same and lists the fonts it found.

**Free fonts, from inside spektr.** The last entry of the Shift+F list is **get more fonts…**: all
2,041 Google Fonts families, searchable. Stop on one and it is fetched and shown on the lyrics at
once; **Enter** keeps it in your fonts folder, **Esc** drops it and puts your font back. **Delete**
on a downloaded font, in either list, removes it again. Every one is free (OFL, Apache 2.0, Ubuntu
licence). Google is asked for the font by name and sees your address, as with any web page that
loads a font; nothing else is sent, and nothing at all until you open that list. TTY lists the
monospaced ones. The Shift+F card also looks after them: **Tab** jumps between styles, yours and
free; yours shows each font's size; **Ctrl+O** opens the fonts folder; **Ctrl+X** twice removes
every downloaded font (your own files stay).
A line in a script the font has no letters for is written in clean.

**Indian scripts and Arabic** get a free face each, shipped with spektr (Mukta, Hind, Baloo,
Manjari, Noto Sans Sinhala, Cairo), the same ones the Android app uses. In Lyric Line with the
terminal style, such a line is drawn by spektr in its face, not handed to the terminal.

## Themes

<img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/themes.gif"
     alt="arrowing down the theme picker, the picture recolouring live" width="900">

<sub>The `t` picker recolours the running picture as you arrow through it.</sub>

The first time spektr starts it picks one of the dark themes at random and asks, once, whether
you want to try the settings its maker runs every day. Eighty themes are built in and preview live from the `t` picker: `classic`, `gruvbox`,
`catppuccin` (+`-latte`), `dracula`, `nord`, `tokyo-night` (+`-day`), `rose-pine`,
`everforest`, `kanagawa`, `ayu-mirage`, `monokai`, `solarized`, `nightfox`, `oxocarbon`,
`miasma`, `osaka-jade`, `ristretto`, `flexoki-light`, `nightfly`, `material`, `gotham`,
`oceanic`, `gruvbox-light`, `hackerman`, `ember`, `ethereal`, `synthwave`, `blade-runner`,
`nostromo`, `plasma`, `viridis`, `ice`, `vaporwave`, `infrared`, `deep-sea`, `magma`,
`matte-black`, `vantablack`, `rainbow`, `phosphor-amber`, `sakura`, `toxic`, `copper`,
`polar`, `bubblegum`, `hot-pink`, `ruby`, `emerald`, `sapphire`, `amethyst`, `citrine`,
`tangerine`, `indigo`, `cerulean`, `ultramarine`, `ultraviolet`, `fuchsia`, `magenta`, `coral`, `forest`,
`olive`, `mocha`, `peach`, `lemon`, `lavender`, `pearl`, the light ones `solarized-light`, `rose-pine-dawn`, `github-light`, `one-light`, `everforest-light`, `ayu-light`, `kanagawa-lotus`, `dayfox`, `modus-operandi`, `papercolor-light`, `light-owl`, `alabaster`, plus `auto`, which builds a ramp from whatever Textual theme your
terminal is wearing.

`christmas` belongs to one mode. It shows at the top of the `t` picker only while Christmas Tree
is on screen, and it is on there unless you pick another theme for the tree: green boughs, red
bulbs, a gold star and garland, baubles and presents each in their own colour, white snow. The
deck, the banners and every other mode keep the theme you picked. Pick another theme while the tree
is up and the tree takes that one; pick `christmas` again to give it back its colours.

`rainbow` is animated. Its colours drift sideways in time, and the loop closes on itself so
there is no seam to jump at. It keeps each mode's light: a dim star stays dim and the moon stays
bright, each in its column's colour. The flowing modes (Plasma, Chladni, Dither, the hearts, the
wild rides) instead run the whole loop through the picture.

Two details matter more than they sound. Gradients are blended in linear light instead of
straight sRGB, so the middle of a ramp does not go muddy. And the background is painted
with the theme's own colour, so a dark theme is dark whatever your terminal is set to.

### Custom themes

Drop a TOML file in `~/.config/spektr/themes/`, or `%APPDATA%\spektr\themes\` on Windows.
The filename becomes the theme name. Press `r` to reload without restarting.

```toml
# ~/.config/spektr/themes/solarized.toml
low    = "#859900"   # bottom of the spectrum ramp
mid    = "#b58900"
high   = "#dc322f"   # top
bg     = "#002b36"
fg     = "#839496"
accent = "#268bd2"
```

cliamp's `green`, `yellow`, `red` and `bright_fg` names work as aliases, so its themes port
across unchanged.

### Your own Lyric Line fonts

Drop a FIGlet font (`.flf`, or a TOIlet `.tlf`) or a TheDraw font (`.tdf`) into
`~/.config/spektr/fonts/`, or `%APPDATA%\spektr\fonts\` on Windows, and press `r`. It shows
up on Lyric Line's Shift+F card under **letters**, named after the file and marked (yours):
`retro_block.flf` becomes "Retro Block (yours)". No code, no restart.

Where to get them: [patorjk.com's generator](https://patorjk.com/software/taag/) (every font it
shows is a `.flf` file in its source), the [FIGlet font database](http://www.figlet.org/fontdb.cgi),
and the TheDraw archives the BBS scene left behind. Zip-compressed FIGlet files work as they
are. Two rules: the font needs letters (a font of only symbols is skipped), and a file over
4 MB is not read. `spektr --list-fonts` shows every font,
the folder spektr reads, and any file it skipped with the reason.

### Glow

The Android app lays a glow over the picture. A terminal can too, if it runs a shader: spektr
ships one for **Windows Terminal** and one for **Ghostty**. Turn it on in settings (`c`), **glow**:
spektr puts the line into the terminal's own settings (backed up first) while it runs and takes
it out when it quits, so your shell never glows. Windows Terminal shows it at once; Ghostty on its
next config reload. In the lyric modes Windows Terminal's glow pulls in tight (7 px, not 16), so
a line never glows into the one under it; the screen may blink once as it switches. If spektr
crashes, the next start takes it out, or `spektr --glow-off` does. To do it by hand,
`spektr --glow` prints where the shaders are and the one settings line that loads each:

```
"experimental.pixelShaderPath": "C:\\...\\spektr_audio\\shaders\\glow.hlsl"   (Windows Terminal, in a profile)
custom-shader = /.../spektr_audio/shaders/glow.glsl                                (Ghostty)
```

<img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/looks.webp"
     alt="Skyline four ways: text, text with glow, sixel, sixel with glow" width="900">

<sub>Skyline, `blade-runner`. Top: text cells, without and with glow. Bottom: real pixels
(sixel, see below), without and with glow.</sub>

Try it on Star Trails: a long exposure of the night sky, every arc softly lit. It is at its
best on an OLED screen, where the black between the stars is true black, and it looks just as good
on an ordinary IPS or VA panel. The terminal draws it on the GPU, so spektr pays nothing for it.

Where it works: **Windows Terminal** on Windows, and **Ghostty** on Linux and macOS. Where it does
not: Kitty, Alacritty, WezTerm, GNOME Terminal, Konsole, iTerm2, Terminal.app and the old Windows
console (conhost) have no way to load a shader, so there is no glow in them; the setting says so. Reach, strength and what glows
are four `#define`s at the top of each file. It lights every bright colour on screen, so it is
for dark themes; on a light one, leave it off. The shader applies to the whole profile, so give
spektr a profile of its own if you do not want your shell glowing too.

## Plugins

Write your own visualiser and drop it in `~/.config/spektr/plugins/`. It appears in the `v`
picker beside the built-in ones, because it uses the same decorator and the same contract.

```python
# ~/.config/spektr/plugins/nightrider.py
import numpy as np
from spektr_audio.api import mode, pack_braille, cell_max

@mode("Nightrider", blurb="scanning eye, swept by the beat")
def nightrider(ctx):
    speed = 0.5 + ctx.range(0.0, 0.15) * 2.5      # lunges on the kick
    pos = (np.sin(ctx.t * speed) * 0.5 + 0.5) * (ctx.dot_cols - 1)
    x = np.arange(ctx.dot_cols)[None, :]
    y = np.arange(ctx.dot_rows)[:, None]
    band = np.abs(y - (ctx.dot_rows - 1) / 2) < ctx.dot_rows * (0.12 + ctx.energy * 0.25)
    glow = np.clip(1.0 - np.abs(x - pos) / (ctx.dot_cols * 0.18), 0.0, 1.0)
    field = np.where(band, glow ** 1.6, 0.0)
    return pack_braille(field > 0.10), ctx.ramp(cell_max(field))
```

You return codepoints and heat, never colours, so every plugin works with all eighty
themes for free.

> [!WARNING]
> **Plugins are Python and run with your privileges.** spektr cannot sandbox them and will
> not pretend to. A plugin does not run until you trust it by name, and it is checked by
> hash after that, so an edited file has to be trusted again. Read one before you trust it.

Manage them with `spektr plugins list`, `spektr plugins trust <name>` and
`spektr plugins untrust <name>`. The full contract, including what a mode is given each
frame and the mistakes that are easy to make: **[docs/plugins.md](https://github.com/MrEmoji27/spektr/blob/main/docs/plugins.md)**.

## Keys

<img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/settings.avif"
     alt="the settings panel opening over JP Sequencer, stepping down its rows" width="900">

<sub>Settings (`c`): every row changes the picture live, and says what it does underneath.</sub>

Press `h` for the guide: what to try first, every key, what each feature does. Now and then a short
tip drifts through the empty end of the footer; settings (`c`), **tips**, turns it off.

| Key | Action | | Key | Action |
|---|---|---|---|---|
| `v` | Visualizer picker, live preview, `/` filter | | `d` / `D` | Next audio source / back to the default |
| `l` | Loadout, which modes are offered at all | | `s` | Shuffle on/off, set what it cycles in `c` |
| `t` | Theme picker, live preview, `/` filter | | `[` `]` | Sensitivity down / up, or the words half a second earlier or later in Lyrics |
| `c` | Settings, frame rate, bands, sensitivity, gate, source page | | `g` `G` | Noise gate down / up |
| `m` / `space` | Next mode (`M` for previous) | | `r` | Reload themes and plugins from disk |
| `T` | Next theme | | `p` | Frame time and FPS |
| `F` (Shift+F) | Font of a lyric mode (Lyrics, Lyric Line, TTY), live preview | | | |
| `f` | Hide header and footer, full-screen visual | | `h` / `?` | Help, every key, what each thing means, and where your own fonts go |
| `q` | Quit | | `Ctrl`+`S` | Shuffle now: the next mode (and theme) right away, whether or not shuffle is on |

Mode, theme, frame rate, band count, sensitivity, gate, shuffle with its scope, and the
loadout are all remembered between runs.

> [!NOTE]
> **Lyrics sends two strings.** The seven lyric modes look the song up on
> [lrclib.net](https://lrclib.net) so they have something to draw. What goes out is the song
> title and the artist name, and only while such a mode is on the
> screen with the **lyrics lookup** setting in `c` (the **lyrics** page) turned on. That setting is off
> until you turn it on, or say yes to the maker's settings at the first start: they have it on. If the first answer is missing, one more request goes to the
> same server with the title cleaned of its extras. If lrclib.net has no timed words
> for the song, the same two strings go to [Kugou](https://www.kugou.com), then
> [Kuwo](https://www.kuwo.cn), [NetEase Cloud Music](https://music.163.com) and
> [QQ Music](https://y.qq.com), large music services with timed lyrics for many
> Indian, Korean, Japanese and Chinese songs. If none of them has any words at all,
> they go last to [JioSaavn](https://www.jiosaavn.com), for plain Indian lyrics. Still only
> those two strings, plus the song's length when your player reports it, so the right
> recording is picked. Answers are kept in memory while spektr runs and are gone when it quits. One thing
> is written down: a song that ended with no words goes into `lyrics-misses.txt` in spektr's settings
> folder, with the time, title, artist and length, so the miss can be looked into. That file never leaves
> your machine, and you can delete it. If nothing appears, the reasons and
> what to do about them are in [docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md#lyrics).

**No lyrics on Linux?** The screen says which of two things it is. "Waiting for the song title": your player does not
tell the system what it plays, or it is Chromium and your spektr is older than 28 December 2026. "No lyrics found" for
every song: the title is there and the lookup comes back empty. On YouTube Music that was a bug, fixed the same day.
Anything else: two commands find out why, in
[docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md#lyrics).

**Lyrics in the song's own script, in the terminal.** Press `c`, **lyrics script: Native
script**. This is for scripts a cell cannot hold: Hindi, Tamil, Bengali, Arabic, Persian, Thai and
the rest. On Windows with pixels on, spektr draws them itself, each script in its own face. Elsewhere
the terminal prints them as real text, and Arabic is joined and turned right to left by spektr. Then how good it
looks depends on your terminal's font: Windows Terminal draws Tamil and Malayalam tight. **native letters: convert** writes romanised Indian songs in
their own script.

**Words early or late on one song?** Leave **lyrics timing** at 0 ms: most songs are right there.
Lyrics are timed by hand by whoever uploaded them, so a few songs sit a little early or late. On the
desktop, press `[` for half a second earlier or `]` for half a second later: that song only, forgotten
at the next one. For a finer push, on the desktop (`c`, the **lyrics** page) or Android (settings),
move **lyrics timing**, 50 ms a press, until each line lights as it is sung. That one stays for every
song, so put it back to 0 after. A Bluetooth headset plays everything late: set it later, 150 to
250 ms, and leave it.

**Free fonts on Android.** On a lyric mode, open **font**: one list, tabs along the top to jump
through it, and a search button that filters as you type. Each font shows a
line in its own face; under the styles, the system's faces and the script fonts come every Google
Fonts family (2,041). Tap one with **get** to download it and use it; it stays in the app and
works offline. Downloaded fonts sit under **yours** with a **remove** button. All of
them are free to use (OFL, Apache 2.0, Ubuntu licence). The download asks Google for that font
by name, which sees your device's address, as any web page loading a font does; nothing else
is sent. Needs Google Play services.

**Lyrics on Android, in the song's own script.** Settings, **lyrics script: native**: the
words come in the song's own letters, Japanese, Korean, Russian, Arabic, Thai, Malayalam or
whatever it is, and the app draws the scripts a terminal cannot with the phone's own text
engine, joined letters and right to left included, in Lyrics, Lyric Line and TTY. **lyrics
align** puts its lines left, centre or right (on the desktop too, in `c`), and **lyrics
timing** moves the words earlier or later, 50 ms a press, for a song timed a little off or a
Bluetooth headset's delay.

Changing mode fades one picture into the other rather than cutting. Within a group the
outgoing picture keeps moving to the music while it changes shape. Between groups the
change is slower and more deliberate.

## When something looks wrong

Run `spektr --doctor`. It names what is wrong on your machine and how to fix it, and every problem links to its section of **[docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md)**, which also has a table from what you see to what it is.

It knows where it runs: which terminal (Windows Terminal, the old console, VS Code, WezTerm, kitty,
Ghostty, mintty and more), which shell, tmux or screen, and ssh. Its fixes come in your shell's own
words: `$env:X='1'` in PowerShell, `set X=1` in cmd, `export X=1` in bash.

## Command line

```
spektr --doctor         what this system is, what works on it, and what to fix
spektr --doctor --save  the same, written to spektr-doctor.txt to share
spektr --no-check       skip the terminal check spektr runs before it starts
spektr --diagnose       probe every source: is audio arriving, and how loud?
spektr --devices        list every audio device
spektr --device 7       force a capture device by index
spektr --mode Retro     start in a given visualiser
spektr --theme gruvbox  start with a given theme
spektr --fps 30         cap the frame rate (15-240)
spektr --fps unlimited  run at the detected display rate (experimental; some modes
                        keep their own rate: Night Train holds 40-60, big scenes draw fewer)
spektr --motion glide   snappy or glide: reactive or smooth bars
spektr --morph swarm    clean, classic or swarm: how one mode changes into the next
spektr --react beat     hits or beat: react to every hit in the sound, or once a beat
spektr --pixels sixel   text, sixel or kitty: dot modes as characters, or as real pixels
spektr --bands 24       how many bars, 8 to 64, or 0 to fit the terminal
spektr --eco auto       (the default) watches battery and load, eases the frame rate by itself
spektr --eco on         always 30 fps and fewer bars, shuffle skips the heavy modes
spektr --eco off        never eases off
spektr --shuffle modes  modes, themes, both, or off
spektr --mic            allow the microphone as an automatic source
spektr --list-modes     print visualiser names (including the opt-in ones)
spektr --list-themes    print theme names
spektr --glyph-test     can this terminal draw the (o) subcell modes?
spektr --glow           the glow shaders for Windows Terminal and Ghostty, and how to load them
spektr --crash-report   print the newest crash report, to send to the developer
spektr --glow-off       take out a glow spektr left in the terminal (only after a crash)
spektr --reset-terminal give the terminal back if spektr was killed and left it broken
spektr --cells quadrant draw the subcell modes as (q), block elements only
spektr --background terminal
                        let the terminal's opacity show through the visualizer
                        (--background theme is the solid default; saved)
spektr --monitor        run the capture path headlessly, when --diagnose looks fine
                        but the picture will not move
spektr --no-plugins     skip loading plugins this run
spektr --version        print version

spektr plugins list     what's installed, and whether it's trusted
spektr plugins trust    review and approve a plugin
spektr plugins doctor   why isn't mine loading?
spektr plugins path     print the plugins folder
```

The settings flags are saved, so set them once. Names are matched whatever
their case, and a mistyped flag or name is refused with a suggestion rather
than ignored. If `spektr` is not on your path, `python -m spektr_audio` does the same.

## How it captures audio

spektr listens to your output device through loopback, so it draws whatever is already
playing. It never needs a file, a stream or an account. Stereo is kept all the way through,
which is what the Stereo, VU, Needle and Gonio modes read.

| Platform | Status |
|---|---|
| **Windows** | WASAPI loopback through `soundcard`. Works out of the box. |
| **Linux** | PulseAudio or PipeWire monitor through `soundcard`, or a monitor input. |
| **macOS** | Needs a loopback device such as BlackHole or Soundflower. Untested on real hardware. Setup in [docs/macos.md](https://github.com/MrEmoji27/spektr/blob/main/docs/macos.md). |

It taps whatever your system calls the default output. Switch the output in Windows (headphones
to speakers) and spektr follows it within a second. If the device drops out (a USB DAC resets,
Bluetooth headphones switch off, the laptop sleeps), spektr opens it again by itself once it is
back. It will never pick your microphone on its own.
If the picture is flat, run `spektr --diagnose`: it opens every candidate in turn and prints what
it measured, which usually settles it.

**Source page.** Settings (`c`), **source**, then →. Pick what to listen to (system audio or a
microphone) and which device. The microphone is for a podcast or a room: spektr as a picture
behind people talking. On the microphone the bars span the voice (80 Hz to 6 kHz), the gate
learns the room's own hum, and there is no beat clock, because speech has none.

When it hears nothing, or the wrong thing:
**[docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md#listens-to)**.

## spektr on Android

<p align="center">
  <img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/android-hero.avif" alt="spektr starting on a tablet: the intro, then the home screen on Lanterns, ember" width="100%">
  <br><sub>Cold start on the tablet: the intro, then home on Lanterns, drawn by the GPU, <code>ember</code>.
  The picture behind the buttons is the engine running, not a still.</sub>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/hero-intros.avif" alt="the name on the home screen arriving three ways: a neon flicker, a light streak that draws each letter along its strokes, and an equaliser that locks into the letters" width="100%">
  <br><sub>The name arrives one of three ways, picked at random each launch: neon, a light streak that
  draws each letter along its own strokes, and an equaliser that locks into the letters. Each keeps
  a quiet loop of its own after. <code>ruby</code>.</sub>
</p>

<details>
<summary><b>An ambient display for a tablet you already own.</b> Same engine, same modes,
same themes. Click to expand.</summary>

<br>

**What it is for.** A spare screen that draws your music. It is best on a big one: a tablet
propped on the desk, an old phone in a stand, anything you look at rather than hold. This
is decoration and it is meant to be. There is nothing here you cannot do better on the
desktop.

**Where it was tested.** One device: a Lenovo Tab P11 Pro Gen 2 (TB132FU): an 11.2-inch 2560x1536 OLED at 120 Hz, MediaTek Kompanio 1300T with a Mali-G77 MC9 GPU, Android 14. Every picture,
number and frame rate here comes from it. The app runs landscape only, and it looks its best on
a big screen held sideways, like that one: the scenes are laid out wide. A phone works and fits
the scenes to its screen, but smaller is smaller.

**What it captures.** Whatever that device is playing. Android gives no app a way to read
another device's audio, so the tablet draws the tablet. Put the music on it and let the
desktop get on with work. While something plays, the deck has the player's previous,
play/pause and next beside the mode, so you can change songs without leaving spektr.

The permission prompt asks to record the screen. That is Android's design, not ours: audio
capture is part of the screen-recording API and there is no audio-only permission to ask
for. It also asks for the microphone, because Android files every kind of sound capture under that one
permission. spektr takes what the device plays, never the room. Nothing is saved and nothing leaves
the device. Refuse it and the app stays up, with one line that says what is missing.

Start brings the picture up from the dimmed preview in half a second. Stop winds it down: the
modes settle as they do in a quiet passage and the picture dims over two seconds back to the
home screen. Tap stop again to end it at once.

**How it works.** The engine is the same Python described above, running unmodified
through [Chaquopy](https://chaquo.com/chaquopy/). CPython and numpy load in about half a
second, and one call per frame hands Kotlin a packed grid of codepoints and colours. Kotlin
owns the audio and the screen. Everything between them is this repository, so a mode
written for the terminal works on the phone the day it is written.

**Where it differs.**

| | desktop | Android |
|---|---|---|
| modes | 93 | 86: the `(o)` variants need Unicode 16 octants, which no Android font has yet; Falling Bricks, Falling Bricks Wide, Band, Boombox, ASCII Orb, JP Stack and JP LED Wall stay on the desktop |
| themes | 80 | 80, plus your own from the editor |
| frame rate | 60, or your display's | 60 by default; 30, 90 or 120 in settings |
| rendering | terminal cells | cells, **smooth** (the field drawn as a picture), or **drawn by the GPU** at the screen's own detail: 44 modes, see below |
| orientation | any | landscape only, both ways round |

**Drawn by the GPU.** On a tablet the cells are coarse: a third of the terminal's dots. So for
the fourteen lo-fi scenes (Lanterns, Breakers, Lighthouse, Skyline, Night Train, Accelerando, Spider Lily, Higanbana, Christmas Tree, Static Shooting Star, Vinyl, Snow, Rain, Ember), the cosmos family (Shooting Star, Constellations, Star Trails, Supernova), the fields (Plasma, Chladni, Chladni Flow, Chladni Extreme, Kaleidoscope, Valentine, Locket, Locket Beat, Maelstrom), the tunnels, Warp, Auroras, Retro, Radial, Arcs, Riptide, Twin Storms, Needle, the JP machines (Bars, Drift, Pulse, Sequencer, Chords, Tracker) and Crosscurrent, Python runs only the music, a few dozen
numbers a frame, and a shader draws every pixel from the same formulas the terminal uses. The
picture is the terminal's, at the screen's detail: smooth curves, straight glass, thin lines.
How fine is set by the device: the app times each scene on the GPU and picks its dot size to
keep the frame rate. Settings, picture, **scene detail** fixes it instead (sharp, balanced,
light). Settings, device, **gpu test** plays every GPU mode on your device and says which hold the
frame rate, at what detail, and which drop frames. The Dither family stays in cells on purpose:
its look is the dot pattern itself, and JP Panel looks best as the terminal draws it.

<p align="center">
  <img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/android-gpu.webp" alt="four modes drawn by the GPU on a tablet: Skyline, Kaleidoscope, Chladni Flow and Locket Beat" width="100%">
  <sub>Drawn by the GPU on the tablet, live: Skyline (blade-runner), Kaleidoscope (plasma), Chladni Flow (deep-sea), Locket Beat (infrared).</sub>
</p>

**Smooth** is for the modes that stay in cells. A cell is not a pixel:
in cells, Chladni computes a continuous field and then picks one block to stand for
each cell. Android has a canvas, so it can draw the field it actually
computed. Curves instead of staircases.

**Getting it.** Download `spektr-android-*-arm64-v8a.apk` from the
[releases page](https://github.com/MrEmoji27/spektr/releases). It needs Android 10 or newer,
64-bit ARM, and a GPU with OpenGL ES 3.0, which every phone of the last several years has.
Sideload it, allowing installs from your browser the first time.

**The GPU.** The GPU-drawn modes were tested on one GPU: the Mali-G77 MC9 in that tablet
(2560x1536), where they hold 60 fps at 1 to 1.7 screen pixels a dot. A weaker GPU gets coarser dots,
down to 3 screen pixels a dot; past that the frame rate drops, and **scene detail: light** is
the answer. Star Trails wants OpenGL ES 3.2 or float colour buffers; without them it draws in
cells. Auto detail needs the GPU timer (`GL_EXT_disjoint_timer_query`); without it each scene
stays at its starting detail. A scene whose shader the driver refuses is drawn in cells too.
Never a blank screen.

The APK carries its own version number, which is not the one on the release. The port has
had fewer versions than the desktop app. `CHANGELOG.md` lists them separately, and the app
shows that file under **what's new**.

Build it yourself with `cd android && ./gradlew :app:assembleDebug`. Design notes:
[docs/android-port.md](https://github.com/MrEmoji27/spektr/blob/main/docs/android-port.md).

</details>

## How it works

Analysis runs on its own clock rather than off the frame timer. The bands use
[cava](https://github.com/karlstav/cava)'s two-window distribution. Motion is timed in
seconds, so it looks the same at 15 fps and at 240. Modes return arrays of codepoints and
palette indices, never strings and never a Rich render.

For what every part of the code does and why, file by file and function by function,
see **[docs/code-notes](https://github.com/MrEmoji27/spektr/blob/main/docs/code-notes/README.md)**.

### Real pixels (sixel)

Where the terminal draws sixel (Windows Terminal 1.22 and later, WezTerm, foot, xterm, mlterm,
Konsole; not Alacritty or GNOME Terminal), settings (c), **pixels**: sixel paints the dot modes as real pixels. A cell is about
10 x 20 pixels and braille only uses 2 x 4 dots of it, so with pixels on spektr draws those modes
at double detail: 4 x 8 dots to a cell, at 30 frames a second, up to 60 once a mode is held
and it can draw that fast. Nine scenes (Lanterns, Skyline, Lighthouse, Breakers, Vinyl,
Accelerando, Spider Lily, Higanbana, Christmas Tree) go to
fine detail, 8 x 16 dots to a cell, the detail the tablet's GPU draws them at, where a cell is
8 x 16 pixels or more. spektr asks the terminal for
its cell size and whether it draws sixel when it starts. Modes with text or blocks in them stay
text, and so do the cells under a banner or an open panel; the rest of the picture stays pixels. A mode too slow to hold 30 pictures a second on your machine
steps down a detail. If other programs had the machine, it climbs back once they let go; if the mode is just heavy, the next visit tries full detail again. A lyric line in a
script drawn as the terminal's own text shows as text, not pixels. `spektr --pixels sixel`.

kitty and Ghostty have no sixel. They have their own way, and spektr speaks it: **pixels**: kitty, or
`spektr --pixels kitty`. Same dots, same picture. On your own machine the pixels go through shared memory;
over ssh they go as text, which is more to send.

### Every hit (react to)

On dense, fast music, acid above all, the beat is a fraction of what is going on. spektr
listens for every hit in five bands, low to air (the kick, each note of a bassline, every hat),
on a 21 ms window, each band against its own recent past. Each hit lifts the bars in its band
and fires the modes' effects if it is a big one. Settings (c), **react to**: hits (the default)
or beat, one pop a beat on the hit that lands with it, calm in between. `spektr --react beat`. A
few bars of loud off-beats do not move the beat clock. When it knows the tempo, the beat
comes first: the hits between the beats show at a third of their strength. So the tempo has to be
the one you tap: a slow song with hats on the eighths is not read at double speed (the beat is the
pulse with nothing under it and every other pulse taller). On 100 tapped pop songs it gets the
tempo you tap on 79; the rest are mostly double, which still lights every beat.

On synthetic acid with every hit known (`python tools/acid_bench.py`), it hears 90 to 99% of
the hits; the onset detector before it heard 12 to 36%. A band fires the moment its rise clears
its threshold, not after the peak: a hit is heard about 6 ms in, so the kick reaches the very next
frame at 60 fps.

Against cliamp and cava on 24 songs with hand-tapped beats, same audio into each engine, Bars:

| | beats hit | bass kicks hit | delay (median) | beat over off-beat |
|---|---|---|---|---|
| spektr | 0.93 | **0.84** | **3 ms** | **6.4x** |
| cliamp | **0.98** | 0.73 | 10 ms | 1.9x |
| cava | 0.86 | 0.62 | 42 ms | 4.4x |

cliamp moves on everything, so it catches a beat more often but cannot tell it from the off-beat.
cava is smooth and late (a 186 ms bass window and heavy smoothing).

### Kicks and drops

The bars come from long windows, and a long window smears a kick flat. With hits on, each bar
also carries its last 21 ms, so a kick pops and the bars fall back before the next one. When
spektr knows the tempo the bars always fall within half a beat. A drop (the bass back at full
after seconds away) hits every mode at full strength with a flash. Side by side with cava and
cliamp on an EDM track, this is where spektr was weakest; the numbers are in the debugging guide.

**Gonio Beat** is Gonio on the beat: the same scope, and on every kick the trace punches out,
glows a moment longer, and leaves an echo of its own shape that swells away. A change of section
sends one big echo.

## Development

Want to fix something? **[CONTRIBUTING.md](https://github.com/MrEmoji27/spektr/blob/main/CONTRIBUTING.md)** has the setup, the checks and the traps.
Found a security hole? **[SECURITY.md](https://github.com/MrEmoji27/spektr/blob/main/SECURITY.md)** first, not a public issue.

```bash
python -m pytest tests/ -q   # the whole suite
python tests/bench.py        # shape checks, per-mode benchmark, cost gate
python tests/onset_score.py  # scores the beat detector against its corpus
python tests/test_audit.py   # mutation, animation, reactivity, leaks
```

`tests/test_golden_modes.py` checks that every built-in mode draws exactly what it drew
when `tests/golden/modes.json` was recorded. A change meant to alter a picture regenerates
that file with `python tests/golden.py --update` and says so in its commit message.

The site is `site/`: one page and the engine, zipped. A push to `main` that touches `site/` or
`spektr_audio/` puts it online. To see it on your own machine:

```bash
python site/build_engine.py            # packs the engine into site/py
python -m http.server 8000 -d site     # then open http://localhost:8000
```

How it works: **[docs/code-notes/site](https://github.com/MrEmoji27/spektr/blob/main/docs/code-notes/site/index.md)**.

Building the Windows exe and installer:
**[packaging/README.md](https://github.com/MrEmoji27/spektr/blob/main/packaging/README.md)**.

## Why it exists

It started as the visualiser inside a terminal music player. It turned out to be the most
interesting part of that project, and the only part that did not depend on anyone's API, so
it moved out and got its own name.

## Inspired by

Two terminal visualisers got there first, so their ideas are credited here.

- **[cava](https://github.com/karlstav/cava)**, the console audio visualizer that solved
  the hard parts of the spectrum first. spektr takes its band distribution, its
  overshoot-based automatic sensitivity, and its capture rule: tap the default output and
  do not audition devices for signal.

- **[cliamp](https://github.com/bjarneo/cliamp)**, the terminal music player spektr began
  inside. The mode registry, the theme system and the plugin contract all carry its shape.
  cliamp theme files port over unchanged, and its plugin model, code with a decorator in a
  folder checked by hash, is the same idea in another language.

## Use of AI in this project

Parts of spektr were built with AI. **Opus 5**, **Opus 5.5**, **Opus 5.6**, **Sonnet 5.5**,
**Fable 5.2**, **GPT-5.6 Luna** and **DeepSeek v4 Flash** helped build, debug and fix it. That is said here rather than left to be worked out from the
commit history.

They worked under direction and within limits. No model decided where the project was
going, and no output was accepted because it looked finished. Every change had to be
measured, rendered, or otherwise shown to do what it claimed.

That rule is not ceremony. Generated code fails in a specific way: it is fluent, coherent
and confidently documented, and it can be all of that while being wrong. A mode can return
arrays of the right shape, carry a convincing docstring, and still draw the wrong picture.
Reading such code is not enough, because reading is the check it passes best.

This is why the tests here check behaviour rather than structure: that a mode reacts when
the audio changes and holds still when it does not, that it uses the colour ramp it was
given, that a comment still matches the code beside it, that the Android copy of the engine
matches the original, that every glyph a mode emits exists in the font shipped with it. Most
of those were added after something passed a weaker check and turned out wrong anyway.

### A note for anyone doing the same

The risk to plan for is not bad output. It is plausible output. Code nobody has read, run
and tested is a liability whoever wrote it, and accepting a model's work because it looks
reasonable is a reliable way to ship a bug you cannot explain later.

Treat generated code as a proposal, not a result. Decide how a change will be checked before
you accept it. Prefer checks that watch behaviour over checks that inspect form. Keep a
person accountable for every decision. On those terms these tools are genuinely useful.
Without them they move risk quietly into your codebase, which is the worst place for it.

### Credits

**[zemo](https://portfolio.mremoji47.workers.dev/)**, author and maintainer.
**Roshan (RRDOJ)**, the logo: an S cut into five pieces, white on blue, or on black in dark mode.

The Lyric Line fonts are FIGlet and TheDraw fonts as served by
[patorjk.com's Text to ASCII Art Generator](https://patorjk.com/software/taag/), each by
its own author: Glenn Chappell, Sam Hocevar, Leigh Purdie and Tim Maggio, Valerie Mates,
Hanspeter Niederstrasser, Nick Bryant, Loic Cressot and others. Every font file keeps its
credits; the full list is in
[the font notes](https://github.com/MrEmoji27/spektr/blob/main/docs/code-notes/spektr_audio/fonts/__init__.md#the-fonts-and-who-made-them).

Assisted work, on the terms above:

- **Opus 5**, most of it, up to 0.5.5.
- **Opus 5.5**, most of 0.6.0 and 0.7.0: the music analysis, the new modes and the reworks.
- **Opus 5.6**, the last stretch of 0.7.0: lyric timing, a faster Vinyl, the audit and its fixes, the release checks.
- **Sonnet 5.5**, some parts of 0.7.0: lyrics as real text on the desktop, the new glide and beat reaction, Maelstrom and the animated themes on the tablet's GPU.
- **Fable 5.2**, the sixel integration and debugging, in a very limited run.
- **GPT-5.6 Luna**, individual modes.
- **DeepSeek v4 Flash**, debugging and second opinions.

## License

MIT, © zemo. See [LICENSE](https://github.com/MrEmoji27/spektr/blob/main/LICENSE).
