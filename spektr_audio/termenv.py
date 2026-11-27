"""Where spektr is running: which terminal, which shell, through what, and what that means.

The terminal tells spektr little about itself. Two answers come back from asking (termcaps.py: cell
size and sixel). The rest has to be read off the environment, the way people recognise a car by its
shape: variables the terminal sets for its children, ``TERM``, and, when those say nothing, the
processes spektr was started from (a shell, and above it a terminal or a console window).

``detect`` puts it all in one ``Env``. Everything that used to guess on its own (the doctor's
terminal and shell lines, the glow, the double-size lyric rows, how sixel is laid down) reads it
from here, so one fix to a guess fixes it everywhere.

The variables, terminal by terminal:

- Windows Terminal: ``WT_SESSION`` (and ``WT_PROFILE_ID``). Through tmux or ssh it can leak in from
  outside; ``SSH_CONNECTION`` means the pixels are drawn on another machine's terminal.
- VS Code ``TERM_PROGRAM=vscode``; WezTerm ``TERM_PROGRAM=WezTerm`` or ``WEZTERM_PANE``; Ghostty
  ``TERM_PROGRAM=ghostty`` or ``GHOSTTY_RESOURCES_DIR``; iTerm2 ``iTerm.app``; Apple Terminal
  ``Apple_Terminal``; mintty (Git Bash, MSYS2, Cygwin) ``TERM_PROGRAM=mintty``; kitty
  ``KITTY_WINDOW_ID`` or ``TERM=xterm-kitty``; Alacritty ``ALACRITTY_WINDOW_ID`` or
  ``TERM=alacritty``; Konsole ``KONSOLE_VERSION``; GNOME Terminal and other VTE terminals
  ``VTE_VERSION``; foot ``TERM=foot``; ConEmu and Cmder ``ConEmuANSI``; JetBrains
  ``TERMINAL_EMULATOR=JetBrains-JediTerm``.
- tmux sets ``TERM_PROGRAM=tmux`` over the terminal's own, so inside tmux the name comes from the
  other variables (``LC_TERMINAL`` for iTerm2), or stays unknown.
- No variable at all on Windows: the classic console window (conhost), told from a pseudo console
  by the window class (doctor.py), or by the parent processes.

Process names, when the variables say nothing: ``WindowsTerminal.exe``, ``Code.exe``,
``wezterm-gui.exe``, ``alacritty.exe``, ``mintty.exe``, ``ConEmu64.exe``; shells ``pwsh``,
``powershell``, ``cmd``, ``bash``, ``zsh``, ``fish``, ``nu``. The walk stops at eight parents.
"""
from __future__ import annotations

import functools
import os
import platform
import sys
from dataclasses import dataclass
from pathlib import Path

#: key -> the name people know it by.
TERMINALS = {
    "windows-terminal": "Windows Terminal",
    "wt-default": "Windows Terminal (as the default terminal)",
    "conhost": "classic console window (conhost)",
    "pseudo-console": "a terminal on a pseudo console (not Windows Terminal)",
    "vscode": "VS Code",
    "wezterm": "WezTerm",
    "ghostty": "Ghostty",
    "kitty": "kitty",
    "alacritty": "Alacritty",
    "iterm2": "iTerm2",
    "apple-terminal": "Apple Terminal",
    "mintty": "mintty (Git Bash, MSYS2, Cygwin)",
    "konsole": "Konsole",
    "vte": "GNOME Terminal (or another VTE terminal)",
    "foot": "foot",
    "conemu": "ConEmu",
    "jetbrains": "JetBrains terminal",
    "xterm": "xterm",
    "unknown": "unknown",
}

SHELLS = {
    "pwsh": "PowerShell 7",
    "powershell": "Windows PowerShell 5.1",
    "cmd": "cmd",
    "bash": "bash",
    "zsh": "zsh",
    "fish": "fish",
    "nu": "nushell",
    "sh": "sh",
    "unknown": "unknown",
}

# Terminals with full 24-bit colour, whatever COLORTERM says.
_TRUECOLOR = {"windows-terminal", "wt-default", "pseudo-console", "vscode", "wezterm", "ghostty", "kitty", "alacritty", "iterm2",
              "konsole", "vte", "foot", "mintty", "conemu", "jetbrains"}

_PROC_TERMINALS = {
    "windowsterminal": "windows-terminal", "openconsole": "windows-terminal",
    "code": "vscode", "code - insiders": "vscode", "cursor": "vscode", "windsurf": "vscode",
    "wezterm-gui": "wezterm", "wezterm": "wezterm", "alacritty": "alacritty",
    "mintty": "mintty", "conemu": "conemu", "conemu64": "conemu", "conemuc": "conemu",
    "conemuc64": "conemu", "kitty": "kitty", "ghostty": "ghostty", "konsole": "konsole",
    "gnome-terminal-server": "vte", "foot": "foot", "xterm": "xterm", "iterm2": "iterm2",
}

_PROC_SHELLS = {"pwsh": "pwsh", "powershell": "powershell", "cmd": "cmd", "bash": "bash",
                "zsh": "zsh", "fish": "fish", "nu": "nu", "sh": "sh", "dash": "sh"}

# Programs between the shell and spektr that are not terminals: Python itself, launchers,
# spektr's own exe, package runners.
_LAUNCHERS = {"python", "pythonw", "py", "python3", "spektr", "spektr-audio", "uv", "uvx",
              "pipx", "winpty", "winpty-agent", "conhost", "sudo", "node", "claude", "env",
              "login", "sshd", "tmux", "screen", "zellij"}
# The desktop itself: a console window opened straight from it is conhost.
_DESKTOP = {"explorer", "svchost", "services", "runtimebroker", "sihost", "userinit",
            "winlogon", "taskmgr", "launchd", "systemd", "init"}

PARENT_DEPTH = 8


@dataclass(frozen=True)
class Env:
    terminal: str = "unknown"          # a key of TERMINALS
    shell: str = "unknown"             # a key of SHELLS
    multiplexer: str | None = None     # "tmux", "screen", "zellij"
    ssh: bool = False                  # drawn on another machine's terminal
    system: str = ""                   # platform.system()

    @property
    def terminal_name(self) -> str:
        return TERMINALS.get(self.terminal, self.terminal)

    @property
    def shell_name(self) -> str:
        return SHELLS.get(self.shell, self.shell)

    @property
    def truecolor(self) -> bool | None:
        """True for terminals known to draw 24-bit colour; None when not known."""
        return True if self.terminal in _TRUECOLOR else None

    @property
    def local_wt(self) -> bool:
        """Windows Terminal drawing spektr's own output: not over ssh, not through a multiplexer.
        Its sixel tricks (an image may end on the last row; the cells under it are blanked once,
        not every frame) and its double-size rows are only safe then."""
        return (self.terminal in ("windows-terminal", "wt-default") and not self.ssh
                and self.multiplexer is None)

    @property
    def shader(self) -> str | None:
        """``"windows-terminal"`` or ``"ghostty"`` when the glow shader can be switched here."""
        if self.ssh:
            return None
        if self.terminal in ("windows-terminal", "ghostty"):
            return self.terminal
        return None

    @property
    def sixel_through(self) -> bool:
        """Whether a sixel image can reach the real terminal. GNU screen and zellij swallow it
        even when DA1 still says sixel; tmux answers DA1 for itself, so its answer is trusted."""
        return self.multiplexer not in ("screen", "zellij")

    def set_var(self, name: str, value: str) -> str:
        """How to set an environment variable in this shell, for advice the user will paste."""
        if self.shell in ("pwsh", "powershell"):
            return f"$env:{name}='{value}'"
        if self.shell == "cmd":
            return f"set {name}={value}"
        if self.shell == "fish":
            return f"set -x {name} {value}"
        if self.shell == "nu":
            return f"$env.{name} = '{value}'"
        if self.system == "Windows" and self.shell == "unknown":
            return f"$env:{name}='{value}' (PowerShell) or set {name}={value} (cmd)"
        return f"export {name}={value}"


def multiplexer(env) -> str | None:
    if env.get("TMUX"):
        return "tmux"
    if env.get("STY"):
        return "screen"
    if env.get("ZELLIJ"):
        return "zellij"
    term = (env.get("TERM", "") or "").lower()
    if term.startswith("screen"):
        return "screen"
    if term.startswith("tmux"):
        return "tmux"
    return None


def _name(path: str) -> str:
    base = Path(path.replace("\\", "/")).name.lower()
    return base[:-4] if base.endswith(".exe") else base.lstrip("-")


def terminal_from_env(env, system: str, host: str | None = None, parents=()) -> str:
    """The terminal's key, from the variables first, then the parent processes."""
    program = (env.get("TERM_PROGRAM", "") or "").lower()
    term = (env.get("TERM", "") or "").lower()
    if env.get("WT_SESSION") or env.get("WT_PROFILE_ID"):
        return "windows-terminal"
    by_program = {"vscode": "vscode", "wezterm": "wezterm", "ghostty": "ghostty",
                  "iterm.app": "iterm2", "apple_terminal": "apple-terminal", "mintty": "mintty"}
    if program in by_program:
        return by_program[program]
    for var, key in (("KITTY_WINDOW_ID", "kitty"), ("ALACRITTY_WINDOW_ID", "alacritty"),
                     ("WEZTERM_PANE", "wezterm"), ("GHOSTTY_RESOURCES_DIR", "ghostty"),
                     ("KONSOLE_VERSION", "konsole"), ("ConEmuANSI", "conemu"),
                     ("VTE_VERSION", "vte")):
        if env.get(var):
            return key
    if (env.get("TERMINAL_EMULATOR", "") or "").startswith("JetBrains"):
        return "jetbrains"
    if (env.get("LC_TERMINAL", "") or "") == "iTerm2":
        return "iterm2"
    for prefix, key in (("xterm-kitty", "kitty"), ("alacritty", "alacritty"), ("foot", "foot"),
                        ("xterm-ghostty", "ghostty"), ("wezterm", "wezterm")):
        if term.startswith(prefix):
            return key
    for p in parents:
        key = _PROC_TERMINALS.get(_name(p))
        if key:
            return key
    if system == "Windows":
        from .doctor import PSEUDO_HOST
        # Above the shells: the desktop (Explorer, Start, Run), or a program spektr does not know
        # (Orca, Tabby, Hyper...: a terminal of its own, on a pseudo console).
        above = [_name(p) for p in parents if _name(p) not in _PROC_SHELLS
                 and _name(p) not in _LAUNCHERS]
        foreign = bool(above) and above[0] not in _DESKTOP
        if host == PSEUDO_HOST:
            # Opened from the desktop on a pseudo console: Windows handed the window to the
            # default terminal, and only Windows Terminal takes that hand-off. WT_SESSION is not
            # set then.
            return "pseudo-console" if foreign else "wt-default"
        if host is None and foreign:
            return "pseudo-console"
        return "conhost"
    if term.startswith("xterm") and not program:
        return "xterm"
    return "unknown"


def shell_from_env(env, system: str, parents=()) -> str:
    """The shell spektr was started from: the nearest shell among the parents, else a guess from
    the variables (PowerShell adds its own folders to PSModulePath; they leak into children)."""
    for p in parents:
        key = _PROC_SHELLS.get(_name(p))
        if key:
            return key
    if system == "Windows":
        paths = env.get("PSModulePath", "")
        if env.get("POWERSHELL_DISTRIBUTION_CHANNEL") or "PowerShell\\7" in paths:
            return "pwsh"
        if paths and "Documents\\WindowsPowerShell" in paths:
            return "powershell"
        if env.get("PROMPT") and not env.get("MSYSTEM"):
            return "cmd"
        if env.get("MSYSTEM"):
            return "bash"
        return "unknown"
    shell = env.get("SHELL", "")
    return _PROC_SHELLS.get(_name(shell), "unknown") if shell else "unknown"


def parent_names(depth: int = PARENT_DEPTH) -> list[str]:
    """Names of the processes above this one, nearest first. Empty when they cannot be read."""
    try:
        if os.name == "nt":
            return _parents_windows(depth)
        return _parents_posix(depth)
    except Exception:  # noqa: BLE001 — a guess never stops spektr starting
        return []


def _parents_windows(depth: int) -> list[str]:
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]

    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k.CreateToolhelp32Snapshot(0x2, 0)          # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return []
    table = {}
    try:
        e = Entry()
        e.dwSize = ctypes.sizeof(Entry)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            table[e.th32ProcessID] = (e.th32ParentProcessID, e.szExeFile)
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    out, pid, seen = [], os.getpid(), set()
    while len(out) < depth:
        row = table.get(pid)
        if row is None or row[0] in seen or row[0] == 0:
            break
        seen.add(pid)
        pid = row[0]
        parent = table.get(pid)
        if parent is None:
            break
        out.append(parent[1])
    return out


def _parents_posix(depth: int) -> list[str]:
    out, pid = [], os.getppid()
    proc = Path("/proc")
    while pid > 1 and len(out) < depth:
        if proc.is_dir():
            stat = (proc / str(pid) / "stat").read_text()
            name = stat[stat.index("(") + 1:stat.rindex(")")]
            ppid = int(stat[stat.rindex(")") + 2:].split()[1])
        else:
            import subprocess
            row = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True,
                                 text=True, timeout=1).stdout.strip()
            if not row:
                break
            ppid_s, _, name = row.partition(" ")
            ppid = int(ppid_s)
            name = name.strip()
        out.append(name)
        pid = ppid
    return out


def detect(env=None, system: str | None = None, host: str | None = None, parents=None) -> Env:
    """Everything above for this process, or for the ``env``/``parents`` given (tests)."""
    if env is None and system is None and host is None and parents is None:
        return _here()
    env = os.environ if env is None else env
    system = platform.system() if system is None else system
    parents = parent_names() if parents is None else list(parents)
    ssh = bool(env.get("SSH_CONNECTION") or env.get("SSH_TTY") or env.get("SSH_CLIENT"))
    return Env(terminal=terminal_from_env(env, system, host, parents),
               shell=shell_from_env(env, system, parents),
               multiplexer=multiplexer(env), ssh=ssh, system=system)


_KEYS = ("WT_SESSION", "WT_PROFILE_ID", "TERM_PROGRAM", "TERM", "KITTY_WINDOW_ID",
         "ALACRITTY_WINDOW_ID", "WEZTERM_PANE", "GHOSTTY_RESOURCES_DIR", "KONSOLE_VERSION",
         "ConEmuANSI", "VTE_VERSION", "TERMINAL_EMULATOR", "LC_TERMINAL", "TMUX", "STY", "ZELLIJ",
         "SSH_CONNECTION", "SSH_TTY", "SSH_CLIENT", "PSModulePath",
         "POWERSHELL_DISTRIBUTION_CHANNEL", "PROMPT", "MSYSTEM", "SHELL")
_memo: dict = {}


@functools.lru_cache(maxsize=1)
def _process() -> tuple[str | None, tuple[str, ...]]:
    """The console window's class and the parent processes: fixed for the life of the process."""
    host = None
    if sys.platform == "win32":
        try:
            from .doctor import _windows_console
            host = _windows_console().get("host")
        except Exception:  # noqa: BLE001
            host = None
    return host, tuple(parent_names())


def _here() -> Env:
    """This process's Env, worked out again only when one of the variables it reads changes."""
    key = tuple(os.environ.get(k) for k in _KEYS)
    got = _memo.get(key)
    if got is None:
        host, parents = _process()
        got = _memo[key] = detect(dict(os.environ), platform.system(), host, parents)
    return got


def _is_terminal(stream) -> bool:
    """A terminal, not a pipe or a file. On Windows ``isatty`` is also true for ``NUL`` and other
    character devices, so the console itself is asked (GetConsoleMode works on a console only)."""
    try:
        if not stream.isatty():
            return False
        if os.name != "nt":
            return True
        import ctypes
        import msvcrt

        handle = msvcrt.get_osfhandle(stream.fileno())
        mode = ctypes.c_uint32()
        return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))
    except Exception:  # noqa: BLE001 — no fileno, closed, or no console API
        return False


def no_console_reason(env=None, system: str | None = None) -> str | None:
    """Why spektr cannot run here, before it tries: None when it can.

    Under mintty (Git Bash, MSYS2) a Windows program gets pipes, not a console, so Textual draws
    into mintty but never hears a key: the app looks alive and cannot be quit but by closing the
    window. With output piped away nothing is drawn at all."""
    env = os.environ if env is None else env
    system = platform.system() if system is None else system
    out_tty, in_tty = _is_terminal(sys.stdout), _is_terminal(sys.stdin)
    if env.get("SPEKTR_ALLOW_NO_TTY"):
        return None
    if system == "Windows" and not in_tty and (
            (env.get("TERM_PROGRAM", "") or "").lower() == "mintty" or env.get("MSYSTEM")):
        return ("spektr needs a real console, and mintty (Git Bash) gives Windows programs pipes "
                "instead, so no key would reach it. Run it through winpty "
                "(winpty spektr-audio), or open it in Windows Terminal.")
    if not out_tty:
        return ("spektr draws in a terminal, and its output is piped or redirected. Run it "
                "directly in a terminal window.")
    if not in_tty:
        return ("spektr reads keys from the terminal, and its input is piped or redirected. Run "
                "it directly in a terminal window.")
    return None
