"""The glow, switched from spektr's settings: the terminal's own shader, turned on or off for you.

spektr does not draw the glow. Windows Terminal and Ghostty run a pixel shader over everything they
draw, and ``shaders/glow.hlsl`` / ``glow.glsl`` is that shader. This module writes the one line of
the terminal's settings that loads it, and takes it out again.

- The shader is copied into spektr's config folder first, and the terminal is pointed at the copy.
  The package's own folder moves on an upgrade, and the .exe build unpacks to a new temp folder
  every run, so a path into either would break.
- Windows Terminal: the profile spektr runs in (``WT_PROFILE_ID``) gets
  ``experimental.pixelShaderPath``. The terminal reloads its settings by itself, so the glow is on
  at once. The settings file is JSON with comments allowed; it is read with comments stripped and
  written back as plain JSON, so ``settings.json.spektr-backup`` is kept beside it first, once.
- Ghostty: a ``# spektr glow`` line and the ``custom-shader = ...`` line under it, added to or
  taken from its config file (Ghostty has whole-line comments only). Ghostty reads it on its next
  config reload.
- A shader that is not spektr's is never removed or replaced: that is someone's own choice.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

MARK = "# spektr glow"
#: Said wherever the glow cannot be had: which terminals can load a shader, and which cannot.
NO_SHADER = ("This terminal cannot load a shader, so no glow here. It works in Windows Terminal (Windows) and Ghostty (Linux, macOS). Kitty, Alacritty, WezTerm, GNOME Terminal, Konsole, iTerm2, Terminal.app and the old Windows console have no way to load one.")
WT_KEY = "experimental.pixelShaderPath"
BACKUP = ".spektr-backup"


def terminal(env: dict | None = None) -> str | None:
    """``"windows-terminal"``, ``"ghostty"``, or None for a terminal with no shader to switch.
    None over ssh too: the settings file to change is on the other machine (termenv.py)."""
    env = os.environ if env is None else env
    if env.get("SSH_CONNECTION") or env.get("SSH_TTY") or env.get("SSH_CLIENT"):
        return None
    if env.get("WT_SESSION"):
        return "windows-terminal"
    if env.get("TERM_PROGRAM", "").lower() == "ghostty" or env.get("GHOSTTY_RESOURCES_DIR"):
        return "ghostty"
    return None


def _shader_source(kind: str) -> Path:
    name = "glow.hlsl" if kind == "windows-terminal" else "glow.glsl"
    return Path(__file__).resolve().parent / "shaders" / name


def installed_shader(kind: str, config_dir: Path | None = None) -> Path:
    """Copy the shader into spektr's config folder and return the copy: a path that stays put."""
    from . import config

    folder = (config_dir or config.config_dir()) / "shaders"
    folder.mkdir(parents=True, exist_ok=True)
    src = _shader_source(kind)
    dst = folder / src.name
    if not dst.exists() or dst.read_bytes() != src.read_bytes():
        shutil.copyfile(src, dst)
    return dst


# ── the lyric modes' tighter glow ────────────────────────────────────────────

#: In a lyric mode the glow reaches this far, this strong: words sit in lines close together, and the
#: full glow (16 px) ran from the big line into the lines under it (user, 2026-12-09). The picture
#: modes keep the full glow.
LYRIC_RADIUS = 7.0
LYRIC_STRENGTH = 0.7


def tight_source(text: str) -> str:
    """The shader with the lyric reach and strength in place of its own."""
    text = re.sub(r"(#define\s+RADIUS\s+)[0-9.]+", rf"\g<1>{LYRIC_RADIUS}", text, count=1)
    return re.sub(r"(#define\s+STRENGTH\s+)[0-9.]+", rf"\g<1>{LYRIC_STRENGTH}", text, count=1)


def tighten(on: bool, config_dir: Path | None = None) -> bool:
    """Rewrite the installed Windows Terminal shader tight (a lyric mode) or full (any other).
    The terminal reloads a shader whose file changes, so this is the whole switch; Ghostty only
    reads its shader at start, so it keeps the full one. Written only when it differs. True when
    the file changed."""
    from . import config

    dst = (config_dir or config.config_dir()) / "shaders" / "glow.hlsl"
    if not dst.exists():
        return False
    src = _shader_source("windows-terminal").read_text(encoding="utf-8")
    want = tight_source(src) if on else src
    try:
        if dst.read_text(encoding="utf-8") == want:
            return False
        dst.write_text(want, encoding="utf-8")
    except OSError:
        return False
    return True


# ── Windows Terminal ─────────────────────────────────────────────────────────


def wt_settings(env: dict | None = None) -> Path | None:
    """The settings.json of the Windows Terminal spektr is most likely running in."""
    env = os.environ if env is None else env
    local = env.get("LOCALAPPDATA")
    if not local:
        return None
    base = Path(local)
    found = sorted((base / "Packages").glob("Microsoft.WindowsTerminal*/LocalState/settings.json"))
    plain = base / "Microsoft" / "Windows Terminal" / "settings.json"
    if plain.exists():
        found.append(plain)
    stable = [p for p in found if "Preview" not in str(p) and "Canary" not in str(p)]
    return (stable or found or [None])[0]


def _strip_jsonc(text: str) -> str:
    """JSON with // and /* */ comments and trailing commas, as plain JSON. Strings are left alone."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def _read_wt(path: Path) -> dict:
    text = path.read_text(encoding="utf-8-sig")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return json.loads(_strip_jsonc(text))


def _write_wt(path: Path, data: dict) -> None:
    backup = path.with_name(path.name + BACKUP)
    if not backup.exists():
        shutil.copyfile(path, backup)
    tmp = path.with_name(path.name + ".spektr-tmp")
    tmp.write_text(json.dumps(data, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _wt_profile(data: dict, guid: str | None) -> dict | None:
    profiles = data.get("profiles")
    items = profiles.get("list") if isinstance(profiles, dict) else profiles
    if not isinstance(items, list) or not guid:
        return None
    want = guid.strip("{}").lower()
    for p in items:
        if isinstance(p, dict) and str(p.get("guid", "")).strip("{}").lower() == want:
            return p
    return None


def _is_ours(value) -> bool:
    """spektr's shader: named glow.hlsl, and in a spektr folder or headed as spektr's."""
    if not isinstance(value, str) or Path(value).name != "glow.hlsl":
        return False
    if "spektr" in value.lower():
        return True
    try:
        return "spektr glow" in Path(value).read_text(encoding="utf-8", errors="replace")[:200]
    except OSError:
        return False


# ── Ghostty ──────────────────────────────────────────────────────────────────


def ghostty_config(env: dict | None = None) -> Path:
    env = os.environ if env is None else env
    if sys.platform == "darwin":
        mac = Path.home() / "Library" / "Application Support" / "com.mitchellh.ghostty" / "config"
        if mac.exists():
            return mac
    base = Path(env.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "ghostty" / "config"


# ── The switch ───────────────────────────────────────────────────────────────


def state(env: dict | None = None) -> str:
    """``"on"``, ``"off"``, ``"other shader"``, or ``"not this terminal"``."""
    env = os.environ if env is None else env
    kind = terminal(env)
    try:
        if kind == "windows-terminal":
            path = wt_settings(env)
            if path is None:
                return "not this terminal"
            data = _read_wt(path)
            prof = _wt_profile(data, env.get("WT_PROFILE_ID"))
            defaults = (data.get("profiles") or {}).get("defaults", {}) if isinstance(data.get("profiles"), dict) else {}
            value = (prof or {}).get(WT_KEY, defaults.get(WT_KEY))
            if not value:
                return "off"
            return "on" if _is_ours(value) else "other shader"
        if kind == "ghostty":
            path = ghostty_config(env)
            text = path.read_text(encoding="utf-8") if path.exists() else ""
            if MARK in text:
                return "on"
            return "other shader" if re.search(r"^\s*custom-shader\s*=", text, re.M) else "off"
    except (OSError, ValueError):
        return "off"
    return "not this terminal"


def switch(on: bool, env: dict | None = None, config_dir: Path | None = None) -> str:
    """Turn the glow on or off in this terminal. Returns a sentence saying what happened."""
    env = os.environ if env is None else env
    kind = terminal(env)
    try:
        if kind == "windows-terminal":
            return _switch_wt(on, env, config_dir)
        if kind == "ghostty":
            return _switch_ghostty(on, env, config_dir)
    except (OSError, ValueError) as exc:
        return f"Could not change the terminal's settings: {exc}"
    return NO_SHADER


def _switch_wt(on: bool, env: dict, config_dir: Path | None) -> str:
    path = wt_settings(env)
    if path is None:
        return "Windows Terminal's settings file was not found."
    data = _read_wt(path)
    prof = _wt_profile(data, env.get("WT_PROFILE_ID"))
    where = "this profile"
    if prof is None:
        profiles = data.setdefault("profiles", {})
        if not isinstance(profiles, dict):
            return "Windows Terminal's profiles are laid out in a way spektr does not change."
        prof = profiles.setdefault("defaults", {})
        where = "every profile (this one is not in the settings file)"
    current = prof.get(WT_KEY)
    if current and not _is_ours(current):
        return f"This profile already runs another shader ({current}); spektr leaves it alone."
    if on:
        prof[WT_KEY] = str(installed_shader("windows-terminal", config_dir))
        _write_wt(path, data)
        return f"Glow on for {where}. Windows Terminal picks it up by itself."
    if current:
        del prof[WT_KEY]
        _write_wt(path, data)
    return "Glow off."


def _switch_ghostty(on: bool, env: dict, config_dir: Path | None) -> str:
    path = ghostty_config(env)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    lines, skip = [], False
    for ln in text.splitlines():
        if ln.strip() == MARK:
            skip = True                      # the marker, and the shader line under it
            continue
        if skip:
            skip = False
            if re.match(r"\s*custom-shader\s*=", ln):
                continue
        lines.append(ln)
    if on:
        if any(re.match(r"\s*custom-shader\s*=", ln) for ln in lines):
            return "Ghostty already runs another shader; spektr leaves it alone."
        shader = installed_shader("ghostty", config_dir).as_posix()
        lines += [MARK, f"custom-shader = {shader}"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return ("Glow on. Reload Ghostty's config (ctrl+shift+, or cmd+shift+,) to see it."
            if on else "Glow off. Reload Ghostty's config to see it go.")


# ── While spektr runs ────────────────────────────────────────────────────────
#
# The shader is a setting of the terminal, not of spektr, so it outlives spektr: the first
# version left a whole shell glowing after spektr quit. So spektr holds it only while it runs.
# `session_on` adds it and writes a marker saying where; `cleanup` takes out exactly that and
# deletes the marker. cleanup runs on a normal exit (atexit), when the console window is closed
# (a console control handler on Windows), from a watcher process the moment spektr's process ends
# however it ends, and at the next start as a last resort. A shader the user set by hand has no
# marker and is never touched.
#
# The watcher (2026-11-07): the glow stayed on with spektr gone after a native crash (no atexit,
# no handler) and after spektr was killed, until spektr next started. `_watch_from` starts a
# small hidden process (`spektr --glow-watch PID DIR`) that waits on spektr's process and then
# cleans up. The marker names the spektr that owns the glow, so the watcher of an old spektr
# never takes out the glow of a new one started straight after.

_ENV_KEYS = ("WT_SESSION", "WT_PROFILE_ID", "LOCALAPPDATA", "TERM_PROGRAM",
             "GHOSTTY_RESOURCES_DIR", "XDG_CONFIG_HOME")
_held: dict = {}


def _marker(config_dir: Path | None = None) -> Path:
    from . import config

    return (config_dir or config.config_dir()) / "shaders" / "glow-on.json"


def session_on(env: dict | None = None, config_dir: Path | None = None) -> str:
    """Turn the glow on for as long as spektr runs."""
    env = os.environ if env is None else env
    said = switch(True, env, config_dir)
    if state(env) == "on":
        mark = _marker(config_dir)
        mark.parent.mkdir(parents=True, exist_ok=True)
        held = {k: env[k] for k in _ENV_KEYS if k in env}
        held["pid"] = os.getpid()
        mark.write_text(json.dumps(held), encoding="utf-8")
        _held["config_dir"] = config_dir
        _hook_exit()
        _watch_from(config_dir)
    return said


def cleanup(config_dir: Path | None = None, owner: int | None = None) -> str | None:
    """Take out the glow spektr put in, if it is still there. Returns what happened, or None.

    ``owner``: only if the glow is that spektr's (the watcher), not a newer one's."""
    mark = _marker(config_dir if config_dir is not None else _held.get("config_dir"))
    if not mark.exists():
        return None
    try:
        env = json.loads(mark.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        env = {}
    if owner is not None and isinstance(env, dict) and env.get("pid") not in (None, owner):
        return None
    said = None
    if isinstance(env, dict) and state(env) == "on":
        said = switch(False, env, config_dir)
    try:
        mark.unlink()
    except OSError:
        pass
    return said or "Glow off."


_hooked = False
_ctrl_handler = None
_watcher = None


def start_watcher(config_dir: Path | None) -> None:
    """The watcher for this spektr, glow or not: cli.py starts it before the app (termguard.py)."""
    _watch_from(config_dir)


def _watch_from(config_dir: Path | None) -> None:
    """Start the watcher for this spektr: once per run, never in tests (SPEKTR_NO_GLOW_WATCH)."""
    global _watcher
    if _watcher is not None or os.environ.get("SPEKTR_NO_GLOW_WATCH"):
        return
    import subprocess

    from . import config

    folder = str(config_dir or config.config_dir())
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--glow-watch", str(os.getpid()), folder]
    else:
        cmd = [sys.executable, "-m", "spektr_audio", "--glow-watch", str(os.getpid()), folder]
    kw: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL, "close_fds": True}
    if sys.platform == "win32":
        # Its own hidden console and process group: closing spektr's window or tab does not take
        # it down. Out of the terminal's job too, where the job allows that.
        flags = 0x08000000 | 0x00000200          # CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP
        for extra in (0x01000000, 0):            # CREATE_BREAKAWAY_FROM_JOB, then without
            try:
                _watcher = subprocess.Popen(cmd, creationflags=flags | extra, **kw)
                return
            except OSError:
                continue
    else:
        try:
            _watcher = subprocess.Popen(cmd, start_new_session=True, **kw)
        except OSError:
            pass


def watch(pid: int, config_dir: Path | None) -> int:
    """The watcher itself: wait for spektr ``pid`` to end, then give the terminal back if it died
    hard (termguard.py) and take out its glow. Started every run, glow or not (``start_watcher``)."""
    if sys.platform == "win32":
        import ctypes

        k = ctypes.windll.kernel32
        handle = k.OpenProcess(0x00100000, False, int(pid))      # SYNCHRONIZE
        if handle:
            k.WaitForSingleObject(handle, 0xFFFFFFFF)
            k.CloseHandle(handle)
    else:
        import time

        while True:
            try:
                os.kill(int(pid), 0)
            except ProcessLookupError:
                break
            except PermissionError:
                pass
            time.sleep(1.0)
    from . import termguard

    termguard.after(int(pid), config_dir)     # a hard death leaves the terminal in app modes
    cleanup(config_dir, owner=int(pid))
    return 0


def _hook_exit() -> None:
    """Run cleanup however spektr ends: a normal exit, or its console window being closed."""
    global _hooked, _ctrl_handler
    if _hooked:
        return
    _hooked = True
    import atexit

    atexit.register(lambda: cleanup())
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            handler_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)

            def on_ctrl(event: int) -> bool:
                if event in (2, 5, 6):          # close, log off, shut down: no atexit after these
                    cleanup()
                return False                    # let the next handler (and Python) carry on

            _ctrl_handler = handler_type(on_ctrl)
            ctypes.windll.kernel32.SetConsoleCtrlHandler(_ctrl_handler, True)
        except Exception:  # noqa: BLE001
            pass
