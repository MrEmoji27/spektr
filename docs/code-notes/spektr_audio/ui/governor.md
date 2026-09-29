# `spektr_audio/ui/governor.py`

Written for this project (see [the index](../../README.md)). Added 2026-09-29.

## What it is

The controller behind **eco: auto**. It is pure logic: no timers, no widgets, no
system calls, so every rule is tested with plain numbers. The widget reads the
machine (`platform/power.py`), hands the governor a `Reading`, and applies the
level it answers with.

## Levels

| Level | Name | Frame rate ceiling |
|---|---|---|
| 0 | full quality | whatever the user asked for |
| 1 | easy | 45 |
| 2 | eco | 30 |
| 3 | minimal | 20 |

**Only the frame rate moves.** The bar count is deliberately left alone: changing
it resets every mode's state (`set_bands` clears the mode window), which would show
as a glitch each time the machine got busy. Eco "on" still cuts the bars, because
the user chose it.

## The rules

* **Power sets a floor, at once.** On battery the level is at least eco; a battery at
  or under `LOW_BATTERY` (20%) or battery saver on means minimal. Unknown power
  counts as plugged in. The floor can never be argued down by calm; it lifts when the
  power state does, then the normal recovery applies.
* **Stress** is any of: spektr's own share of the whole machine above `STRESS_SHARE`
  (0.30; its CPU seconds a second divided by the logical processors, so the same load is
  heavy on 2 cores and nothing on 16), frames taking over half their budget (`late`, the
  same test the widget's old fps ramp used), or the whole machine above `BUSY` (0.85)
  while spektr is using more than 5% of a share (a busy machine is not spektr's fault if
  spektr is nearly idle).
* **Calm** is own share under `CALM_SHARE` (0.15), not late, and the machine under
  `CALM_BUSY` (0.70). Between the two is neither: both timers reset and nothing moves.
* **Down is fast, up is slow.** Stress must last `DOWN_AFTER_S` (4 s) before a step
  down; calm must last `UP_AFTER_S` (20 s) before a step up; after any change nothing
  moves for `HOLD_S` (8 s). One level at a time in both directions. That is what stops
  it flapping, and most of the tests are about when it does not move.

## Why these numbers

They are starting points, chosen by reasoning, not measured on a range of machines
(the maintainer has one). On the measured test machine (synthetic song, Bars, 120x30)
spektr used about 40 to 55% of one core at 60 fps and about 45% at 30 fps, so on an
8-core machine its share is under 8% and it never moves, and on a 2-core machine it
sits near 25% and can tip over the line, which is the point. If real reports say it
eases off too eagerly or too late, the constants at the top of the file are the place.
