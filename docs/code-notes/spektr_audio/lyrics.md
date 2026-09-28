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

Seconds into the song. `tick(dt, silent)` advances only while the input is not
silent, which is the whole reason it is a class rather than a float on the
view: the widget knows the frame time and whether the gate is shut, and the
mode knows neither.

It starts at `-0.5 * NOWPLAYING_POLL_SECONDS`. The OS media session gives a
title and an artist and no position (`platform/nowplaying.py`: `Track` has two
strings and nothing else), so there is nothing to read the true offset from,
and the clock has to be started at the moment we hear about the song instead.
Half a poll back pays for the delay between the song starting and the poll
noticing. A song that was already playing when spektr started is therefore
behind by however long it had been on: `[` and `]` exist for exactly that,
`LyricsClock.nudge`, and they are the sensitivity keys everywhere else.

Pausing the player also stops the clock (silence), and seeking does not: the
clock has no idea a seek happened and neither can we.

## line_at

`line_at(lines, position)` gives the index of the line being sung and how far
through it we are, or `(-1, 0.0)` before the first line. The end of a line is
the start of the next one; the last line is assumed to run for
`LAST_LINE_S` (6 s), because there is no next timestamp to stop at.

Two lines at the same second is a real thing in LRC files. The later of the
two wins, since it is the one that has just started, and the progress is
measured against the following line so nothing divides by zero.
