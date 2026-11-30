# `spektr_audio/ui/keys.py`

The key line under every panel (settings, pickers, loadout, name prompt, help, welcome).

`hint("↑↓ choose · ←→ change · esc done")` gives Textual markup: each key in a small cap
(`$text-accent` on `$accent-muted`, bold), the words beside it left in the label's dim colour,
the parts two spaces apart. A word is a key when it is a named key (esc, enter, space...), one
character, or only arrows and signs. A `/` is a key only at the start of a part ("/ filter");
between two keys ("y / enter") it reads "or".

Why: the line was plain grey, set right under the explanation, and read as one more sentence of
it. The keys are what the eye hunts for.

The panels around it (2026-12-01, CSS in `ui/app.py`): the explanation box lost its blank first
row; the key line has a row of air above and below; settings, help, the name prompt and the
welcome end where their words end instead of running to the floor as an empty card. Settings
sizes its list to the terminal (`SettingsPanel.on_mount`) so the keys stay on screen; the
explanation gets the rows left, up to 12 (it was cut at 8: the lyrics lookup note lost its end).
