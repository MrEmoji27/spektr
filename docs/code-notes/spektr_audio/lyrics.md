# `spektr_audio/lyrics.py`

Written for this project, not moved out of code (see [the index](../README.md)).

## What this file is

The words of the song, and the clock they are sung on. Pure Python on
purpose: no Textual, no numpy, the standard library's `urllib` and nothing
else, so it can be read, tested and reasoned about on its own.

`urllib.request` is loaded on the first lookup, through the module's own `urlopen` and
`Request`. It drags in http, ssl and email: 28 ms and 1 MB that a session with no lyrics
never pays. The tests patch `lyrics.urlopen`, so the names stay.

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
* `[offset:+500]` moves every line, in milliseconds. Plus means sooner, as the LRC
  spec says. No line goes before zero. A broken offset is ignored.
* Only the tags at the front of a line are its times. A tag after a word times that
  one word (enhanced LRC: `<00:12.50>word`, or the same in square brackets). The word
  stamp is cut out and the spaces closed up. Before, the stamps were drawn as words,
  and a square-bracket stamp threw away every word before it.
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

Two more sources were tried and left out on 2026-10-03: NetEase (`music.163.com`) fails its TLS
handshake on some networks, and lyrics.ovh's certificate has expired. The check is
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

Worst case was eight requests: lrclib twice, Kugou's search and two downloads, Kuwo's
search and two lyrics. Since 2026-10-09 it is 17, see below, plus busy retries.

## NetEase, QQ Music and JioSaavn (2026-10-09)

Hindi, Telugu, Tamil and other Asian songs needed more sources.

- `_netease`: `music.163.com/api/search/get?s=<title artist>&type=1`, then
  `api/song/lyric?id=<id>&lv=1&kv=1&tv=-1` (`tv=-1`: no translation). The LRC is in
  `lrc.lyric`. Durations are milliseconds. Sent with `Referer: https://music.163.com/`.
- `_qq`: `c.y.qq.com/soso/fcgi-bin/client_search_cp?w=..&format=json`, then
  `lyric/fcgi-bin/fcg_query_lyric_new.fcg?songmid=..&nobase64=1`. The lyric comes back with
  every bracket, colon and newline as an HTML entity (`&#91;00&#58;01...`), so it is
  unescaped before `parse_lrc`. `interval` is seconds. `Referer: https://y.qq.com/`.
- Both run after Kuwo, in the same loop, only while nothing timed is found. Same rules:
  `_same_song` with the length, `SAME_LENGTH_S`, at most two lyric downloads each
  (`NETEASE_TRIES`, `QQ_TRIES`), credits out (`_timed`).
- `_jiosaavn`: asked only when nobody found any words at all, because its words are never
  timed. `www.jiosaavn.com/api.php?__call=search.getResults`, candidates with
  `more_info.has_lyrics == "true"`, then `__call=lyrics.getLyrics&lyrics_id=<id>`. The words
  are one string with `<br>` between lines, in Latin letters (it spells Hindi and Telugu
  the way people type them). Titles are HTML-escaped (`&quot;`).
- The referer names the service's own site. It says nothing about this machine; the
  "only the title and the artist leave" test still holds.
- **Not tried live.** From India (where this was built) NetEase and QQ Music refuse the TLS
  handshake, so both were written to their known answers and tested with fakes. There they
  fail in under a tenth of a second and cost nothing. JioSaavn was tried live.
- Worst case: lrclib 2, Kugou 3, Kuwo 3, NetEase 3, QQ 3, JioSaavn 3 = 17 requests, plus up
  to two busy retries each, all inside `FETCH_BUDGET_S`. A full miss took 6.9 s live.

## The cache

Memory only, for the session (`_SESSION_CACHE`, keyed on artist and title, lower case).
The words are never written to disk, on purpose (a miss is noted: `MISS_LOG`). A song with no lyrics is
remembered as `None` until spektr quits. A network failure, at any of the services, is not
remembered: a timeout is a bad day, not a song with no lyrics. That is why each request
returns a second value, whether the answer is worth keeping; only a 404 or a real answer is.

Capped at 32 songs (`_SESSION_CACHE_MAX`, 2026-11-09): past that the oldest goes, so a day of
listening does not hold every song's words. The 33rd song evicts the first; playing it again looks
it up again.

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
resyncs and forgotten when the song changes (`start`). Plus moves the clock on, so the words light
sooner: the `]` key, later, passes a minus.

The first version of this file only had the free clock and froze the words on one
line whenever the input read as silent (a quiet passage, or a low system volume).
Found 2026-09-29 by reading the whole data path before changing anything: the app
loop was fine, only the clock's gate was wrong.

## line_at

`line_at(lines, position)` gives the index of the line being sung and how far
through it we are, or `(-1, 0.0)` before the first line. The end of a line is
the start of the next one; the last line is assumed to run for
`LAST_LINE_S` (6 s), because there is no next timestamp to stop at.

The sweep is also capped by how long the line takes to sing (`_swept_s`): `SWEPT_BASE_S` (3 s) and
`SWEPT_PER_CELL_S` (0.07 s) per cell, never under `SWEPT_MIN_S` (4 s). Fitted 2026-12-22 to uploads with
a blank row where a line stops. It was `_sung_s`, 6 s at least, and the last words trailed by 2 s;
`_sung_s` still says how long the line is held before the dots.

Between close lines the sweep takes `SWEPT_SHARE` (0.85) of the gap, the rest is breath. Measured against
the voice (a recording with sound, a speech recogniser's word times): 0.90 suited one song, 0.70 the
other. A line crowded with words fills more of its gap than a sparse one, so its end can now light up
to half a second early; two songs are too few to fit that. `line_progress` takes `position` so real word
times are followed past the guessed end. The cap matters only before a long
gap. Take a three-second line, then twenty seconds of guitar with no blank line in the
file. The sweep used to crawl across all twenty, and Bootleg's burning word sat on the
first word for most of it. Now the line is done in its sung time and waits, whole, for
the next. A gap under four seconds changes nothing. Cells, not characters, so a Chinese
line (two cells a character) gets about 0.3 s a syllable.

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
- `_get` asks a busy server again. lrclib.net answers its search with `503`,
  `Retry-After: 1`, about one time in three (measured 2026-10-09: 4 of 8 in a row). Each
  of those used to be a miss for the whole song, and a miss by the network is not cached,
  so the next song might work and this one never did. Now a `429`, `502`, `503` or `504`
  is asked again after its `Retry-After` (or `BUSY_WAIT_S` with none), at most
  `BUSY_TRIES` (2) times, and never if the wait asked for is over `BUSY_MAX_WAIT_S`. A 404
  is never asked again: it is an answer.
- `_same_song` decides whether a catalogue's answer is this song. Measured on 20 Hindi,
  Telugu, Tamil and Malayalam hits and some Japanese and Korean ones (2026-10-09), every miss
  was a match thrown away, not a song the catalogues lacked:
  - **A title inside another.** The player says "Oo Antava", lrclib says "Oo Antava Oo Oo
    Antava": a ratio of 0.58, under `SAME_TITLE`. Now a title made of the other's whole
    words (`_inside`, at least `INSIDE_MIN` letters) is the song, but only with an artist to
    check as well. "Kesariya" is not inside "Kesariyaan".
  - **An artist in another script.** Kuwo has Lemon by 米津玄師, 256 s, timed. The player
    says Kenshi Yonezu. No letter of one meets the other, and the kanji do not romanise. When
    one name has Latin letters and the other has none, a close title and the same length
    (within `SAME_LENGTH_S`) decide it. Same script, other name: still no.
  - **Chinese catalogue decoration.** `Lemon-《Unnatural》日剧主题曲` is Lemon. `_DECOR` cuts
    from `-《` or `【` to the end in `clean_title`.
  - Kuwo sends `&` in artist names as the six characters `\u0026`; `_AMP` reads it back.
- Musixmatch was tried and left out (2026-10-09): its desktop API answers every song with
  the same made-up lyric to a client it does not trust. NetEase, QQ Music and JioSaavn were
  added later; see below.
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
| `NETEASE_SEARCH`, `NETEASE_LYRIC`, `NETEASE_TRIES` | NetEase Cloud Music's search and lyric, and how many candidates are fetched |
| `QQ_SEARCH`, `QQ_LYRIC`, `QQ_TRIES` | QQ Music's search and lyric (entity-escaped LRC) |
| `SAAVN_API`, `SAAVN_TRIES` | JioSaavn: plain words, asked last and only when nobody had any |
| `KUWO_SEARCH`, `KUWO_LYRIC`, `KUWO_TRIES` | Kuwo's search and lyrics, and how many of its candidates are fetched |
| `CHINESE_SONG` | at least this share of Chinese-only lines makes a song Chinese, so its lines are kept |
| `MAX_BODY` | the most bytes of an answer it reads; a real lyric is a few kilobytes |
| `UNSYNCED_STEP_S` | with no known length, plain lyrics step one line this often |
| `LAST_LINE_S` | how long the last line of a synced lyric is assumed to run on |
| `SWEPT_MIN_S`, `SWEPT_BASE_S`, `SWEPT_PER_CELL_S` | the longest a line's sweep may run: 3 s and 0.07 s a cell, 4 s at least |
| `SUNG_MIN_S`, `SUNG_PER_CELL_S` | how long a line is held before a break's dots: 6 s, or 0.15 s a cell if that is longer |
| `_TAG` | `[mm:ss]`, `[mm:ss.xx]`, `[mm:ss.xxx]` and `[mm:ss:xx]` |
| `_STAMP` | an enhanced-LRC word stamp, `<mm:ss.xx>`, cut out of the words |
| `_OFFSET` | `[offset:+ms]`, the file's own shift for every line |
| `INSIDE_MIN` | the shorter title must be this many letters before "one inside the other" counts |
| `BUSY_CODES`, `BUSY_TRIES`, `BUSY_WAIT_S`, `BUSY_MAX_WAIT_S` | a busy server (429, 502-504) is asked again twice, after its Retry-After if that is 2 s or less |
| `_DECOR`, `_AMP` | Chinese catalogue decoration cut from titles; Kuwo's `\u0026` read as `&` |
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

## Words that keep time, and the catalogues asked together (2026-10-09)

- `parse_lrc_marked(text)` returns `(time, line, marks)`: `marks` is each word's time from enhanced
  LRC stamps (`<mm:ss.xx>` or a `[mm:ss.xx]` after a word), the words before the first stamp taking
  the line's time; `None` without stamps, and for a line with several lead tags (whose stamps belong
  to one of them only). `[offset:]` moves them too. `parse_lrc` is that without the marks.
- `Lyrics.marks` maps `(time, line)` to those times. Keyed by time and text, not index, because
  `_strip_credits` drops lines and the sort moves them. Filled from lrclib.net and the catalogues
  that go through `_timed` (NetEase, QQ Music); Kuwo and plain lyrics have none.
- `paced(text, progress, marks, start, span)`: how far through a line's *cells* the singing is, from
  how far through its *time*. With marks: the word sung at that time, and how far into it. Without:
  time shared out by syllables (`_syllables`: vowel groups in Latin letters, one a letter elsewhere,
  so CJK counts a syllable a character). `sweep_span` is the span `line_at` sweeps over, pulled out
  so `line_progress` can use the same one. `Spektr._lyrics_words` calls
  `line_progress(found, pairs, index, progress)` right after `line_at`; the modes still sweep by
  `progress` as they always did, so none of them changed.
- `_ask_catalogues` asks Kugou, Kuwo, NetEase and QQ Music on four threads. The first in that order
  with timed words wins, as soon as every catalogue ahead of it has answered; nothing waits past the
  lookup's own deadline (`FETCH_BUDGET_S` from the start of `fetch`). A catalogue still out at the
  deadline counts as a network miss, so the miss is not remembered. The pool is shut down without
  waiting; a slow request finishes on its own thread. Live, a song nobody has: 6.9 s -> 3.5 s.

## The finder, measured (2026-11-07)

`tools/lyrics_bench.py`: 36 famous songs under the names players give them, each one's length taken
from lrclib by its clean name, so a miss is the finder's fault. Fixes that took it to 36/36 timed:
`_TWO_TITLES` / `_halves` (each half on lrclib before the slow catalogues), `_BRACKETS` with `<>`
and full-width brackets, `_EDIT` (TV size, short, radio edit: no length check), `_SPEED` and
`_stretched` (sped up, slowed: times scaled to the player's length), `NEAR_LENGTH_S` in `_choose`
(the closest timed copy within 30 s when none is within 3; a timed one beats untimed words of the
exact length), the other artists searched (`_search_as`), `_drop_header`. Native (`native=True`)
prefers the song's own script among timed copies (`_script_ok`, `lyrictext.own_script_share`) and
times them by the median of every upload (`_retime`). Timing always ranks first: untimed words in
the song's own script over timed romaji were tried and read as junk. A miss is appended to
`MISS_LOG` (set by the app: config dir on desktop, the app's files on Android), never sent.

## Breaks (2026-12-01)

`with_breaks` adds a blank line where the singing stops: after the line's sung time and
`BREAK_HOLD_S`, if `BREAK_MIN_S` or more remain. Every lyric mode already draws a blank line as a
wait, so they all follow. A blank line's sweep span is the whole wait. Used by the desktop's and
the tablet's row builders, not stored in `Lyrics`.

## Timed beats untimed, also against words in hand (2026-12-01)

Not native: the exact lookup could hand over untimed Latin words, and the search then only swapped
them for a timed **Latin** copy. A song whose one timed copy was in Devanagari stayed untimed and
ran ahead. Now, still untimed after the search's first pick, any timed copy of this song is taken.

## The catalogues hear the own-script half (2026-11-08)

First real miss off the tablet: YouTube Music named a Doraemon song "少年期 - Shounenki" by
"Tetsuya Takeda". lrclib has only plain words for it. Kuwo has it timed, filed as 少年期 by 武田铁矢.
The catalogues were asked with the whole name, and the romaji tail made their searches come back
empty. `_catalogue_title` hands them only the half in the song's own script, when one half is
mostly non-Latin and the other has none of it; any other name goes whole. The artist in another
script still needs the same length to match (`_same_song`), which the player always gives.
`tools/lyrics_bench.py` has the case (37 now); its length fallback takes any lrclib record's
length when no timed one exists. Bench: 37/37 timed, Latin and native.

The tablet's own miss log was empty: it only gets a line when a song ends with no words at all.
Plain words where timed ones exist are not logged. They are the next thing to log.

## Words timed for another cut (2026-11-09)

Every lrclib upload of Junko Yagami's "Mizuiro no Ame" is filed as 202-204 s long, and every one
times its words from 2:01 to 5:41: the 6:12 album cut's times on the single's record. The player
said 3:24. The words sat on the waiting dots for two minutes, then ran past the end of the song.

`_overruns(lines, length)`: timed words whose last line comes more than `OVERRUN_S` (10 s) after the
recording ends are not this recording's. Checked twice:

- In `_from_payload`, against the record's own length: an upload that disagrees with itself falls
  back to its plain words, so the fetch goes on to ask the other catalogues for timed ones. For
  this song NetEase/QQ had them, 0:08 to 2:39.
- At the end of `fetch`, against the player's length (`played`), whatever the source:
  `_untimed(found)` keeps the words and drops the times. Untimed words scroll; wrong times lie.

The first line coming late is not checked: a long intro is real. Only the end is a sure tell.

## Comments moved 2026-11-09 (fewer-comments sweep)

### parse_lrc_marked

Every timed line in an LRC lyric, in time order, with each word's time when the file gives one.

The tags at the front of a line are its times. Any later tag, ``<mm:ss.xx>`` or ``[mm:ss.xx]``, times
the words after it (enhanced LRC); it is cut from the words and kept as that word's time. Words
before the first such stamp start with the line. A line with no stamps has ``None``.
``[offset:+ms]`` moves every time: plus is sooner.

### _overruns

Whether timed ``lines`` run past a recording ``length`` seconds long.

Every lrclib upload of Junko Yagami's "Mizuiro no Ame" (2026-11-09) is 202-204 s long and times
its words from 2:01 to 5:41, the 6:12 album cut's times: the app waited two minutes on the
dots, then sang the song's first line at its end. Timed like that, the words are not this
recording's, and showing them untimed is better than at the wrong time.

### _get

GET ``url`` as text. Returns ``(body, whether it is worth remembering)``.

``referer`` is for the music services that only answer a request that seems to come from their
own web player. It names their own site and nothing about this machine.

### _request

Ask lrclib.net for exactly this song. Returns ``(answer, whether it is worth remembering)``.

With the player's length lrclib matches within two seconds of it. Without, it takes any record of
that title and artist: a composer's two songs of one name, and the other one's words came back.

### clean_title

The title without the decoration players add: ``(From "Film")``, ``- Remastered 2011``,
and the Chinese catalogues' ``-《Unnatural》日剧主题曲``.

### _same_song

Whether a catalogue's answer is this song.

A close title, or (with an artist to check) one title made of the other's whole words. Then the
artist: a shared name, or a close one. An artist written in another script, 米津玄師 for Kenshi
Yonezu, cannot be compared by letters; then a close title and the same length must do it.

### _script_ok

Whether ``found`` is in the script wanted: in native, the song's own letters, whatever the
script (``lyrictext.own_script_share``: kana and kanji count as much as Malayalam); else not
mostly an Indian script, which the grid writes in Latin letters anyway.

### _choose

The best result that really is this song, or None.

``native``: the renderer can shape any script (Android, lyric script "native"), so a copy in
the song's own letters ranks above a romanised one, not below. First only copies within
SAME_LENGTH_S of the player's length; when none is, the closest within NEAR_LENGTH_S.

A timed copy a few seconds off beats untimed words of the exact length ("Fantasy",
Meiko Nakahara: timed at 258 s, untimed at 263-265, the player 265).

### _pick

the same name, another song: every catalogue below checks this too

Timed first, always: untimed words in the song's own script were tried over timed romaji
(2026-11-07) and read as "plain lyrics" junk. Then the script wanted, then the length.

### _retime

``found``'s lines at the median of every upload's time for them.

Each upload on lrclib is someone tapping along by hand: for Adholokam eight copies in Malayalam
disagree by 0.1-0.2 s a line, and the one chosen ran up to 0.47 s early (2026-11-07). The median
over all of them, in any script (a line is matched by time, not text), takes out the one
uploader's hand. Lines no other upload has near them keep their own time.

A median can swap two close lines: keep them in order.

Word times belong to the old line times: dropped rather than left out of step.

### _marks_of

The word times of the lines that have them, keyed by ``(time, line)``: that key survives credits
being dropped and lines being sorted, where an index would not.

### _qq

Timed words from QQ Music, for the same song and about the same length.

Its lyric comes back with every bracket, colon and newline written as an HTML entity.

### _ask_catalogues

Kugou, Kuwo, NetEase and QQ Music asked at once; the first in that order with timed words wins.

In a row a miss cost the four waits added up. Together it costs the slowest, and an answer is taken
as soon as every catalogue ahead of it has answered. Nothing waits past ``deadline``: a catalogue
that has not answered by then counts as a network miss (not remembered). ``(answer, remember)``.

### _drop_header

Without a heading line at the top ("紅蓮華 (TV Version) - LiSA", "Besame Mucho - Luis
Miguel") or a credit: any source can carry one, not only the catalogues.

### _catalogue_title

The name the catalogues hear: in "少年期 - Shounenki" only the half in the song's own script.
They file songs by their own names; the romaji tail makes their search come back empty
(2026-11-08, the tablet's Doraemon song: plain words only, Kuwo had it timed as 少年期).

### fetch

The words for this song, or ``None``. Never raises, never blocks a frame.

``native``: look for the words in the song's own script, whatever it is, not romanised.

a TV size, an edit, a sped-up copy: no recording is its length

lrclib ignored the length (an old record without one): not trusted

Native and still romaji: the catalogues have songs in their own script, but they are only
asked when the song's name is itself in one (README: they are asked only when lrclib has no
timed words; an English song's title is not sent to them for this).
Several artists: lrclib may file the song under any of them ("Pritam, Arijit Singh, ..."
is filed under Arijit Singh). One more search each, only when there are others.

Two titles in one: each half on lrclib before the slower catalogues, which could spend the
whole budget on a name no catalogue knows either (2026-11-07, The Cruel Angel's Thesis).

Last guard, on the player's own length: any source's times past the song's end are another cut's.

### _cells

How long ``text`` is for pacing: cells, or for an Indian script in its own letters, clusters
(one is about a syllable, and the native overlay sweeps by them).

### paced

How far through the letters of ``text`` the singing is, from how far through its time it is.

With a time for every word (``marks``), the sweep is on each word as it is sung. Without, time is
shared by syllables, not letters: "a" is quick and "extraordinary" takes its time. Both return a
fraction of the line's cells, the same measure the modes always swept by.

### line_progress

The sweep's progress through line ``index``: by its word times if it has them, else by syllables.
Only for timed lyrics; plain ones burn whole and are left alone.

### snap_sweep

``progress`` through ``text`` (a share of its cells) as ``how`` lights it.

"smooth" leaves it. "line" lights the whole line the moment it starts. "word" lights a word whole
as soon as the sweep reaches it: the share runs on to the end of the word it is in, and holds at
the end of the last word while the sweep crosses the space after it. A line without spaces
(Japanese, Chinese) has no words to snap to and goes on letter by letter.

Any space splits words, the wide Japanese one (U+3000) too: Japanese lyrics often part their
phrases with it, and a check for " " alone left those lines letter by letter (2026-11-08).

### line_at

Which line is being sung at ``position``, and how far through it.

The sweep runs to the next line's start, but never longer than the line takes to sing. A short line
before a long solo is done in seconds and then waits whole, instead of crawling across the solo.

## Stamps inside words (2026-12-08)

Enhanced LRC stamps can sit inside a word: Japanese timed letter by letter, English split into
syllables (`<1>Hel<2>lo`). `parse_lrc_marked` used to split each piece into words and join them
with spaces: "夜 の 電車". Now the stamps are cut out and nothing goes in their place; the words
are the whitespace words of what is left, each with the time of its first letter.

## One measure for the sweep (2026-12-08)

`paced` counts an Indian script (and Arabic) in clusters and the rest in cells. `snap_sweep`
counted everything in cells, so the word sweep lit half words in Tamil. It now uses the same
measure as `paced`. The stage's `sung_clusters` turns cells back into clusters by each cluster's
width: a kanji is two cells and one cluster.

## `_agreed`, `_votes` (2026-12-22)

lrclib's exact lookup gives one upload, not the best one. For a 435 s song it gave a copy whose first
line was at 12 s where the others say 65 to 67, with nothing after 264 s where they sing to 314.
`_retime` cannot mend that: it only moves lines that already have a neighbour within half a second.

Each different timing is scored by the share of its lines the others also have within a second, both
ways, so a missing line costs as much as an extra one. The same timing uploaded nine times is one
opinion. An end out of place costs `VOTE_MARGIN`: on lines alone the bad copy above lost by only 0.06,
too close to act on, because its middle is fine. Ends only count when two thirds of the others agree
where they are (some uploads leave out an ad-lib intro).

A copy takes over only when it leads by `VOTE_MARGIN`, so a good first answer is not traded for a
slightly different good one. Letters must match (own script, Indian script): the vote is about time.

With the exact answer in hand and "original" script no search was made before; now one is, held to
`VOTE_ASK_S`. A failed search changes nothing.

## `new_length` (2026-12-22)

Players may send a song's title first and its length after. A lookup without the length cannot tell
one cut from another, and the uploads cannot vote (`_agreed`). So both song followers (`ui/app.py`,
the tablet's `_Words`) remember the length they asked with and ask again when it comes or moves by
more than `SAME_LENGTH_S`. The words in hand stay up; an answer to the older question is dropped,
whichever comes back last. The session cache keys on the length too. The tablet prints one line a
lookup to the log: the length asked with, the lines, the first and last time. No title.

## `_copies`, `_anchored`, `_by_all` (2026-12-22)

`_by_all` is the whole use of the other uploads: pick the best copy (`_agreed`), put its lines at the
median (`_retime`), time words inside its lines (`_anchored`). A copy with word times of its own stops
after the first step.

`_copies` holds each different timing once. `_retime` counted re-uploads: one timing uploaded three
times pulled lines 0.4 s its way.

`_anchored`: a copy with 38 lines for a song others write in 43 joins sung lines. `paced` then spreads
the words by syllables over the whole span and knows nothing of the breath in the middle. A copy that
splits there has a line starting with the same three words, so its time is that word's time. Two
different copies within `ANCHOR_WINDOW_S` are needed, and at least half of those that split there.
Between known words the syllables still decide. The result is ordinary word times (`Lyrics.marks`),
so every lyric mode follows with no change.

Tested by hiding one upload at a time and timing its words from the rest, 12 songs, 77 words: median
error 0.92 -> 0.23 s, more than half a second off 73% -> 23%. Line starts are 0.23 s off by the same
test: that is how well people tap, and the floor for this method.

### from_video

A browser's player gives a video's name and its channel. The tab's own words come off ("(3) ", " - YouTube",
" | YouTube Music", the browser's name), and so do VEVO, Topic and Official after the artist. Brave, Vivaldi and Chromium are only
a browser right after "YouTube": "Sara Bareilles - Brave" is a song, and "(500) Days" with no tab words after it
keeps its number. A bar counts only right before "YouTube": "A Song | Part II" is a whole title. When the left half of
"Artist - Song" is the channel's name with the spaces ignored, the halves are the artist and the song.
When it is not (a lyric channel), `fetch` tries the halves that way only after the plain question found
nothing: "日本語 - English" titles look the same.

A video marked as one may be longer than the song by any amount. Its words are taken, without their times.
For anything else a song of another length is still another song.

### unreachable

Why lrclib's last request got no answer (no connection, or 429/503 to the end), or "". The app shows the state
`offline` for it and asks again after `LYRICS_AGAIN_S`; `none` is only said when the site did answer.

## What counts as an answer

`_ANSWERED_AT` moves only when lrclib.net read the question: JSON, or 404 or 400. A 403, a 451, a 5xx, and a 200 that is
not JSON (a filter, a login page) set `_FAILED` instead, so the screen says "could not reach" and asks again, and
`--doctor` has the reason. Counted as answers, they would look like a song without words.
