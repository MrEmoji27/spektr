# `spektr_audio/lyrics.py`

Written for this project, not moved out of code (see [the index](../README.md)).

## What this file is

The words of the song, and the clock they are sung on. Pure Python on
purpose: no Textual, no numpy, the standard library's `urllib` and nothing
else, so it can be read, tested and reasoned about on its own.

The mode (`modes/lyrics.py`) never imports this. The app hands it one frozen
`LyricsView` through `Ctx.lyric`, and the mode reads that with `getattr`
defaults, so a frame drawn by the warmer or by a test with no app behind it
still works.

## parse_lrc

LRC is a file of other people's making and lrclib.net passes on whatever was
uploaded, so the reader is deliberately forgiving:

* `[mm:ss.xx]`, `[mm:ss.xxx]`, `[mm:ss]` and `[mm:ss:xx]` all parse. The
  fraction is scaled by its own length, so two digits are hundredths and
  three are thousandths.
* Several tags in front of one line mean the line is sung at each of them, so
  a repeated chorus is one line repeated rather than one.
* Metadata (`[ar:...]`, `[ti:...]`, `[length:03:58]`) is not a time and does
  not match: the tag pattern needs digits, a colon, then digits, and `[length`
  starts with a letter.
* Blank lines are dropped. They are verse spacing, and the mode spaces its
  own lines.
* The result is sorted by time, because a file that is not in order is common
  and the mode wants an index into it.

## fetch

`GET https://lrclib.net/api/get?track_name=..&artist_name=..` with a
`User-Agent` of `spektr/<version> (https://github.com/MrEmoji27/spektr)`, so
the service can see who is asking and answer a bug report with something
useful.

`lyrics.fetch()` never raises and never blocks a frame, and that is a
contract, not a hope: a 404, a timeout, a refused connection, an HTML error
page from a proxy and malformed JSON all come back as `None`. The call itself
runs on a thread (`asyncio.to_thread` in the app), so even the good path
cannot stutter a frame.

Which answer wins: `syncedLyrics` if it parses to any lines at all, else
`plainLyrics`. A `syncedLyrics` field with no timestamps in it (which happens)
falls through to the plain words rather than producing a timed empty thing.

## The cache

`config_dir()/lyrics-cache/<sha1 of artist and title>.json`, holding
`{"t": epoch, "synced": bool, "lyrics": [[seconds, line], ...]}` with
`lyrics: null` for a song that has none. Both the key and the folder come
from `config.config_dir()` and not `palette.config_dir()`: that function is
the one source of the config folder (invariant 2), and it is what `conftest`
redirects at test time, so a test run cannot write into the user's settings.

Two rules about what is remembered:

* A song that has words keeps them. They do not change.
* A song that has none is remembered for seven days (`MISS_TTL_S`), because
  new tracks appear on lrclib.net and asking again costs the user a month of
  a cached miss.

What is **not** remembered is a network failure. A timeout is a bad day, not a
song with no lyrics, and caching it would hide the words for a week. That is
why `_request` returns a second value: whether the answer is worth keeping.
Only a 404 or a real answer is.

## LyricsClock

Seconds into the song, two ways.

**Anchored** (`sync`): the media session reports the real position (see
`platform/nowplaying.py`, `Track.now`). The clock keeps that anchor and runs
with the wall clock from it, paused when the player is paused. The app re-reads
the session once a second while Lyrics is showing (`LYRICS_POLL_SECONDS`) and
calls `sync` again; a report within `JITTER_S` (0.4 s) of where the running clock
already is is ignored, so the players' rounding never makes the words jitter, and
anything bigger is a seek and moves the clock. A synced clock ignores `tick`.

**Free** (`tick`): a player that reports no position. The clock counts frames,
pauses in silence, and starts when the song is first seen, half a poll back to pay
for the delay. Silence is a loudness gate, not "the music stopped", so this mode
drifts across quiet passages; that is why anchoring is the main path.

`nudge` (the `[` and `]` keys) adds a hand-set offset on top of either, kept across
resyncs and forgotten when the song changes (`start`).

The first version of this file only had the free clock and froze the words on one
line whenever the input read as silent (a quiet passage, or a low system volume).
Found 2026-09-29 by reading the whole data path before changing anything: the app
loop was fine, only the clock's gate was wrong.

## line_at

`line_at(lines, position)` gives the index of the line being sung and how far
through it we are, or `(-1, 0.0)` before the first line. The end of a line is
the start of the next one; the last line is assumed to run for
`LAST_LINE_S` (6 s), because there is no next timestamp to stop at.

Two lines at the same second is a real thing in LRC files. The later of the
two wins, since it is the one that has just started, and the progress is
measured against the following line so nothing divides by zero.
