<!--
Body of the GitHub release for v0.7.0. Publishing:

    gh release create v0.7.0 --draft --title "spektr 0.7.0" \
      --notes-file docs/release-notes-0.7.0.md
    git tag -a v0.7.0 -m "spektr 0.7.0" && git push origin v0.7.0
    # the tag also runs publish-pypi.yml: trusted publishing on PyPI is
    # already set up (owner MrEmoji27, repository spektr, workflow
    # publish-pypi.yml)
    # pictures: all of them point at assets/ on main, so main must be pushed first.
    # once the exe, installer, Linux binary and APK are attached:
    gh release edit v0.7.0 --draft=false
-->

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

## What's new in spektr 0.7

![spektr starting in Windows Terminal: the startup screen, the listening banner, then Lanterns](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/hero.avif)

<sub>Start to picture, real time: the startup screen, the listening banner, Lanterns. Pixels and glow on.</sub>

The biggest spektr yet. In short:

- **It holds the beat.** On 40 songs it had never heard, it finds the beat on 33. It used to
  find it on 2. The bars are counted on the same clock.
- **Lyrics.** Seven lyric modes (Lyrics, Lyric Line, Bootleg, TTY, Lyric Rain, Lyric Gonio and
  Lyric Gonio Hollow), in many languages and scripts, timed to your player. The lyric settings have a page of their own, and
  your own FIGlet and TheDraw fonts work.
- **Fonts.** Seven styles, your own .ttf and .otf files, and 2,041 free Google Fonts, picked
  from a card that previews each on the lyrics. The card keeps them too: sizes, Del, Ctrl+X.
- **Real pixels and a glow.** On a terminal that draws sixel the dots are real pixels, four times
  as many. Windows Terminal and Ghostty can glow. In the lyric modes Windows Terminal's glow pulls
  in tight, so a line never glows into the one under it.
- **New things to watch.** Twenty-five new modes: ten scenes for music with no words (Lanterns,
  Skyline, Night Train, Christmas Tree and more), the seven lyric modes, two falling-block boards that play themselves, JP Stack,
  JP LED Wall, Band, Boombox, ASCII Orb and Gonio Beat. And a rebuilt Boot.
- **Every hit, on every mode.** Kick, snare and hats each land their own way, and the wild and
  scene modes play the beat.
- **One look.** The whole app wears your theme. Banners are live postcards of the mode, there is a
  startup screen, and there are 80 themes, 16 of them light. A new logo by Roshan (RRDOJ): a
  white S cut in five, on blue, or on black in dark mode, on the program, the APK and the site.
- **Settings and help, reworked.** Settings is one row a line, each explained underneath, and `c`
  closes it as it opens it. Help (`h`) is a guide in pages, and short tips drift through the footer.
- **It warns about flashing light.** Nineteen modes can flash more than three times a second on fast
  music. The README, the help and the Android app name them.
- **Eco watches your machine** and eases the frame rate on battery or under load.
- **Android** draws at 60 to 120, draws 44 modes on the GPU at the screen's own detail, runs the
  lyric modes, and got a focused round of its own. Tested on an 11.2-inch 2560x1536 tablet, in
  landscape, where it looks its best.

## The long version

Click a line to open it.

<details>
<summary><b>Why 0.7.0 and not 0.6.5</b></summary>

This was planned as 0.6.5, a half step after 0.6.0. It stopped
being one. The beat tracker was rebuilt. There are twenty-five new modes and a rebuilt Boot.
Lyrics came in, in many languages and fonts. Banners, a startup screen, twelve light themes and
eco mode all landed. Almost every mode was touched. A ".5" tells you "a few things changed".
This is a different spektr from 0.6.0, so it gets the next minor number. The commands
you type to install and run it are the same. 0.6.5 was never released, so there is no 0.6.5 to skip to or from.

</details>

<details>
<summary><b>It holds the beat</b></summary>

spektr could not hold the beat. It worked the beat out from the gaps between
the sounds it heard, and on real songs it had never met before, that mostly
did not work. Now it tracks the beat the way beat trackers do, and counts the
bars on the same clock. On 40 songs it had never heard, it now misses the
beat on 7 of them. Before, it missed it on 38.

Everything else in this release stands on that: pads, bricks and lyrics that land
on the beat, and an app that looks like one thing from the first frame to the last.

- **It listens for where hits start**, then lines them up against each other,
  the way beat trackers do. Before, it looked at the gaps and guessed.
- **The bars are counted on that same clock**, so the bar and the beat agree.
- **Slow songs keep their speed.** A ballad with hats on every eighth used to be read
  at double tempo, so the off-beats flashed as hard as the beats. Now the beat is the
  pulse with nothing under it and every other pulse taller. On 100 tapped pop songs
  the tempo is the one you tap on 79, against 61 before, and none is read at
  4:3 (a 90 BPM song as 120), against 5.
- **Beats arrive on time.** They reach the picture within a few tens of
  milliseconds of the real one.
- **It is measured, not hoped for.** On 40 labelled songs from the RWC music
  set, the score went from 0.15 to 0.65, where 1 would be perfect. Seven
  songs are still mostly wrong, against 38 before.

The bench that measures this is new, in `tools/realmusic/`, and the note on it
is in
[docs/code-notes/spektr_audio/audio/tempo.md](https://github.com/MrEmoji27/spektr/blob/main/docs/code-notes/spektr_audio/audio/tempo.md).

</details>

<details>
<summary><b>Every hit, on every mode</b></summary>

On dense, fast music (acid above all) the beat is a fraction of what is going on, and spektr
heard little more than the beat: on a 160 BPM acid track the modes' effects fired 1.3 times a
second. Now it listens for every hit in five bands, low to air, on a 21 ms window, each band
against its own recent past: the kick, each note of a bassline, a 303's slides, every hat. On
synthetic acid with every hit known it hears 90 to 99% of them, where it heard 12 to 36%. Each
hit lifts the bars in its own band and the big ones fire the modes' effects, four to six times a
second on that track. Settings, **react to**: hits, or beat for one pop a beat. **Gonio Beat**,
a new mode, draws it band by band: a kick's shockwave, a bass note's ring, a mid's arc, a hat's
spark.

A hit fires the moment it rises past its threshold, not a hop after its peak: a kick is heard 6 ms
in, where it took 18 and missed a 60 fps frame. Same hits, 10-13 ms sooner. Against cliamp and cava,
on 24 songs with hand-tapped beats and the same audio into each: spektr's picture answers the beat
in 3 ms (cliamp 10, cava 42), the beat stands out of the off-beat 6.4 times (cliamp 1.9, cava 4.4),
and it catches 84% of the bass kicks (cliamp 73, cava 62). cliamp catches a few more beats over the
whole picture (98% to 93%) because it moves on everything.

</details>

<details>
<summary><b>The pads move now</b></summary>

**Lanterns** is for music with no words: classical, instrumentals, lofi beats. A lake at
night under mountains and a moon. Every new melody note sends a paper lantern up from the shore,
placed by its pitch and as bright as it was loud; the chord warms the horizon, a clear beat swells
the water.

**Boombox** is ASCII art that plays: a boombox in plain characters, each picked by its shape.
Kicks punch the cones and hop the box, the tape turns, the dials follow the music. With no
music it is a still picture.

**Skyline** is the second such scene: a city at night from the road. Melody notes light windows
by pitch, the beat blinks the tower lamps and shoves the traffic on, the chord warms the sky.

**Lighthouse** is the third: a light on a headland over a night sea. The lens turns once a bar and
flares at you on the downbeat. Melody notes put ships' lights on the horizon. The downbeat throws
spray off the rocks.

**JP Sequencer** plays a show on every beat the tracker finds, reacts to soft hits,
and breathes with the music in between. It used to sit still for four frames in ten.

**Breakers** is the fourth scene: a beach at night, the moon half out of the sea. A roller leaves
the horizon on every downbeat and takes four bars to reach the sand, so it breaks on a downbeat.
The foam runs up and slides back. Melody notes are glints on the water; the chord lights the
moon's path.

**Static Shooting Star** is the fifth: the Shooting Star sky over a ridge of hills. Every melody
note sends a meteor across, high notes high, low notes just over the hills. The chord glows behind
the ridge and the beat swells it. Big hits still throw a cluster.

**Accelerando** is a clock the music winds: a plain, a stone pillar and a sundial under a turning sky.
Ordinary music gives it a day a minute, a fast song races, and a drop sends whole days past in streaks.

**Night Train** is the view from a train window. A telegraph pole flashes past on every beat and the
rail joint jolts the view, every melody note lights a window in the village on the hills, and a drop
sends a train past the other way.

**Spider Lily** is a riverbank of red spider lilies at night. Every melody note unfurls a flower, every
beat rolls a sway through the field, a drop lifts petals into the sky.

**Higanbana** is one of those flowers, big, in 3D. It opens over eight seconds when it comes up. Then the
music is its light: every beat runs a wave of it up the stem and out to the anthers.

**ASCII Orb** is a ringed globe turning in space, all in plain characters. A kick swells it and throws a
shock ring, the spectrum bulges its rim, the bass widens the ring.

**Christmas Tree** is a giant fir, dressed, in its own colours: green boughs, red bulbs, a gold
star, every present its own colour (the `christmas` theme, offered only on this mode; pick another
theme and the tree takes that instead). Boughs in tiers growing out of a trunk you can see up
the middle, every one set with needles, a string
of lights and a bead garland swagging round it, baubles, a faceted star, presents in the snow,
snow falling in three depths, and a shooting star now and then on a strong downbeat. With no music it stands dark; when the music starts it is lit from the star
down; then every melody note lights the
bulbs of its note, the chord warms the tree, and every beat runs a wave of light up to the star,
which flares. A drop lights every bulb. On Android the GPU draws it.

**Shooting Star takes its time.** The meteors were too fast and too many. They fly at half the
speed now, live twice as long, and wait three to four times longer between them. In both
Shooting Star modes about one meteor in eight is rare: a brighter, longer trail that burns out in
the sky, and where it stops a small four-point star blinks three times.

**Star Trails** is fuller and calmer: more stars over the whole sky, longer arcs, every ring lit by
its own part of the spectrum, bass at the pole and treble at the edge. The beat shows in light now,
not in spin. With the glow on it is a real long exposure.

![twelve modes in turn, each in its own theme](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/modes.avif)

<sub>Lanterns, Skyline, Lighthouse, Breakers, Static Shooting Star, Star Trails, Supernova, JP Bars,
JP Pulse, JP LED Wall, JP Stack, JP Sequencer. Each in its own theme, pixels and glow on.</sub>

</details>

<details>
<summary><b>More new modes</b></summary>

| Visual | What you see |
|---|---|
| **JP Stack** | a meter standing on the floor, its bars built by bulbs that drop in from the top and stack up |
| **Falling Bricks** | a board of falling blocks that plays itself: each piece falls into view and lands on a beat, kicks and snares choose the shape, and four lines at once sweep away in sparks |
| **Falling Bricks Wide** | four boards merged into one well forty columns wide: four pieces in the air at once, landing on different parts of the beat, lines clearing all the way across |
| **Lyrics** | the song's words, scrolling like the streaming apps, the line being sung bright and swept as it is sung |
| **Lyric Line** | only the line being sung, as big as fits, in one of 27 fonts, rising into place and lit as it is sung |
| **Bootleg** | a netrunner's terminal: the line cut out of a live log, the word being said on fire, the spectrum on the side, its own jack-in boot |
| **TTY** | the song played in a bare terminal: each line printed as it is sung, the one being sung big in classic figlet letters, swept karaoke style |
| **Lyric Rain** | the song's lines fall and rise like Matrix rain over falling glyphs, the one being sung bright and swept, everything frozen while the song is paused |
| **Lyric Gonio** | the goniometer's beam writes the line being sung, shaking with the music; between lines the figure plays, and a kick echoes the words |
| **Lyric Gonio Hollow** | Lyric Gonio turned inside out: the line in big hollow letters, the beam running round their outlines, the figure playing big all around them |
| **JP LED Wall** | a DJ pad grid like a Launchpad: square pads lit together on the beat, in rings, frames, crosses, X's and wipes over a level meter, changing with the part of the song |
| **Band** | a little band on stage playing what the onset detector hears: a full kit where the kick drum swells on every kick, the snare sparks on every snare, the hi-hat snaps shut on every hat and the crash flares on the bar; a keyboard lit by the notes being played, a bass amp whose cone pumps, and three lanes along the bottom marking every kick, snare and hat as it lands |

JP Stack, Falling Bricks, Falling Bricks Wide, JP LED Wall, Band, Boombox and ASCII Orb are for the desktop app only. The lyric modes run on Android too.

**Swell is gone.** A saved Swell opens Breakers, the other night sea. **Locket Beat's rings** fly
past the edge of the screen now instead of fading out short of it.

</details>

<details>
<summary><b>The modes play the beat</b></summary>

**Boot** is rebuilt, and it knows who runs the machine: `zemo` is the admin. It boots a PC to the music: a BIOS screen counting memory as fast as
the song is loud, listing the live tempo, key and drums as its devices; a boot menu that
counts down on the beat; a service log printing what spektr hears; then an htop where the
CPU meters are the bands and the processes are the kick, the snare, the bands and the
twelve notes, re-sorting as the music moves. The empty corner of that htop is a control room
out of Evangelion and Akira: spektr's own source code typing itself out, faster when the music
is loud, over a sync ratio with a harmonics graph, a psy level that climbs to CRITICAL, and a
hazard stripe flashing EMERGENCY. A big drop reboots it.

**The wild modes go wild on the beat.** Arc Storm strikes its low arcs on every beat, the snare
lights the middle ones, the hats the top, and a bolt splits the screen on every bar. Shatter
breathes on every beat, the kick blows the glass apart, the snare cracks it, cracks pile up
through a build, and the drop smashes it. Riptide's currents surge on the kick and the hats, and
the snare bends them all. Twin Storms keeps it simple: every beat whips both storms round and
sends streams across the middle, and a fast song (124 bpm and up) pulls the two into one infinity
loop, ridden at the beat's speed, that lets go gently when the tempo falls back under 114. Before, they answered every hit the
same way, and two of them went quieter in the drop. A fast song no longer blurs them: Twin Storms
spins by the part of the song, not the tempo, and Arc Storm's arcs hold still between strikes.

**The scenes play the drums too.** Retro's grid rolls on the beat and surges on the kick, stars
twinkle on the hats, and the sun's stripes slide slowly down it. The tunnels' ribs rush past in
time with the beat, flare on the bar, and travel all the way into the middle before they vanish.
Warp jumps to hyperspace at the drop. Keys strikes its low, middle and top keys on the kick, snare
and hats, and Auroras ripples on the snare. Every one of them is calmer in a quiet part and wilder
at the drop.

**Changing mode.** The wild family (Riptide, Shatter, Falling Bricks and the rest) has its own
morph now: two jagged fronts clash in from the sides. The lyric modes draw themselves in
instead of diving like the scenes. And a third morph to pick in settings, swarm: half the old
picture's dots fly across and land in the new mode while it draws in around them.

**Locket Beat** sends its rings out about a quarter slower.

</details>

<details>
<summary><b>Live lyrics</b></summary>

In an instrumental part the last line leaves and three dots fill until the words come back.

Timed words are taken over untimed ones even when they are in another script, so a song does not
run ahead because its only timed copy is in Hindi letters.

**Real text.** With pixels on sixel (Windows), Lyrics, Lyric Line and TTY write real text, as on
Android: every script shaped, a smooth sweep, the word being sung glowing in place (word pop
**glow**; the tablet also has **jump**, which hops the word up). Six styles under
**lyric style** (clean, bold, rounded, serif, handwritten, pixel) and **terminal** for the
terminal's own letters. TTY types in a pixel face. **Lyric size** to taste. Which font, and
where more come from: **Fonts, yours to keep**, below.

The **Lyrics** mode reads your player's real position once a second, so the words
follow a seek, a pause or a new song by themselves. The line being sung is bright
and lit as far as the song has got, the lines around it fade away, and three dots
fill through a break with no singing. A thin bar and the time sit at the bottom. If
your player does not report where it is, spektr says so, and `[` (earlier) and `]` (later) move the
words half a second at a time. Most songs are right with **lyrics timing** at 0 ms. A few were
uploaded a little early or late: use the keys, which move that song only, or lyrics timing, 50 ms a
press, on the desktop and Android, and put it back to 0 after. A lyric file's own `[offset:]` is obeyed. Words timed past the end of the song (an upload timed for
a longer cut) are not trusted: spektr looks elsewhere, or shows them untimed. Word-by-word
stamps in a file are read past, never drawn. A short line before a long solo is lit in
the time it takes to sing, then waits for the next line. A busy lyrics server is asked
again instead of counted as "no lyrics", and a song is found under a longer catalogue
title or an artist name in another script (米津玄師 for Kenshi Yonezu).

It has nothing to show until you ask. Press `c` and turn on **lyrics lookup**. Then, only while a lyric
mode is on the screen, spektr sends the song's title and artist, and its length when the player gives it,
to [lrclib.net](https://lrclib.net). If lrclib has no timed words, the same goes to the music services
[listed below](#six-places-to-look). Nothing else is sent. It is off until you turn it on. Answers are kept
in memory while spektr runs and are gone when it quits. It needs the system to say what is playing: on the
desktop that is Windows and Linux.

**Lyric Line** uses the same lookup and the same setting. It draws only the line being
sung, as big as the screen lets it be, in the font you pick with Shift+F under
**letters**: spektr's own pixel letters (the default, sized to fit), 26 fonts from
patorjk.com's ASCII art generator (Slant Relief, Colossal, Def Leppard, ANSI Shadow,
Graffiti, the TheDraw colour fonts Acidtronics and Adome, and more), or plain text. Big
fonts need a big window; a line that does not fit drops to the pixel letters. A second
setting, **lyric line backdrop**, chooses what is behind the words: plain black (the
default), or faint bars that move with the music.

**Bootleg** uses the same lookup and the same setting. It looks like a netrunner's terminal,
in the spirit of Cyberpunk 2077 and Akira. It jacks in when you pick it, with a start-up screen
of its own: the song is the target, the lyric lookup is the ICE, a code matrix fills on the
beat, then ACCESS GRANTED. A new song jacks in again. Then it is a terminal window with a live
log scrolling to the beat and a prompt that echoes the word being said. The line is cut out of
the log in one fixed font of its own, Alphabet (five rows, each letter drawn out of copies of itself), so the lettering keeps its size and the
log stays in view. The line is swept as it is sung, karaoke style: the sung part burns in the
brightest colour of your theme, the rest waits dim, and the word being said is underlined. Only the letters are drawn, no shaded
boxes behind them. Lyrics with no word timing light the whole line. The spectrum is a
panel on the side, with the song's time left as a breach timer. A word too wide for that
font drops to pixel letters, then to plain type. The lyric line font and backdrop settings
belong to Lyric Line and do not change Bootleg.

**Other languages.** Lookup works for any language, and now so does drawing for most
of the ones people sing in. A new setting, **lyrics script** (press `c`), chooses how:

- **Original letters** (the default): Latin with accents, Cyrillic, Greek, Chinese, Japanese
  and Korean are drawn as they are written. A wide character takes two cells, lines with no
  spaces wrap anywhere, and nothing is cut in half at the edge of the window.
- **Native script:** every song in its own letters, the Android way: Hindi, Tamil, Bengali, Arabic,
  Persian, Urdu, Thai and the rest too. On Windows with pixels on, spektr draws them, each script in its
  own face. Elsewhere the terminal prints them as real text, and its font decides how good that looks;
  spektr joins Arabic and turns it right to left, since terminals do neither. With **native letters:
  convert**, a romanised Indian song is written back in its own script.
- **English letters:** the same songs written in English letters. Russian, Greek, Korean and
  Japanese kana are romanised (not translated). Chinese characters and Japanese kanji have no
  rules to read them by, so they stay as they are.

With **original** and **English letters** two kinds of song are different:

- **Hindi, Punjabi, Gujarati, Bengali, Odia, Tamil, Telugu, Kannada and Malayalam** come out in Latin
  letters: Hindi as Hinglish ("Tum hi ho"). The spelling comes from rules, not a
  dictionary, so it is good and not perfect: "Kesariya" comes out "Kesriya".
- **Arabic and Thai** show "These lyrics are in a script spektr cannot draw yet." No rules can read
  them: Arabic leaves its vowels out, and Thai needs a dictionary to break its words. Pick native script.

- **Tested** in Windows Terminal, by hand and in the test suite. **Linux and macOS
  terminals are untested.** If your terminal draws a Japanese line a little too wide or
  too narrow, it may treat the invisible second cell differently, and I want to hear
  about it.
- **Fonts:** a terminal can only draw what its font has. If a character shows as a box,
  the font lacks it.

**More songs found.** The first lookup asks for the song exactly as your player names it. If
that finds nothing, spektr asks the same server's search once, with the title cleaned of
`(From "Film")` and `- Remastered` and only the first artist, and takes a result only if it is
the same song. If the lyrics found are in an Indian script, it prefers a Latin version of the
same recording when there is one.

#### Six places to look

lrclib.net first. If it has no timed words for the song, spektr
asks **Kugou**, **Kuwo**, **NetEase Cloud Music** and **QQ Music**, big music services with
timed lyrics for many Indian, Korean, Japanese and Chinese songs. If none has any words at all,
**JioSaavn** is asked last, for plain Indian lyrics in Latin letters. A source's words are taken only if the singer, the
title and the length match, so you get the recording you are playing, not an acoustic cut
or a remix. Their credit lines ("Lyrics by…", "作词…") are taken out, and so is the Chinese
machine translation Kuwo adds after every line of a song that is not in Chinese. A title
written only in Chinese characters can be matched now. In testing, Kuwo found "Kesariya",
which the other two missed. Still only the title and the artist (and the length, to pick
the right recording), all over HTTPS, never more than 17 requests a song (a busy server is
asked again), and the whole lookup gives up after 12 seconds.

</details>

<details>
<summary><b>Fonts, yours to keep</b></summary>

![Lyrics playing "Amazing Grace" with the font card open: Shift+F in Windows Terminal on the left, the tablet's font sheet on the right](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/fonts.webp)

<sub>Lyrics, `ruby`, "Amazing Grace" (Judy Collins; the hymn is public domain). Left: Shift+F in the
terminal, the words in **bold** (Anton) beside the card. Right: the tablet's font sheet over the same song.</sub>

Lyrics, Lyric Line and TTY write real text. Real text needs a font. spektr ships seven styles
(clean, bold, rounded, serif, handwritten, pixel, terminal), a face for each script it draws,
and a door to 2,041 more. Rounded is Baloo in Hindi, Bengali, Gujarati, Punjabi, Malayalam and
Odia; pixel writes Japanese in DotGothic16, kana and kanji on a dot grid. Same faces on Android.

**Picking one.** Press **Shift+F** on a lyric mode. A card opens at the right; the lyrics keep
playing beside it, in the same place, at the same width. Arrows move, and the font under the
cursor shows on the lyrics at once. Enter keeps it. Esc puts the old one back. Opening the card
changes nothing on screen: the cursor starts on the font you have.

**Sections.** The card is in sections: **styles**, **yours**, **free**, and **letters** (the
FIGlet fonts) on a mode that draws them. Tab jumps to the next section, Shift+Tab back. Type
to filter: the sections fold into one list, best match first.

**Free fonts.** The last row, **get more fonts…**, opens every Google Fonts family. Stop on one
and it downloads and shows on the lyrics; Enter keeps it. Google sees the font's name and your
address, nothing else. Every one is free (OFL, Apache 2.0, Ubuntu licence). Kept fonts work
offline.

**Your own.** Drop a .ttf or .otf in the `fonts` folder of spektr's config folder
(`%APPDATA%\spektr\fonts` on Windows, `~/.config/spektr/fonts` elsewhere). It shows under
**yours** by its family name. TTY takes only monospaced ones.

**Looking after them.** Each font under **yours** says where it came from and how big it is:
"Google · 2.4 MB" or "your file · 210 KB". The footer adds them up.

- **Del** removes the Google font under the cursor. Your own files are yours: spektr does not
  delete them. **Ctrl+O** opens the folder and you do it.
- **Ctrl+X** removes every downloaded font. Press it twice: the first press only warns.
- If the font being removed is the one on the lyrics, the lyrics move to a built-in style
  first, then the file is let go. The song never shows a missing font.

**FIGlet fonts.** Drop any FIGlet (`.flf`, `.tlf`) or TheDraw (`.tdf`) font file into the
`fonts` folder next to your settings (`%APPDATA%\spektr\fonts` on Windows,
`~/.config/spektr/fonts` elsewhere) and press `r`. It shows up on Lyric Line's Shift+F card under
**letters**, named after the file. (Settings had a **lyric line font** row for this; Shift+F is
the one place now.) Zip-compressed FIGlet files and files saved with a byte-order mark work as
they are. `spektr --list-fonts` lists every font, says where the folder is, and tells you why a
file was skipped.

**On Android.** The font sheet is a card at the right with the same styles and faces; TTY draws
in pixel letters by default. One search over the styles, the faces, the script fonts and all
2,041 Google Fonts families, each named in its own face. Tabs jump through it; the search sits
behind a button. One tap downloads and uses a font, one tap removes it.

</details>

<details>
<summary><b>One look, start to finish</b></summary>

**The whole app wears your theme.** The header, the footer, the settings panel and every
picker take their colours from the theme you picked, not a fixed dark grey and orange. The
**auto** theme still follows your terminal app's theme.

**Twelve light themes.** solarized-light, rose-pine-dawn, github-light, one-light,
everforest-light, ayu-light, kanagawa-lotus, dayfox, modus-operandi, papercolor-light,
light-owl and alabaster, each from its published colours.

**Eight new colours.** lemon, peach, coral, magenta, lavender, olive, mocha and pearl, next to
ruby and hot-pink. Each one was set beside its nearest theme, true black on and off, and kept only
if it looks like no other.

**Five more, one colour each.** forest, ultramarine, ultraviolet, fuchsia and cerulean: dark to
bright in a single hue, like ruby. Some 500 were tried, every hue in steps of 4 and six shades of
each; these five are the only ones that look like no theme already there, nor each other. The rest
of the wheel is taken. That makes 80 themes, 16 of them light.

**A startup screen.** spektr opens on its name: big, in your theme, the letters filling
with the music in a sweep, a glint across it, the letters lifting on each beat, and the
audio device named under it. It lasts under two seconds, most of it the time the audio
takes to open anyway, and any key skips it (the key still does its job). Then it cuts to
the picture, already drawing under it. Turn it off in settings under **startup screen**.
It is the first thing in the recording at the top of these notes.

**Every panel reads like settings.** The mode, theme, loadout and help panels lay out one
line a row, with the highlighted item explained underneath.

![the settings panel opening over JP Sequencer, stepping down its rows](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/settings.avif)

<sub>Settings (`c`) over JP Sequencer, `infrared`: every row changes the picture live and says what it does.</sub>

**Help is a guide now.** `h` opens it in pages, turned with the arrow keys: start here (the keys
worth knowing and the features worth trying), every key, what things are, the state of things right
now, and where the files live. And now and then a short tip drifts through the empty end of the
footer, in the footer's own colours: a setting or a key you have not tried yet, minutes apart. It
never covers the picture. Settings, **tips**, turns it off.

</details>

<details>
<summary><b>Banners that are postcards</b></summary>

The pop-up notes are spektr's own now: small animated postcards of what you are watching.
Each is framed in your theme's accent. The picture fills the frame and the words ride its top
edge: they hold a moment, then slide along it and come round again, with the mode and theme
after them. The picture is the screen itself, shrunk into the card: a live
thumbnail of the mode in braille, eight dots a cell, so a thin line stays a thin line, moving
with the music. It takes the screen's shape, 12 rows on a maximised window, and closes in on
where the mode draws, so a small face is not lost in an empty card. Panels of LEDs keep their
unlit pads as a faint even grid. It always fits, whatever
the mode, the detail or pixels on or off. A note slides in from the right, a warning overshoots and settles, an error lands
with a shake; the text types itself in, a note's edge pulses on the beat, and the bottom
edge shrinks to show how long it has left. A note stays 4 seconds, a warning 6, an error 10, never
under 3, longer when there is a lot to read. Hover to hold one; click to send it away.
Pressing a key ten times (say `m` through the modes) gives one note that changes, not ten.

![postcard banner: listening, with Skyline drawn small](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/banner-status-postcard.webp)
![postcard banner: sensitivity, with Skyline drawn small](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/banner-info.webp)

<sub>Postcards on Skyline, `blade-runner`: the audio check, and a sensitivity change (`]`).</sub>

The lyric modes draw their words small instead, and before a picture is drawn the postcard shows
the mode's name: big capitals in pixel blocks, always readable, moving the mode's own way round
the letters, never through them. Variations of one mode share a font and move apart. Maelstrom
whirls, Snow snows round it, Falling Bricks drops the letters in one by one, ECG draws a heartbeat beside
it, Lyric Line runs marquee bulbs round its name, JP LED Wall lights pads around it.

![name banner: Skyline written big with stars around it](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/banner-status-name.webp)

<sub>The **name** style: Skyline's own name card.</sub>

Warnings and errors never carry a picture: they are there to be read, so they come as plain
framed letters in the warning or error colour, with a tag column and a dim line saying
where to read more. In the **minimal** style they are glass like every other note, the words on
the mode with no box: a stripe down the left in the warning or error colour marks them, the
sign (▲ or ■) leads the heading, an error's heading flashes once, and the stripe dims from the
top as the time runs out.

![a warning banner: song titles](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/banner-warning.webp)
![an error banner: mode stopped](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/banner-error.webp)

<sub>A warning and an error, in the theme's warning and error colours.</sub>

Pick the look in settings, under **banner style**: **postcard** (the screen in small, or the
name), **name** (always the animated name) or **minimal** (glass: the words alone on the
mode, no box, no bar; the picture runs up to every letter, and each letter's cell takes the picture's colour under it,
darkened only enough to read).

![minimal banner: listening, words only](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/banner-status-minimal.webp)

<sub>The **minimal** style.</sub>

</details>

<details>
<summary><b>Real pixels, and a glow</b></summary>

**Pixels.** Settings (`c`), **pixels**: sixel, or `spektr --pixels sixel`. Where the terminal
draws sixel (Windows Terminal 1.22 and later, WezTerm, foot, xterm, mlterm, Konsole), the dot
modes stop being braille and become real pixels, on a grid twice as wide and twice as tall: four
times the dots. A moon is a disc, a hill is a line. Through a mode switch pictures go at 30 a
second so the morph has room; once a mode has held for a second and a half they climb to 60 while
a picture still fits. A mode your machine cannot hold at 30 steps down a detail; after a spell
of heavy load it climbs back by itself. Modes made of text or blocks stay text. Off by default. Inside screen
and zellij pixels stay off, since sixel does not get through them; inside tmux they are on only
when tmux itself says it draws sixel (3.4 and later). `spektr --doctor` names the multiplexer.

**Glow.** Settings (`c`), **glow**. Windows Terminal and Ghostty can run a shader over what they
draw, and spektr ships one for each: bright colours blurred and laid back over the picture, the
same look as the tablet's. spektr puts the line into the terminal's settings while it runs and
takes it out when it quits, however it quits, so your shell never glows. The file is backed up
first. `spektr --glow-off` if anything is ever left behind. The terminal draws it on the GPU, so
spektr pays nothing.

![Skyline four ways: text, text with glow, sixel, sixel with glow](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/looks.webp)

<sub>Skyline, `blade-runner`. Top: text, without and with glow. Bottom: pixels, without and with glow.</sub>

</details>

<details>
<summary><b>Eco is automatic now</b></summary>

spektr looks at the machine it is running on and eases its own frame rate to fit.
On battery it draws at up to 30 frames a second, on a low battery or with battery
saver on it goes to 20, and when the whole machine is busy, or spektr is a heavy
guest on a machine with few processors, it steps down one level at a time. It comes
back slowly, one step at a time, after the machine has been calm for twenty seconds,
so it never flaps. A desktop on mains power with room to spare stays at full quality
and spektr does nothing at all. It only changes the frame rate, never the bars, so
nothing on the screen resets, and a short message says when it eases off and why.

The choice is **auto** (the default), **on** (always 30 fps and fewer bars) or
**off**, in settings or with `--eco`. If your saved setting was the old default
"off", it becomes "auto" once. A choice you made on purpose is kept.

**Barebones** is a separate setting for a plain app: a mode change cuts instead of
morphing, banners are still cards with no picture and no motion, the lyric modes put a
new line in place instead of easing it in, and there is no startup screen. Eco never
turns it on; it is yours to choose.

</details>

<details>
<summary><b>Using it</b></summary>

New key: **Ctrl+S** shuffles right now. One press, one step: the next mode, and the theme
too if your shuffle scope says so. It works whether shuffle is on or off, and it does not
change that setting or what you saved. Some terminals keep Ctrl+S for themselves; if yours
does, `s` turns shuffle on instead.

A new shuffle timing called **on the bar**: a switch waits for the next bar to start.
Shuffle also no longer overwrites the mode and theme you saved.

**React to beat, remade.** It used to wait for loud accents, which came on about one beat in
four and late. Now it takes the hit that lands with the beat: the bars pop once a beat, on time,
and stay calm in between. Mode effects fire on most beats, several times as often as before.

**Fewer off-beat slips.** The beat clock no longer jumps half a beat for a few bars of loud
off-beats.

**Maelstrom on the tablet.** The whole fluid runs on the GPU: smoother, finer, 120 a second.

**Rainbow on the tablet.** Animated themes are drawn by the GPU now, as sharp and fast as the rest.

**Glide, remade.** The smooth motion setting was slow: a kick showed half its height, late. Now
a big hit pops at once, small ones swell, and the bars float down in about half a second, sooner
on fast songs.

**A first start of its own.** A new install no longer opens on classic: spektr picks one of the
dark themes at random and keeps it. Then it asks, once, whether to try the maker's setup, the
settings I run every day: unlimited frame rate, header and footer that hide themselves, eco off,
banners that just say the name, lyrics looked up online. Motion and react stay snappy and hits.
Yes or no, it never asks again, and `c` changes any of it.

</details>

<details>
<summary><b>When something looks wrong</b></summary>

`spektr --doctor` says what this machine is, what works on it, and what to do
about what does not. Every problem it prints points back to its own section
of
[docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md).
That guide is new.

spektr runs the quick half of that check before it starts and warns you
first. Turn it off in settings (**check on start**) or skip it once with
`--no-check`.

**It checks the lyric fonts too.** Under files: whether the faces spektr ships for lyrics are
all there, which of your own fonts it found and where the folder is, and whether this machine
writes the words as real letters or draws them in dots.

**It knows where it runs.** Which terminal (Windows Terminal, the old console, VS Code, WezTerm,
kitty, Ghostty, mintty, Konsole and more), which shell, tmux or screen, and ssh. The doctor's
fixes come in your shell's own words: `$env:X='1'` in PowerShell, `set X=1` in cmd, `export X=1`
in bash. With no console to draw in (output piped away), spektr says so and stops, instead of
starting where nobody can see it or quit it.

**Crash reports.** If spektr crashes, it writes a plain text report saying why, tells you where,
and the next start reminds you. `spektr --crash-report` prints the newest, to send with the bug.
Nothing is sent anywhere on its own.

</details>

<details>
<summary><b>Installing stops failing</b></summary>

- **The one-line install, rebuilt.** On Windows it now installs the folder build, so spektr starts
  in 0.15 s instead of 2.5 s, for the same download. It checks the file against the release's
  checksum, runs the new spektr and loads every mode, and only then puts it in place of the old
  one: a bad update can no longer break a working install. It skips the download when you already
  have the newest, waits if spektr is running, and tells you when another copy of spektr comes
  first on your PATH. The name plays in braille while it works, and hops when a step is done. At
  the end, press Enter and spektr starts. Its settings (folder, version, no PATH) are in
  [docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md#installer-settings).
- **The one-line install rewrote your PATH.** Entries like `%USERPROFILE%\bin` came out as a
  fixed folder, in the installer and the uninstaller both. It now adds or removes its own folder
  and touches nothing else.
- **`spektr-uninstall` deleted the whole folder it was in.** Harmless by default, not if you had
  set `SPEKTR_DIR` to a folder with other things in it. It takes only its own files now, and
  tells you where your settings are.
- **On Linux** a missing audio library is a warning with the command to run, not a green tick; if
  the binary cannot run on your system, the installer goes through Python by itself.
- **The 0.6.0 Windows installer failed on every PC** with
  `IPersistFile::Save failed; code 0x8007007B`. A Start Menu shortcut had a
  `?` in its name, and Windows does not allow that in a file name. Gone.
- **The one-line install no longer dies with a bare PowerShell error** when a
  locked-down PC (a school lab, a work laptop, antivirus) refuses to run
  `spektr.exe` or deletes it. It says which of the two happened, and how to
  get spektr through Python instead.
- **[docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md)
  has a new Installing section.** Every way we know the install can fail:
  locked PCs, blocked networks, old Python, pip refusing, the Linux binary,
  PATH, and pip dying on numpy under Python 3.13t, the free-threaded build. Each one with the
  words you see and what to do.

</details>

<details>
<summary><b>Faster and lighter</b></summary>

A banner on screen used to triple spektr's CPU, because the whole screen was redrawn the
slow way while it was up. Now only the banner is; the picture around it is drawn as fast as
ever. With a banner showing, Bars at 160x45 costs about 14% of a processor core instead of 38%.

Busy, colourful frames are written about 2.5 times faster, through an optional
C extension. Without it, spektr uses its Python writer, as before.

We also looked at what spektr costs while a song plays, with real measurements, and
the modes were never the cost. The audio capture thread was: its library asked the
sound card for the same number about 560 times a second, and the key detector
re-worked the key on every 5 ms step. Both now do it as often as it can matter. The
audio analysis itself is about 30% cheaper too, and it gives exactly the same
answers: every frame it produces was checked, bit for bit, on 38,600 frames of real
music. Against 0.6.0, on the same test song and the same machine, Bars went from about
55% to about 40% of a processor core and JP Sequencer from about 52% to about 41%.
Starting up and memory are the same as before.

`spektr --list-modes` is about five times quicker (415 ms down to 83 ms).

The fine scenes with pixels got cheaper, picture for picture the same. Measured live in Windows
Terminal at 190x50, the author's own setup: a Lanterns picture went from about 28 ms to 13-22 ms
(the line where a scene steps down is 30 ms), and it now holds fine detail run after run. Three
things did it. The calm swell every scene gets on the music was float maths over every cell; it
is a lookup by colour now (4.5 ms down to about 1.5 at fine detail, for every scene). Lanterns
stopped making a new 4 MB array for each step of its frame (9.6 ms down to 5.3). And Higanbana's
opening, which redrew on every picture and always stepped down, redraws in the flower's box only
and never two pictures running.

</details>

<details>
<summary><b>On a Mac</b></summary>

There is a new guide, [docs/macos.md](https://github.com/MrEmoji27/spektr/blob/main/docs/macos.md):
what a Mac needs, how to route your music to spektr with BlackHole, and which terminal
to use. It says plainly that nobody has run spektr on a Mac yet. If you have one, a
report is very welcome.

The README now shows the install with `pipx`, `uv` and `pip`, and in a fresh environment.

</details>

<details>
<summary><b>The package is <code>spektr_audio</code> now</b></summary>

PyPI has an unrelated `spektr` package, and installing both into one
environment overwrote files. spektr's own package is now `spektr_audio`.

Nothing you type changes. The command is still `spektr`, and there is a second
one, `spektr-audio`, for when another program has already taken the short
name. If you start it through Python, that is `python -m spektr_audio` now, not `python -m spektr`. Your settings and `spektr.exe` are unchanged. Only code that imports
spektr sees the new name, and old plugins that import `spektr.api` still
load.

`pipx install spektr-audio` gives spektr an environment of its own, so it can
never meet that other package.

</details>

<details>
<summary><b>The code's comments moved</b></summary>

The long comments inside the code moved to
[docs/code-notes](https://github.com/MrEmoji27/spektr/blob/main/docs/code-notes/README.md),
one page per source file. spektr was built in debugging sessions with AI,
where long comments served as in-depth, compact descriptions of what each
part does and why. The code now keeps one line per function, and the words
moved with it.

</details>

<details>
<summary><b>What has not been checked</b></summary>

Tested by hand in Windows Terminal and by the test suite (about 4,660 tests) on Windows. The
Windows setup was installed and uninstalled silently into a fresh folder, and the Linux binary
and install.sh were run in WSL (Ubuntu 24.04) as a new user would. The one-line install was run on
Windows PowerShell 5.1 and in WSL under dash and bash: new, update, a broken download, a release that is not there, spektr
still running, PATH.
Not yet checked: the one-line install on a Mac, on Alpine and on Windows for ARM; Linux and macOS terminals, the Android app on a real phone, and these new
things with real music in a real terminal on anything but the author's machine: Falling Bricks
Wide's merged well, the rebuilt Boot and its control room, JP LED Wall, the reworked wild and
scene modes, the Lyric Line fonts and your own fonts, the startup screen, the banners' name
cards and styles, the twelve light themes, every hit and Gonio Beat on real music, the
Android stop wind-down, Christmas Tree with real music, the GPU-drawn modes on any Android GPU
but the author's tablet's, and
pixels and glow anywhere but Windows Terminal. If something looks wrong, the debugging guide says what to send.

</details>

<details>
<summary><b>Fixes</b></summary>

- **Panels fit a narrow terminal.** Under 48 columns settings lost its left side, where the names are.
- **Help is not covered.** Opening a panel folds a plain notice lying over it. Warnings stay.
- **A trusted plugin cannot stop spektr from starting**, not even one that calls `sys.exit()`.
- **No flicker under the sung line.** In Windows Terminal the words under a line being swept,
  and under the dots in a break, flickered: each frame's picture of that line wiped the top few
  pixels of the row below. It sends whole strips now.
- **Clicking a font picks it.** The Shift+F card ignored the mouse: a click only moved the
  cursor, so **get more fonts…** looked dead. A click is Enter now.
- **Night Train's houses stand on the hills**, walls and all, instead of floating on a slope.
- **Better timed words.** When the uploads of a song disagree, spektr takes the one most of them back,
  and uses the others to time the words inside its lines: typically 0.2 s off where it was 0.9.
- **The dots in a break no longer blink with the beat.** Each changes once, when it fills.
- **The chorus glow stays in its line on Android.** A line sung again glows, and that glow used
  to spill into the lines under it. It is half as wide now and kept inside its own line.
- **Lyrics takes every font.** Handwritten and pixel were left out; now you choose. TTY still needs
  fonts with every letter one width.
- **Lyrics stay clean.** A notice that closed over the lyrics no longer leaves its bar and letters
  behind, and the list no longer runs into the song's name at the top.
- **The fonts folder exists.** spektr makes it at start, so the help's path is real.
- **JP Stack no longer shows a bar before it is built.** Its peak lamps marked the music's level,
  ahead of the falling bricks; now they mark where the built bar topped out.
- **The JP meters are easier to read.** On Android the unlit bulbs are gone (on red themes they
  were a wall of colour). In the terminal they stay, as fainter dots.
- **JP Drift's tops fall, and JP Bars stays readable.** In Drift a bar's top bulb holds where
  the bar peaked, then falls after it. In Bars a falling bar's top peels off as one short block,
  instead of trails piling up the whole ladder.
- **Tamil and the other Indian scripts read right in Lyric Line, Lyrics and Bootleg.** A native
  line was printed by Windows Terminal, and once it played the letters piled onto each other.
  With pixels on, spektr draws those lines itself now, each script in its own free face (the tablet's); in
  Bootleg the line sits in a box in the middle of its frame, in the Gonios at the foot.
- **The help shows how to bring your own font.** Press `h`, go to the last page: the folder, the
  key (Shift+F), what TTY takes, and the fonts spektr found. Capital keys read "shift F" there now.
  The keys page has the font card's own keys (Tab, Delete, Ctrl+O, Ctrl+X twice, a click), and
  the fonts page says which styles carry the Indian scripts and Japanese.
- **The font list tells you what doesn't fit.** TTY is a terminal: it takes only fonts with every
  letter one width. Press Shift+F there and a warning says which fonts are left out, your own by name.
- **Every script, every lyric mode.** TTY now types Tamil, Hindi, Urdu and the rest itself,
  big, instead of handing them to the terminal. Thai, Lao, Khmer, Burmese, Tibetan, Amharic, Odia
  and more each get a proper face (Windows, pixels on). Tested: 22 scripts in six of the lyric modes.
- **Lyric Rain waits for you.** The line being sung holds in the middle until it is sung, then the
  rain moves on. And it rains in Tamil, Hindi, Urdu and the other scripts now (Windows), in
  their own letters.
- **The word-by-word sweep lights whole words** in Tamil and other Indian scripts, and in lines
  that mix kanji with Latin letters. It lit half words before.
- **Big lyrics are not cut off.** At the large sizes the line's top and bottom marks and the reading
  under it no longer run off the edge, and the reading is never bigger than the line.
- **Word-timed Japanese reads as Japanese.** Lyrics timed letter by letter showed with a space
  between every letter. Fixed.
- **No freeze at start.** spektr stopped for about a second just after it opened, while it
  made a pattern Night Train, the postcards and the morphs share. The pattern ships ready-made now.
- **The JP modes print no text.** No words, clocks, meter readouts, scales or numbers: the bars
  run the whole height, the pads fill the screen. JP Chords' chord name, in big block letters, is
  its picture and stays. JP Stack gets peak lamps. JP LED Wall's unlit pads are quiet on every
  theme.
- **Accelerando** runs a day a minute to ordinary music and races only on fast songs; a pause no
  longer sends the sky back to dawn. **Skyline:** no dark dot in the moon, a plane that reads as
  one. **Lanterns:** the moon keeps its size. **Arc Storm:** lightning flashes and dies away
  instead of hanging. **Night Train** holds 40 to 60 pictures a second. Its land is moonlit in a
  fine stipple that rides with it (it was ruled with lines), with snow on the high peaks and gravel
  streaming by. The train a drop sends past has an engine, carriages of lit windows with people in
  them, doors, wheels and a tail lamp, and takes 3 seconds to pass so you can see it.
- **The fine scenes with pixels** (Lanterns, Skyline, Lighthouse, Breakers, Vinyl, Accelerando,
  Spider Lily, Higanbana, Christmas Tree) hold their fine detail. Some gave 15 pictures a second
  with the computer mostly idle, and Lanterns sat right on the line where a scene steps down to
  coarse. At 190x50 in Windows Terminal: Christmas Tree 30 a second, Lanterns 26-30, each picture
  well under the line.
- **Lyric Line keeps up.** Its big letters are packed for the terminal in C now, 1.6 ms a picture
  where it took 19.
- **Vinyl draws three times faster**, 5 ms a picture where it took 16, so it keeps its fine grooves
  when the computer is busy.
- **Heavy load no longer leaves a scene coarse.** A spell of load stepped Lanterns down to coarse
  dots for the rest of the visit. It comes back to full detail about ten seconds after the load goes.
- **Higanbana keeps its fine detail while it opens.** It went coarse a few seconds in, every time,
  on an idle machine too: its opening was too slow a picture at fine detail.
- **Glow is cleaner on the fine scenes:** the faint fog between thousands of tiny dots is gone.
  **Lanterns:** the specks on the far hills are as fine as the sky's.
- **Scenic modes on quiet music.** Lanterns, Skyline and the other lofi scenes stood still on
  soft pieces and flickered on every hit. They follow the song's own level now, and swell and fade.
- **Wild modes by tempo.** The slam grows with the BPM: wild on fast music, calmer on slow songs.
- **Linux: quitting could hang or abort** when an audio recorder was still open. Fixed.
- **Lyric Line's spectrum backdrop** did nothing with smooth text. The faint bars show now.
- **Panel text came out double size.** With a big lyric line up, opening settings or switching
  lyrics to smooth left two rows of the screen double size, and the panel's text on them was
  doubled and pushed left. Rows go back to normal first now.
- **Panels.** Every key line shows its keys as small caps in the theme's accent. Short panels end
  where their words end, and no explanation is cut off any more.
- Pixels: a fine scene no longer falls to the coarse picture and stays there. Lyric Line, Lyric
  Gonio and Hollow show native-script words with pixels on. Retro no longer bounces on every beat.
- **Audio came back only on a restart** after the device dropped out (a USB DAC reset,
  Bluetooth headphones off, the laptop asleep). spektr now sees the stream die and opens it
  again, and with nothing to open it keeps looking every 2 seconds.
- **The rainbow theme forgot each mode's light.** Stars shone as bright as the moon, trails
  changed colour instead of fading. Now it keeps the light and colours each column, the colours
  sliding sideways; the flowing modes (Plasma, Chladni, Dither, the wild rides) keep the old
  loop through the picture. It also stopped repainting the whole screen every frame: in text,
  a quarter of the bytes and a third less work.
- **Your settings survive updates.** spektr only ever writes the settings you change, onto
  the file as it is, and leaves the rest alone; if you change nothing, the file is not
  touched. A settings file with a typo used to be replaced with the defaults when you quit;
  now it is kept as `config.json.unreadable`, and spektr tells you. The same goes for your
  loadouts.
- **The picture sat one row too low** whenever the header was showing, and jumped up a row
  when a banner appeared. It is in the right place now, banner or not.
- **A song title could send commands to your terminal.** Titles come from other
  programs, including any web page playing media, and the escape characters in one
  went straight to the screen. They are stripped now, along with the characters that
  make text read backwards.
- **A saved eco "on" did nothing after a restart**, and **eco "on" did not hold 30 fps**
  (it crept back up to your frame rate in seconds). Both fixed.
- **Quitting while eco had cut the bars saved 12 bars for good.** Your own bar count is
  kept now.
- **One bad audio value could spoil key detection for the rest of the session.** A
  glitchy audio driver can produce them. They are skipped now.
- **`spektr --doctor --save` crashed** in a folder it could not write to, such as an
  administrator prompt in `C:\Windows\System32`. It saves to your home folder instead,
  and says so.
- **Song titles never showed on a PC where Windows's media service does not answer**, and nothing
  said why. The ask is set aside after three seconds and not repeated until it ends (it used to
  leave a stuck task behind on every poll), `spektr --doctor` really asks and says so, and the app
  says so once. The fix for the PC itself is a restart; see the debugging guide.
- **The doctor cried wolf about code page 437** on a normal Windows Terminal, where it
  does not matter. It only warns when it really does.
- **The doctor called Windows Terminal "the old console window"** when `spektr.exe` was
  opened straight from Start or Run, and told you to change a font that was fine. It now
  asks Windows which window draws the screen.
- **A lyrics lookup could be cut off partway**, and an enormous answer could have been
  read whole. It is held until it finishes and capped at 2 MB.
- **The Windows setup's PATH.** Tick "Add spektr to PATH" and a terminal opened from the Start
  menu finds spektr at once, not after the next sign-in. Uninstalling takes it back off PATH.
- **The 0.6.0 Android app could not be updated over the 0.5.0 one**, because the new
  engine shipped under the old version number. The app has its own number again, 0.6.0,
  so this one installs over either.
- **The 0.6.0 Windows installer failed on every PC.** Fixed, as above.
- **Going full screen with `NO_COLOR` set crashed spektr.** Fixed.
- **Gonio was dimmer or brighter with the frame rate.** Its trail faded by the clock but
  took its ink by the frame, so with eco at 30 fps it drew dimmer. It is the same at
  any rate now, and at 60 exactly what it was.

</details>

<details>
<summary><b>On Android</b></summary>

![spektr starting on a tablet: the intro, then the home screen](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/android-hero.avif)

<sub>Cold start on the Lenovo Tab P11 Pro Gen 2 (11.2", 2560x1536): the intro, then home on Lanterns, drawn by the GPU, `ember`.</sub>

The port got a focused round of its own. It is version 0.6.0 of the app, and it feels like an
Android app now, not a terminal on a tablet.

**Tested on one device:** a Lenovo Tab P11 Pro Gen 2 (TB132FU): an 11.2-inch 2560x1536 OLED at 120 Hz, MediaTek Kompanio 1300T with a Mali-G77 MC9 GPU, Android 14. Everything in this
section was seen and measured there. It looks its best like that: a big screen, held sideways.
Phones and other GPUs should work, fitted to their screen, but nobody has looked yet.

**Look and controls**

- **It draws at 60, up to 120**, where it drew 30, with the picture rendered by the graphics
  chip. A GPU glow sits over it. Crosscurrent is drawn by a shader and holds 120.
- **Fine lines on a big screen.** Crosscurrent and the newest scenes are worked out on three
  times the tablet's dots, and Constellations draws its lines a third as thick: thin lines,
  not fat beads.
- **The deck.** One floating bar at the bottom, where a thumb reaches: the mode with its group,
  the theme with a swatch, shuffle, smooth, settings, and start or stop in the theme's accent.
  While capturing it hides itself four seconds after the last touch. When a player is
  playing, the deck also has its **previous, play/pause and next** buttons beside the mode, so
  changing songs takes one tap, not a trip to the music app.
- **Next stays next.** The deck's buttons move when a chip comes or goes with the mode. A quick second tap
  in the same spot is another "next", where it used to open a list.
- **Text you can read.** Quiet text takes what each theme needs, light themes too, and switches and choices
  tell a screen reader what is on.
- **Capture tells you what is wrong.** Refusing the microphone permission used to replace the whole app with an
  error. Now one line says what Android wants and opens the page for it. (spektr takes what the device plays,
  never the room.) A capture that cannot start or breaks off says so too.
- **The pickers are a panel on the right**, in groups, themes as swatches, and picking
  keeps the panel open so you judge the choice live. Shuffle is here (modes, themes or both).
- **Settings, one page at a time:** a menu down the left (lyrics, picture, motion, device, about)
  and that page's settings on the right. **About** shows the release, the app's own version, the
  device, what's new and the font licences, with a button that copies it all.
- **A livelier start.** A CRT beam, bars that rise and jump on three kicks, then "spektr" lands a
  letter at a time and zooms through into the home screen, in the theme last on screen.
- **The home name** is set in Orbitron, lit from inside by slow blobs of the theme's colours.
  At launch it arrives one of three ways, picked at random: it strikes like a neon sign, one
  character at a time, then the lava drifts through it; or a light streak draws each letter
  along its own strokes, ribbons of the theme's colours racing ahead of the ink, and now and
  then runs one letter again; or it bounces as a spectrum and locks into the letters, and now
  and then a wave of black LED cells drops through it.
  During a song in another script it sweeps into that language as soon as the song is found.
  The three arrivals work in every script it speaks, in reading order: Arabic is lit from the
  right. In another script the light streak runs round each letter's outline, the ribbons and the
  spark as for "spektr", and the letter fills as it lands.

  ![The name on the home screen arriving three ways: neon, a light streak along each letter's strokes, an equaliser](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/hero-intros.avif)

  <sub>The three intros on the tablet, <code>ruby</code>: neon, light streak, equaliser.</sub>

- **The quiet modes breathe on the home screen.** Before capture there is no sound, and the
  meters, the scopes, Warp and Twin Storms lay flat. They drift a little now: low bars
  swaying, a slow figure turning, stars moving, the storms turning slowly. Nothing to dance to, only a sign of life.
- **The home screen is a screensaver.** It keeps the tablet awake, and left alone for 20
  seconds the controls and the name fade away and the mode brightens to fill the screen, so
  nothing burns into an OLED. A touch brings it back. Settings, screensaver turns it off.
- **OLED protection.** The whole screen drifts a few pixels on a slow circle, too slow to see,
  so the still parts of a mode (a meter's scale, a skyline) never burn in. On by default.
- **Stop glides into home.** The music fades as a song's ending would, the picture settles and
  dims, and the home screen comes in over it: no black between a session and home. Tap start to
  change your mind, tap stop again to end it at once. Morph and fade are still in settings.

**Lyrics**

- **The lyric modes run here too**: allow notification access once and spektr reads the song
  from the player.
- **Lyrics and Lyric Line are real text**, set by Android itself: every script shaped, any size,
  the list gliding up at the screen's rate. **Lyric size** makes the words up to twice as big.
- **Songs in their own script**, with fonts made for Japanese, Hindi, Telugu, Malayalam and
  Tamil. **Native letters** (off by default) writes Indian songs that are only online in Latin
  letters back in their own script, for twelve languages. The styles and fonts to pick from are
  under **Fonts, yours to keep**.

**Picture and themes**

- **Your own themes.** "+ new theme" opens an editor on the theme on screen, with hue, saturation
  and lightness for each colour and the picture following as you drag. Saved themes sit in the
  picker marked (yours), in the same format as the desktop's.
- **The theme picker shows true black**: with it on, each swatch is what the screen will show.
- **44 modes drawn by the graphics chip at the screen's own detail**: the lo-fi scenes, the
  cosmos skies, Plasma, the Chladni plates, Kaleidoscope, the hearts, the tunnels, Warp, Auroras,
  Retro, Radial, Arcs, Riptide, Twin Storms, Maelstrom, Crosscurrent, the Needle meter and six of the JP machines, every bulb
  and pad a real lamp, the words in the app's own font. Python runs only the music; the picture is the
  terminal's, with smooth curves and thin lines where the cells were coarse.
- **A GPU test** in settings plays every GPU mode on your device and tells you which hold the
  frame rate, at what detail, which drop frames, and why.
- **Detail fits the device**: the app times each scene and picks how fine to draw it to keep the
  frame rate. Settings, picture, **scene detail** fixes it (sharp, balanced, light).
- **Landscape only**, both ways round: the scenes are laid out wide, and a big screen
  sideways is where they look best.
- **What the GPU needs**: OpenGL ES 3.0. Tested on that tablet's Mali-G77 MC9 at 60 fps; a weaker GPU draws
  coarser dots, and below that pick scene detail **light**. Star Trails wants ES 3.2 or float
  colour buffers, and auto detail wants the GPU timer; without them, cells and a fixed detail. A
  mode whose shader a phone's driver refuses falls back to cells, never a blank screen.
- **Smooth is kept per mode**, on for the maths modes like Chladni and Plasma. **Gonio Beat**
  runs here now too.

![four modes drawn by the GPU on a tablet: Skyline, Kaleidoscope, Chladni Flow and Locket Beat](https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/android-gpu.webp)

<sub>Drawn by the GPU on the tablet, live: Skyline (blade-runner), Kaleidoscope (plasma), Chladni Flow (deep-sea), Locket Beat (infrared).</sub>

**Under the hood**

- **About 100 MB less memory** with native letters on: the word lists are packed, same answers,
  quicker.
- **A doctor and crash reports** in settings, so a problem can be described, not guessed at.

</details>

## Which file

| You have | Do this |
|---|---|
| Windows | paste into PowerShell: `irm https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.ps1 \| iex` |
| Windows, no install | download `spektr.exe` and double-click it (starts a couple of seconds slower) |
| Windows, no install, quick start | unzip `spektr-windows.zip` anywhere and open `spektr.exe` in it |
| Windows, classic installer | `spektr-0.7.0.0-setup.exe` |
| Linux or macOS | paste into a terminal: `curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh \| sh` |
| Linux, no install | download `spektr`, then `chmod +x spektr` and run it. Needs Ubuntu 18.10, Debian 10, Fedora 29 or newer |
| Python | `pip install spektr-audio`, or `pipx install spektr-audio` to give it an environment of its own. Then run `spektr` |
| Android | `spektr-android-0.6.0-arm64-v8a.apk`, Android 10 or newer, OpenGL ES 3.0; tested on a Lenovo Tab P11 Pro Gen 2 (11.2", 2560x1536), landscape |

Windows may warn the first time because the app isn't signed: choose **More
info**, then **Run anyway**.

---

> **A note from me.** This one is big. spektr has lyric modes now, with real lyric support,
> and the lyric settings have a page of their own. Your own fonts work. The terminal can glow,
> and on a terminal that draws sixel the dots are real pixels. The settings panel was reworked
> and closes with the same key that opens it. The Android port got a whole focused stretch of
> its own. A lot went in, and a lot did not go as planned, so I took some time off and came back
> to it until it ran smooth and I was happy with it.
>
> This is the last spektr of 2026. Python has its limits. It was the right first pick, friendly
> to a beginner, and I am glad of what it carried. But I want something better, even for a side
> project I do for the love of it. So in 2027 spektr moves to C++. Rust was on the table; I went
> with C++ because I am learning it and I have a game project in it too. There will be a few more
> Python updates, and the C++ spektr should land around mid 2027. Thanks to the AI agents that
> fixed and debugged the messy code with me. I am proud of this one.
>
> — zemo
