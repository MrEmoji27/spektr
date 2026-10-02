# `spektr_audio/ui/banner.py`

Notes for the pop-up banners (see [the index](../../README.md)). Added 2026-10-02.

## Why

The panels (settings, themes, modes, help) were redone in one shape: a surface,
a left bar in the accent colour, a bold title, rows with a tag column, a dim
hint. The banners, which are Textual toasts from `self.notify(...)`, kept
Textual's own look and read as prose. The startup check was one long paragraph
with a URL in the middle of it.

## How

Two parts.

- **Look.** CSS in `Spektr.CSS` (`ui/app.py`), next to the panel rules: `Toast`
  gets the panel surface, a `tall` left bar (colour by severity: accent,
  warning, error), a bold title, a muted body, width 62, padding 1 2 (a row above and below, two columns at the sides) and `max-width: 90%`.
  Short banners such as `mode — Bars` are still one plain line.
- **Layout.** `banner.rows()` writes a tag column and wraps the text so a long
  line hangs under its own column (`textwrap`, then the tag is padded; `[` is
  escaped after wrapping, because escaping adds a character). `compose()` adds a
  blank line and a dim hint. `show()` calls `app.notify` with the result and a
  width from `width_for(app)`, which gives way on a narrow terminal (a toast is
  90% of the screen at most).

Callers: `_show_startup_notes` (notes are `"tag: text"`, split by
`note_rows`), `action_show_status` (`status_banner` and `viz.level_rows`, which
is `level` as rows) and `_mode_disabled`. `viz.level` itself is unchanged.

## Gotchas

- `run_test()` turns notifications off. A test that wants a toast passes
  `notifications=True`.
- A toast's `size.width` is the content, 57 for a 62-wide toast (the bar and the
  padding take 5). The text width is 56 (`BODY`), and `width_for` takes 6 off 90% of a narrow window.
- Textual re-wraps anything wider than the toast, which would break the hanging
  indent. Keep `width` at or under the content width.

Made bigger on 2026-10-03 at the user's request: 48 wide with no vertical padding before.
