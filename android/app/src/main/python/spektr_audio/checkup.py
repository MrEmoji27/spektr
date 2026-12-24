"""The doctor's deep checks: what this machine can do, measured, not guessed.

Platform-neutral. The desktop doctor (``spektr --doctor``) adds them after its terminal checks,
and the Android app calls ``engine_checks`` through its bridge. Each check returns
``doctor.Check`` rows; none of them raise. A check that cannot run says so as INFO.

Every number here is measured on the spot, in about two seconds in all: modes drawn at the real
size, the analyser run on a second of a test tone, a second of the real audio listened to.
"""

from __future__ import annotations

import math
import statistics
import time
from pathlib import Path

import numpy as np

from .doctor import BAD, INFO, OK, WARN, Check

#: Frames timed per mode, after warm-up frames that fill its caches.
_FRAMES, _WARM = 24, 8
#: Modes timed besides the user's own: the lightest, and two of the heaviest at any size.
_REFERENCE = ("Bars", "Pulse", "Crosscurrent")


def _ctx(w: int, h: int, k: int, state: dict, palette):
    """Frame ``k`` of a steady test beat: a moving spectrum, a hit twice a second."""
    from .analysis import N_BANDS
    from .modes import Ctx

    t = k / 60.0
    beat = (t * 2.0) % 1.0
    hit = 1.0 if beat < 0.12 else 0.35
    bands = np.clip(np.abs(np.sin(np.linspace(0.0, 3.0, N_BANDS) + t * 2.0)) * 0.8 * hit, 0.0, 1.0)
    wave = np.sin(np.linspace(0.0, 40.0, 512) + t * 10.0) * 0.7 * hit
    return Ctx(
        w=w, h=h, bands=bands, peaks=np.clip(bands * 1.05, 0, 1), bands_l=bands * 0.9, bands_r=bands,
        wave=wave, stereo=np.stack((wave, np.roll(wave, 7)), axis=1), frame=k, t=t, dt=1 / 60,
        energy=float(bands.mean()), silent=False, palette=palette, state=state, onset_seq=k // 30,
        onsets=1 if k % 30 == 0 else 0, onset_strength=0.8, flux=0.3, tempo_bpm=120.0, beat_phase=beat,
    )


def mode_ms(name: str, w: int, h: int) -> float | None:
    """Median build time of one frame of ``name`` at ``w`` x ``h``, in ms; None if it is not there."""
    from . import modes as M
    from .palette import BUILTIN, Palette

    try:
        m = M.get(name)
    except Exception:  # noqa: BLE001
        return None
    if m is None:
        return None
    pal = Palette(BUILTIN["gruvbox"])
    state: dict = {}
    for k in range(_WARM):
        m.fn(_ctx(w, h, k, state, pal))
    took = []
    for k in range(_WARM, _WARM + _FRAMES):
        c = _ctx(w, h, k, state, pal)
        t0 = time.perf_counter()
        m.fn(c)
        took.append(time.perf_counter() - t0)
    return statistics.median(took) * 1000.0


def speed(w: int, h: int, mode: str, fps: int) -> list[Check]:
    """How long the user's mode and the reference modes take a frame here, against the budget."""
    w, h = max(20, int(w)), max(8, int(h))
    budget = 1000.0 / max(1, min(int(fps), 240))
    out = []
    names = [mode] + [n for n in _REFERENCE if n != mode]
    for i, name in enumerate(names):
        try:
            ms = mode_ms(name, w, h)
        except Exception as exc:  # noqa: BLE001
            out.append(Check("speed", name, f"failed to draw: {type(exc).__name__}: {exc}", BAD,
                             "This mode crashed on a test beat. Fix: pick another mode, and send the "
                             "report from spektr --doctor --save with the bug."))
            continue
        if ms is None:
            continue
        share = ms / budget
        label = f"{ms:.1f} ms a frame at {w} x {h} ({share:.0%} of a frame at {fps} fps)"
        if i == 0 and share > 0.8:
            out.append(Check("speed", f"{name} (yours)", label, WARN,
                             f"Your mode takes most of the {budget:.1f} ms a frame has at {fps} fps, so "
                             "it will drop frames when anything else is busy. Fix: lower the frame rate "
                             "in settings (c), leave eco on auto, or make the window smaller."))
        else:
            out.append(Check("speed", name + (" (yours)" if i == 0 else ""), label, OK if share <= 0.8 else INFO))
    return out


def analyser() -> Check:
    """What the music analysis costs: one second of a test tone, timed hop by hop."""
    try:
        from .audio.analysis import HOP, Analyser, analyses_per_sec
        from .audio.capture import RingBuffer

        sr = 48000
        ring = RingBuffer(sr * 2)
        an = Analyser(ring, lambda: sr, clock=lambda: 0.0)
        t = np.arange(sr, dtype=np.float32) / sr
        tone = (0.3 * np.sin(2 * math.pi * 110.0 * t) * (np.sin(2 * math.pi * 2.0 * t) > 0)).astype(np.float32)
        ring.push(np.stack((tone, tone), axis=1)[: sr // 4])
        an._analyse_hops()
        rest = np.stack((tone, tone), axis=1)[sr // 4:]
        hops0 = an._at
        t0 = time.perf_counter()
        for start in range(0, rest.shape[0], 1024):
            ring.push(rest[start:start + 1024])
            an._analyse_hops()
        took = time.perf_counter() - t0
        hops = max(1, (an._at - hops0) // HOP)
        per = took / hops * 1000.0
        load = per * analyses_per_sec(sr) / 10.0
    except Exception as exc:  # noqa: BLE001
        return Check("speed", "music analysis", f"could not be timed: {type(exc).__name__}", INFO)
    value = f"{per:.2f} ms a hop, about {load:.0f}% of one core, all the time"
    if load > 60:
        return Check("speed", "music analysis", value, WARN,
                     "The analysis alone takes most of a core here, so frames will drop. Fix: close "
                     "other heavy programs, plug the laptop in, or set eco to on in settings (c).")
    return Check("speed", "music analysis", value, OK)


def listen(seconds: float = 1.0) -> Check:
    """Open the audio spektr would use and listen, so silence and sound can be told apart."""
    try:
        from .audio.capture import Capture
    except Exception as exc:  # noqa: BLE001
        return Check("audio", "hears", f"capture not available: {exc}", INFO)
    cap = Capture()
    try:
        cap.start()
    except Exception as exc:  # noqa: BLE001
        return Check("audio", "hears", f"could not open the audio: {type(exc).__name__}", BAD,
                     "spektr found a source but could not open it. Fix: run spektr --diagnose to "
                     "see every source and which one carries sound.")
    try:
        # The source opens on its own thread: wait up to three seconds for the first samples.
        until = time.monotonic() + 3.0
        while cap.ring.written == 0 and time.monotonic() < until:
            time.sleep(0.05)
        start = cap.ring.written
        time.sleep(seconds)
        got = cap.ring.written - start
        block = cap.ring.latest(min(max(got, 1), 48000))
    finally:
        try:
            cap.stop()
        except Exception:  # noqa: BLE001
            pass
    if got <= 0:
        return Check("audio", "hears", "no samples at all in a second", BAD,
                     "The audio opened but delivered nothing. Fix: run spektr --diagnose, and check "
                     "the playback device is the one in use.")
    if block is None:
        return Check("audio", "hears", f"{got} samples a second", OK)
    peak = float(np.abs(block).max()) if block.size else 0.0
    if peak <= 1e-6:
        return Check("audio", "hears", "digital silence", INFO,
                     "Audio arrives, but it is all zeros: nothing is playing, or it plays on another "
                     "device. Play something and run the doctor again.")
    db = 20.0 * math.log10(peak)
    return Check("audio", "hears", f"sound, peak {round(db) + 0:d} dB", OK)   # + 0: never "-0"


def fonts() -> Check:
    """The user's own FIGlet fonts (the letters of Lyric Line's grid styles): how many loaded, how many skipped and why."""
    try:
        from . import fonts as F

        n = F.load_user_fonts()
        skipped = list(getattr(F, "REJECTED", []))
    except Exception as exc:  # noqa: BLE001
        return Check("files", "figlet fonts", f"could not be read: {type(exc).__name__}", INFO)
    if skipped:
        names = ", ".join(f"{name} ({why})" for name, why in skipped[:3])
        more = f" and {len(skipped) - 3} more" if len(skipped) > 3 else ""
        return Check("files", "figlet fonts", f"{n} loaded, {len(skipped)} skipped", WARN,
                     f"Skipped: {names}{more}. Fix: spektr --list-fonts says what each needs.")
    return Check("files", "figlet fonts", f"{n} loaded", OK if n else INFO)


def lyric_faces() -> Check:
    """The faces spektr ships for real-text lyrics (fontstyles.FILES): all there, or which are not."""
    try:
        from . import fontstyles

        where = Path(__file__).resolve().parent / "fonts"
        gone = [f for f in fontstyles.FILES if not (where / f).is_file()]
    except Exception as exc:  # noqa: BLE001
        return Check("files", "lyric faces", f"could not be read: {type(exc).__name__}", INFO)
    if gone:
        more = f" and {len(gone) - 3} more" if len(gone) > 3 else ""
        return Check("files", "lyric faces", f"{len(gone)} of {len(fontstyles.FILES)} missing", WARN,
                     f"Missing: {', '.join(gone[:3])}{more}. Those styles fall back to clean. "
                     "Fix: install spektr again; the faces ship with it.")
    return Check("files", "lyric faces", f"{len(fontstyles.FILES)} shipped, all there", OK)


def letter_fonts() -> Check:
    """Your own .ttf/.otf for the lyric modes, dropped in or downloaded (ownfonts): how many, where."""
    try:
        from . import ownfonts

        mine = ownfonts.scan(fresh=True)
        where = ownfonts.folder()
    except Exception as exc:  # noqa: BLE001
        return Check("files", "letter fonts", f"could not be read: {type(exc).__name__}", INFO)
    if not mine:
        return Check("files", "letter fonts", f"none yet, in {_home(where)}", INFO)
    names = ", ".join(f.family for f in mine[:3]) + (f" and {len(mine) - 3} more" if len(mine) > 3 else "")
    return Check("files", "letter fonts", f"{len(mine)}: {names}", OK)


def lyrics_lookup(settings=None) -> Check:
    """Whether the lyrics site can be reached from here. Asked only when the lookup is on."""
    import time

    from . import lyrics

    if not getattr(settings, "lyrics_lookup", False):
        return Check("files", "lyrics lookup", "off", INFO,
                     "The lyric modes show no words until it is on: press c, open lyrics, turn lyrics lookup on.")
    started = time.monotonic()
    body, _ok = lyrics._get(f"{lyrics.LRCLIB_SEARCH}?q=queen", 5.0)
    if body is not None:
        return Check("files", "lyrics lookup", "on, lrclib.net answers", OK)
    why = lyrics.unreachable(started) or "it answered with an error"
    return Check("files", "lyrics lookup", f"on, but lrclib.net cannot be used: {why}", WARN,
                 "No words until it can. Look at the network, a VPN, a firewall or a DNS blocker, and the clock.")


def real_text() -> Check:
    """Whether the lyric modes can write real text (Windows GDI) or draw their words on the grid."""
    try:
        from .render import textraster

        ok = textraster.available()
    except Exception:  # noqa: BLE001
        ok = False
    if ok:
        return Check("files", "real text", "yes: Lyrics, Lyric Line and TTY can write real letters", OK)
    return Check("files", "real text", "no: the lyric modes draw their words on the grid", INFO,
                 "Real text needs Windows and pixels on. Elsewhere the words are drawn in dots, which "
                 "works everywhere; fonts and lyric size then do not apply.")


def _home(path) -> str:
    home = str(Path.home())
    text = str(path)
    return text.replace(home, "~", 1) if home and text.startswith(home) else text


def settings_file() -> Check:
    """Whether the settings file reads back, and the two settings that decide the cost."""
    try:
        from . import config

        s = config.load()
    except Exception as exc:  # noqa: BLE001
        return Check("files", "settings", f"could not be read: {type(exc).__name__}", WARN,
                     "Fix: delete the settings file; spektr writes a fresh one.")
    problem = getattr(s, "_problem", None)
    value = f"mode {s.mode}, {s.fps} fps, eco {s.eco}"
    if problem:
        return Check("files", "settings", value, WARN, problem + " Fix: nothing; set them again in settings (c).")
    return Check("files", "settings", value, OK)


def plugins() -> Check:
    """Plugins on disk: trusted, waiting for trust, broken."""
    try:
        from . import plugins as P

        found = P.discover()
    except Exception as exc:  # noqa: BLE001
        return Check("files", "plugins", f"could not be listed: {type(exc).__name__}", INFO)
    if not found:
        return Check("files", "plugins", "none installed", INFO)
    broken = [p.name for p in found if p.error]
    waiting = [p.name for p in found if not p.error and not p.trusted]
    value = f"{len(found)} found, {len(broken)} broken, {len(waiting)} not trusted yet"
    if broken:
        return Check("files", "plugins", value, WARN,
                     f"Broken: {', '.join(broken[:3])}. Fix: spektr plugins doctor says why.")
    if waiting:
        return Check("files", "plugins", value, INFO,
                     f"Not trusted, so not loaded: {', '.join(waiting[:3])}. spektr plugins trust <name> loads one.")
    return Check("files", "plugins", value, OK)


def packages() -> Check:
    """The libraries the numbers above depend on."""
    parts = [f"numpy {np.__version__}"]
    for name in ("textual", "soundcard", "sounddevice"):
        try:
            from importlib.metadata import version

            parts.append(f"{name} {version(name)}")
        except Exception:  # noqa: BLE001
            pass
    return Check("spektr", "libraries", ", ".join(parts), INFO)


def engine_checks(w: int, h: int, mode: str, fps: int) -> list[Check]:
    """The checks that need no terminal and no sound card: the Android app runs these."""
    out = [packages()]
    out += speed(w, h, mode, fps)
    out.append(analyser())
    out.append(fonts())
    return out


def crashes() -> Check:
    """Crash reports this machine has kept, newest first."""
    try:
        from . import crash

        found = sorted(crash.folder().glob("spektr-crash-*.txt"))
    except Exception:  # noqa: BLE001
        return Check("files", "crash reports", "could not be listed", INFO)
    if not found:
        return Check("files", "crash reports", "none", OK)
    return Check("files", "crash reports", f"{len(found)}, newest {found[-1].name}", INFO,
                 "spektr --crash-report prints the newest; send it to the developer.")
