# `tools/readme_table.py`

Written for this project, not moved out of code (see [the index](../README.md)).

## What it is for

Adding a mode means the README's mode table has to grow by one row and the
right column shifts, which by hand is thirty-six rows of retyping and a
mistake in any of them shows as a mode that appears twice or not at all.

The README says the table is "in the order the picker cycles them, down the
left column and then the right", so the script reads the existing table,
pairs every name with its hand-written description, asks the live registry
(`modes.listed()`, minus `None`) what the order is now, and writes the table
back filled the same way. Descriptions are kept as they are: they are the
README's own shorter wording, not the blurbs from `--list-modes`. A new mode
has no description yet, so it is the one entry in `NEW` at the top.

It refuses to write if the table and the registry disagree in either
direction, which is the failure worth catching: a stale entry would otherwise
be carried along forever.

Run it after `tools/build_catalog.py` and before the counts are updated.
