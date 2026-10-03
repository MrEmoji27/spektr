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

## Kugou, the second source (2026-10-03)

Asked only when lrclib.net, exact and search, found no timed words. `_kugou` sends
`krcs.kugou.com/search` a keyword of `first artist - clean title`, and the song's length in
milliseconds when the player reports one (`Track.duration`, handed through `fetch(...,
duration=)`); Kugou ranks candidates by that length, which is what picks the original over
an acoustic cut of the same name. A candidate is taken only if `_same_song` agrees on the
title and the singer and, when both lengths are known, they are within `SAME_LENGTH_S`. At
most `KUGOU_TRIES` (2) candidates are downloaded (`lyrics.kugou.com/download`, `fmt=lrc`),
which answers JSON with the LRC base64-encoded in `content`. Kugou puts credits at the top:
`作词：…`, `Drums：FRANTS`, `Written by: …`, and a `Title - Artist` line at 0 s.
`_strip_credits` drops a line that matches `_CREDIT` (known roles before a colon) or `_ROLE`
(anything short before a full-width colon `：`, which is how Kugou writes every credit), and
a `Title - Artist` line in the first second. Lyrics that only exist under a title in another
script (YOASOBI's 夜に駆ける) do not match a romanised title; lrclib usually has those.

Two more sources were tried and left out on 2026-10-03: NetEase (`music.163.com`) fails its
TLS handshake on this user's network, and lyrics.ovh's certificate has expired. The check is
not switched off for a lyrics site.

A whole lookup has `FETCH_BUDGET_S` (12 s); a later service is skipped when less than a
second is left. Worst case is five requests: lrclib twice, one Kugou search, two downloads.

## Kuwo, the third source (2026-10-03)

Asked only when lrclib.net and Kugou found no timed words. `_kuwo_search` asks
`search.kuwo.cn/r.s` for `clean title first artist`; the answer is a Python-style literal
with single quotes, not JSON, so it is read with `ast.literal_eval` (which only reads
literals and never runs anything; anything else is a miss). Names come HTML-escaped
(`&nbsp;`, `&apos;`) and are unescaped before `_same_song`. Each result has `DURATION` in
seconds and `MUSICRID` (`MUSIC_<id>`); the same length rule as Kugou applies, and at most
`KUWO_TRIES` (2) are fetched from `www.kuwo.cn/openapi/v1/www/lyric/getlyric?musicId=<id>`,
which answers JSON with `data.lrclist`, a list of `{"lineLyric", "time"}`.

Kuwo puts a machine translation into Chinese after every line of a song that is not
Chinese, stamped with the next line's time, and opens with a line saying so.
`_drop_translations` leaves out every line written only in Chinese characters (`_han_only`)
unless at least `CHINESE_SONG` (70%) of the song's lines are, so a Chinese song keeps its
words, a Japanese line with kana is kept, and Korean (Hangul) and Hindi are untouched. A
blank line that shares a timestamp with a sung one is dropped too. Credits and the title
line go through `_strip_credits`, like Kugou's.

`_key` reduces a title to Latin words for matching. A title written only in Chinese
characters reduced to nothing, so it could never match, on any source; when there are no
Latin words it now compares the text in its own script instead.

Worst case is now eight requests: lrclib twice, Kugou's search and two downloads, Kuwo's
search and two lyrics.

## The cache

Memory only, for the session (`_SESSION_CACHE`, keyed on artist and title, lower case).
Nothing about a song is written to disk; the user asked for that. A song with no lyrics is
remembered as `None` until spektr quits. A network failure, at any of the services, is not
remembered: a timeout is a bad day, not a song with no lyrics. That is why each request
returns a second value, whether the answer is worth keeping; only a 404 or a real answer is.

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

## Moved out of the code (2026-10-03)

The module is pure Python on purpose: no Textual, no numpy, the standard library's
urllib and nothing else. The mode is handed one frozen `LyricsView` through `Ctx.lyric`
and reads it with `getattr` defaults, so a frame drawn with no app behind it still works.

- `parse_lrc`: metadata tags (`[ar:...]`, `[ti:...]`, `[length:...]`) are not times and
  are skipped; several tags in front of one line mean that line is sung at each of them.
  A timed line with no words is kept as `""`: it is an instrumental gap, and the last line
  must not hang on through it.
- `_call`: only a 404 or a real answer is worth remembering; a timeout or a refused
  connection is this machine's day, not the song's.
- `_choose`: timed beats untimed, and lyrics already in Latin letters beat the Indian
  scripts (a person spelled them, not a rule). When replacing lyrics that were found, only
  a Latin version of the same recording will do: about the same length, so its timestamps
  still fit.
- `LyricsClock`: with a media session that reports its position, the clock is anchored
  to it (`sync`) and runs with the wall clock between reports, paused when the player says
  it is paused. Without one it counts frames, pausing in silence (`tick`), and starts when
  the song is first seen. Either way `nudge` adds a hand-set offset, kept until the song
  changes.
- `line_at` returns `(-1, 0.0)` before the first line: there is nothing to draw yet.

| Name | What it is |
|---|---|
| `KUGOU_SEARCH`, `KUGOU_DOWNLOAD` | Kugou's lyric search and download, asked only when lrclib.net has no timed words |
| `FETCH_BUDGET_S` | 12 s: the whole lookup, every service together, gives up after this |
| `KUGOU_TRIES` | 2: Kugou candidates whose words are downloaded at most, per song |
| `KUWO_SEARCH`, `KUWO_LYRIC`, `KUWO_TRIES` | Kuwo's search and lyrics, and how many of its candidates are fetched |
| `CHINESE_SONG` | at least this share of Chinese-only lines makes a song Chinese, so its lines are kept |
| `MAX_BODY` | the most bytes of an answer it reads; a real lyric is a few kilobytes |
| `UNSYNCED_STEP_S` | with no known length, plain lyrics step one line this often |
| `LAST_LINE_S` | how long the last line of a synced lyric is assumed to run on |
| `_TAG` | `[mm:ss]`, `[mm:ss.xx]`, `[mm:ss.xxx]` and `[mm:ss:xx]` |
| `SAME_TITLE` | a search answer is the song only if its title is this close to the one asked for |
| `SAME_LENGTH_S` | timestamps from another recording only fit if it is about this long |
| `_SESSION_CACHE` | the answers, in memory for the session; nothing goes to disk |
| `_ROLE` | Kugou writes credits as `Role：Name`, a short role and a full-width colon |
| `JITTER_S` | a new position within this of the running clock is the player's rounding, not a seek: the clock is kept, so the words never jitter |

### The skip detection that did nothing (removed 2026-10-03)

An earlier commit that day (2b48b12) added `SKIP_S`, `LyricsClock._skipped` and
`skipped()`, described as "detect pause and skips more accurately". Nothing ever called
`skipped()`, so it changed nothing a user could see. It is gone. What actually handles a
seek is the re-anchor in `sync` (any jump past `JITTER_S` moves the clock) and, in the
Lyrics mode, the snap instead of a scroll when the line index jumps. A pause comes from the
player's own `playing` flag, read once a second (`LYRICS_POLL_SECONDS` in `ui/app.py`).
