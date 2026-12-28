---
name: Something is broken
about: It crashed, it looks wrong, or it hears nothing
labels: bug
---

**What happened, and what should have happened?**


**How do I make it happen?** The mode, the keys you pressed, what was playing and in which player.


**Your system.** Run `spektr --doctor --save` and paste `spektr-doctor.txt` here. Read it first: it holds your settings.

```

```

**It crashed?** Paste what `spektr --crash-report` prints.

**No lyrics?** The last line of `lyrics-misses.txt` in spektr's settings folder says what it looked for. On Linux also
`playerctl -a metadata`.

**How did you install it, and when?** The install line, a download, or pip. The 0.7.0 files were replaced a few times
under the same number, so the date helps.
