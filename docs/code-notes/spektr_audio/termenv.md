# `spektr_audio/termenv.py`

Where spektr runs (2026-11-27): the terminal, the shell, the multiplexer, ssh. Before this, four
places guessed on their own: the doctor (`terminal_name`, `shell_name`), the glow
(`glow.terminal`), the double-size rows (`termcaps.double_lines`) and the sixel tricks in the
widget (which asked the glow whether this was Windows Terminal). They disagreed at the edges.

## `detect`

Variables first, the parents second. The variables are the ones terminals set for their children
(table in the module docstring). `TERM_PROGRAM=tmux` is skipped on purpose: tmux writes its own
name over the terminal's, so inside tmux the terminal comes from `LC_TERMINAL` or the rest, or
stays unknown. On Windows with no variable: the console window's class (`doctor._windows_console`,
`PseudoConsoleWindow` vs `ConsoleWindowClass`) and the parents. A pseudo console with only the
desktop above it (Explorer, Start, Run) is Windows Terminal taking the default-terminal hand-off
(`wt-default`; WT_SESSION is not set then). A pseudo console under a program spektr does not know
(Orca, Tabby, Hyper) is `pseudo-console`, and gets no Windows Terminal checks.

The live `detect()` caches the parents and the window class for the process (they cannot change)
and recomputes the rest when one of the variables it reads changes (`_KEYS`): the tests flip
`WT_SESSION` and expect the sixel path to follow.

Checked live 2026-11-27: WT + cmd, WT + pwsh, conhost + cmd, Git Bash mintty (pseudo console, so a
real console for Python), this agent's Orca shell (pseudo-console).

## `Env`

- `local_wt`: Windows Terminal (or its default-terminal hand-off) drawing spektr's own output,
  not through a multiplexer, not over ssh. The sixel tricks (an image may end on the last row; the
  cells under it are blanked once) and the double rows are safe only then.
- `shader`: `windows-terminal` or `ghostty`, never over ssh (the settings file is on the other
  machine).
- `sixel_through`: False in screen and zellij (they swallow sixel even when DA1 still says it).
- `set_var`: the shell's own syntax for advice the user pastes.

## `parent_names`

Windows: `CreateToolhelp32Snapshot` once, then walk the parent ids. POSIX: `/proc/<pid>/stat`, or
`ps` on macOS. Eight parents at most. Any failure gives an empty list: a guess never stops spektr.

## `no_console_reason`

`cli.main` asks this before building the app. No console to draw in or read keys from: say so and
exit 2. On Windows `isatty` is also true for `NUL` and other character devices, so the console is
asked (`GetConsoleMode` works on a console only). `SPEKTR_ALLOW_NO_TTY` skips it (the cli tests run
under pytest's captured output).
