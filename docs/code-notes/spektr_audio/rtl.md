# `spektr_audio/rtl.py`

Written for this project, not moved out of code (see [the index](../README.md)). Added 2026-11-24.

## Why

Native script on the terminal (`render.direct.Screen.text_over`). Windows Terminal draws Arabic,
Persian and Urdu left to right and in loose letters: backwards and broken. Checked by eye.

## What it does

- `shape`: each Arabic letter swapped for its joined form, from the Unicode presentation forms.
  The table is read out of `unicodedata` decompositions (`<initial> 0628` and so on); nothing is
  typed in. A letter with an initial form joins both sides; one with only a final form joins the
  one before. Lam + alef become one ligature. Marks ride along and do not break a join.
- `visual`: shape, then turn the line round by groups (a letter and its marks). The line's
  direction is its first strong letter's: a Latin line with one Arabic word stays left to right.
  Runs of Latin and digits keep their own order; a neutral between two of one direction goes with
  them. Brackets in a right-to-left run are mirrored.

## What it does not do

The full Unicode bidi algorithm (embedding levels, isolates). Lyrics are one line of one language
with the odd English word or number; this covers that. Hebrew is not drawn anywhere (user's rule).
