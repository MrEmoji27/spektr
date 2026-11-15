# `tools/tear_probe.py`

Counts torn frames on the real screen. Earlier probes were scratch and got lost; this one stays.

It opens a maximized Windows Terminal on a copy of the user's settings (glow off, never the real
folder), swaps Scatter for a mode that lights every dot, and makes Textual paint over the picture:
a full repaint four times a second, then a banner every 1.2 s. It grabs a strip of the screen
about 25 times a second. A grab is bad when ten pixel rows of the slab are dark (`band`) or the
slab is under 93% of its usual brightness (`dim`: text showing where pixels should be).

`--both` runs it without and with `ride_along`, so the two lines compare. `--no-ride` is the
before. Exit code 1 when the after has any bad grab.

Limits. The strip sits at 22% of the width, clear of banners, so it does not see the cells beside
a banner. It grabs slower than the screen refreshes: a fault one refresh long is caught about one
time in four. It needs the window in front; do not touch the machine for the 30 s it runs.

`--text` runs the slab as full blocks with pixels off, for the text writer.

One run in six showed a band in most grabs. Not a tear: the mouse was over the window, the header
and footer came up, and their rows are dark. The slab's top and bottom 45 pixel rows are left out
now (`EDGE`). If a run looks bad, run it again with the mouse elsewhere before believing it.
