<!--
Body of the GitHub release for v0.6.5. Publishing:

    gh release create v0.6.5 --draft --title "spektr 0.6.5" \
      --notes-file docs/release-notes-0.6.5.md
    git tag -a v0.6.5 -m "spektr 0.6.5" && git push origin v0.6.5
    # the tag also runs publish-pypi.yml: trusted publishing on PyPI is
    # already set up (owner MrEmoji27, repository spektr, workflow
    # publish-pypi.yml)
    # once the exe, installer, Linux binary and APK are attached:
    gh release edit v0.6.5 --draft=false
-->

spektr could not hold the beat. It worked the beat out from the gaps between
the sounds it heard, and on real songs it had never met before, that mostly
did not work. Now it tracks the beat the way beat trackers do, and counts the
bars on the same clock. On 40 songs it had never heard, it now misses the
beat on 7 of them. Before, it missed it on 38.

**Beat found on 33 of 40 unheard songs (was 2) · one new visual**

### It holds the beat

- **It listens for where hits start**, then lines them up against each other,
  the way beat trackers do. Before, it looked at the gaps and guessed.
- **The bars are counted on that same clock**, so the bar and the beat agree.
- **Beats arrive on time.** They reach the picture within a few tens of
  milliseconds of the real one.
- **It is measured, not hoped for.** On 40 labelled songs from the RWC music
  set, the score went from 0.15 to 0.65, where 1 would be perfect. Seven
  songs are still mostly wrong, against 38 before.

The bench that measures this is new, in `tools/realmusic/`, and the note on it
is in
[docs/code-notes/spektr_audio/audio/tempo.md](https://github.com/MrEmoji27/spektr/blob/main/docs/code-notes/spektr_audio/audio/tempo.md).

### The pads move now

**JP Sequencer** and the new **JP LED Wall** play a show on every beat the
tracker finds, react to soft hits, and breathe with the music in between.
They used to sit still for four frames in ten. The wall used to be a grid of
big tiles with every drum throwing its own show at its own place on it, which
read as a mess. It is a wall of many small LEDs now, the spectrum glowing under
them, and one show at a time. A small director watches the music and changes
what the wall does as the song goes, so a build widens and quickens, a peak
strobes on the downbeat, and a breakdown leaves nothing but the hats.

### One new visual

| Visual | What you see |
|---|---|
| **JP LED Wall** | a wall of small LEDs, the spectrum glowing under them, and a show crossing the wall on every beat |

### When something looks wrong

`spektr --doctor` says what this machine is, what works on it, and what to do
about what does not. Every problem it prints points back to its own section
of
[docs/debugging.md](https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md).
That guide is new.

spektr runs the quick half of that check before it starts and warns you
first. Turn it off in settings (**check on start**) or skip it once with
`--no-check`.

### Installing stops failing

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
  PATH. Each one with the words you see and what to do.

### Faster

Busy, colourful frames are written about 2.5 times faster, through an optional
C extension. Without it, spektr uses its Python writer, as before.

### Shuffle

A new timing called **on the bar**: a switch waits for the next bar to start.
Shuffle also no longer overwrites the mode and theme you saved.

### The package is `spektr_audio` now

PyPI has an unrelated `spektr` package, and installing both into one
environment overwrote files. spektr's own package is now `spektr_audio`.

Nothing you type changes. The command is still `spektr`, and there is a second
one, `spektr-audio`, for when another program has already taken the short
name. Your settings and `spektr.exe` are unchanged. Only code that imports
spektr sees the new name, and old plugins that import `spektr.api` still
load.

`pipx install spektr-audio` gives spektr an environment of its own, so it can
never meet that other package.

### The code's comments moved

The long comments inside the code moved to
[docs/code-notes](https://github.com/MrEmoji27/spektr/blob/main/docs/code-notes/README.md),
one page per source file. spektr was built in debugging sessions with AI,
where long comments served as in-depth, compact descriptions of what each
part does and why. The code now keeps one line per function, and the words
moved with it.

### Which file

| You have | Do this |
|---|---|
| Windows | paste into PowerShell: `irm https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.ps1 \| iex` |
| Windows, no install | download `spektr.exe` and double-click it |
| Windows, classic installer | `spektr-0.6.5.0-setup.exe` |
| Linux or macOS | paste into a terminal: `curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh \| sh` |
| Linux, no install | download `spektr`, then `chmod +x spektr` and run it. Needs Ubuntu 18.10, Debian 10, Fedora 29 or newer |
| Python | `pip install spektr-audio`, or `pipx install spektr-audio` to give it an environment of its own. Then run `spektr` |
| Android | `spektr-android-0.5.0-arm64-v8a.apk`, Android 10 or newer |

Windows may warn the first time because the app isn't signed: choose **More
info**, then **Run anyway**.
