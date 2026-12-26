"""System audio capture into a ring buffer."""

from __future__ import annotations

import atexit
import os
import sys
import threading
import time
import weakref
from collections import deque
from typing import Callable, NamedTuple, Optional

import numpy as np

BLOCK = 256
RING_SECONDS = 1.0

PUSH_LOG = 4096

_HRESULTS = {
    0x800401F0: "CO_E_NOTINITIALIZED — COM was not initialised on this thread",
    0x80070005: "E_ACCESSDENIED — microphone/app permission is blocked in Windows privacy settings",
    0x88890001: "AUDCLNT_E_NOT_INITIALIZED",
    0x88890004: "AUDCLNT_E_DEVICE_INVALIDATED — the device was removed or reconfigured",
    0x8889000A: "AUDCLNT_E_DEVICE_IN_USE — another app holds it in exclusive mode",
    0x88890008: "AUDCLNT_E_UNSUPPORTED_FORMAT — the endpoint rejected this sample rate/channel count",
    0x8889000E: "AUDCLNT_E_SERVICE_NOT_RUNNING — the Windows Audio service is stopped",
}


_OPEN: "weakref.WeakSet[_LoopbackStream]" = weakref.WeakSet()
_CAPTURES: "weakref.WeakSet[Capture]" = weakref.WeakSet()
_HOOKED = False


def _close_open_streams() -> None:
    """At exit, before soundcard's own exit handler: stop every recorder still open and wait for
    its thread. On Linux soundcard's handler takes PulseAudio's lock, which a recorder in the
    middle of ``record`` is waiting on: with streams left open the process hung for good or
    aborted (three open: SIGABRT). The test suite left some open; a crash in the app can too."""
    for cap in list(_CAPTURES):          # first: no capture may open a new stream behind us
        cap.stop_asked = True
        cap._running = False
    for cap in list(_CAPTURES):
        t = cap._thread
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=1.0)
    streams = list(_OPEN)
    for st in streams:
        st.stop()
    for st in streams:
        st.close()
    if any(st._thread.is_alive() for st in streams):
        # A recorder that will not come out of record() holds PulseAudio's lock for good: skip
        # soundcard's drain-and-disconnect, the one step that waits on it. The OS closes the
        # connection when the process ends.
        pulse = getattr(sys.modules.get("soundcard.pulseaudio"), "_pulse", None)
        if pulse is not None:
            atexit.unregister(pulse._shutdown)


def _hook_exit() -> None:
    """Register ``_close_open_streams`` once, and only once soundcard is imported: atexit runs
    last in, first out, so it must come after soundcard's own handler to run before it."""
    global _HOOKED
    if not _HOOKED and "soundcard" in sys.modules:
        atexit.register(_close_open_streams)
        _HOOKED = True


def load_soundcard():
    """Import ``soundcard``, with the shutdown crash patched out."""
    import soundcard as sc

    _hook_exit()

    try:
        from soundcard import mediafoundation as _mf

        if not hasattr(_mf._COMLibrary, "com_loaded"):
            _mf._COMLibrary.com_loaded = False
    except Exception:  # noqa: BLE001 — not Windows, or the internals moved
        pass
    return sc


def install_shutdown_filter() -> None:
    """Swallow destructor noise from the audio libraries at interpreter exit."""
    previous = sys.unraisablehook

    def hook(unraisable):
        func = getattr(unraisable.object, "__qualname__", "") or ""
        module = getattr(unraisable.object, "__module__", "") or ""
        if func.endswith("__del__") and module.startswith(("soundcard", "sounddevice")):
            return
        previous(unraisable)

    sys.unraisablehook = hook


def _pkg_version(module, name: str) -> str:
    """Version of an installed package."""
    v = getattr(module, "__version__", None)
    if v:
        return str(v)
    try:
        from importlib.metadata import version

        return version(name)
    except Exception:  # noqa: BLE001
        return "unknown"


def explain_hresult(exc: BaseException) -> str:
    """Append a human reading to a bare COM error code, if we know it."""
    text = str(exc)
    for code, meaning in _HRESULTS.items():
        if f"{code:08x}" in text.lower() or f"{code:#x}" in text.lower():
            return f"{text}  [{meaning}]"
    return text


def _com_init() -> bool:
    """Give the calling thread a COM apartment."""
    if os.name != "nt":
        return False
    try:
        import ctypes

        COINIT_MULTITHREADED = 0x0
        hr = ctypes.windll.ole32.CoInitializeEx(None, COINIT_MULTITHREADED) & 0xFFFFFFFF
        if hr in (0x0, 0x1):
            return True
        return False
    except Exception:  # noqa: BLE001
        return False


def _com_uninit() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.ole32.CoUninitialize()
    except Exception:  # noqa: BLE001
        pass


#: The shortest wait between two looks at the sound card, in seconds.
MIN_POLL_S = 0.002


def _calm_soundcard() -> bool:
    """Stop soundcard's record loop from spinning; True when it was changed.

    While it waits for audio, ``soundcard`` asks the device for its period (a
    fresh COM call and allocations) and sleeps a quarter of it, over and over:
    about 560 looks a second, a fifth of the app's CPU. The period never changes
    while a stream is open, so it is asked once, and a wait is never shorter than
    ``MIN_POLL_S``. Timestamps come from sample counts, so this cannot move a beat.
    """
    try:
        from soundcard import mediafoundation as mf
    except Exception:  # noqa: BLE001 — not Windows, or not installed
        return False
    client = getattr(mf, "_AudioClient", None)
    period = getattr(client, "deviceperiod", None)
    real = getattr(mf, "time", None)
    if client is None or not isinstance(period, property) or real is None:
        return False
    if getattr(real, "spektr_calm", False):
        return False

    def cached(self):
        got = self.__dict__.get("_spektr_period")
        if got is None:
            got = self.__dict__["_spektr_period"] = period.fget(self)
        return got

    class _Time:
        spektr_calm = True

        def __getattr__(self, name):
            return getattr(real, name)

        def sleep(self, seconds):
            real.sleep(max(seconds, MIN_POLL_S))

    client.deviceperiod = property(cached)
    mf.time = _Time()
    return True


def default_tap(notes: "list[str] | None" = None) -> "Optional[Source]":
    """Loopback of whatever the OS currently calls the default output."""
    try:
        sc = load_soundcard()
        speaker = sc.default_speaker()
        mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
        return Source(
            mic,
            48000,
            max(1, min(2, int(getattr(mic, "channels", 2) or 2))),
            None,
            f"loopback: {speaker.name}",
            "loopback",
            "sc",
        )
    except Exception as exc:  # noqa: BLE001
        if notes is not None:
            notes.append(f"default output loopback unavailable: {explain_hresult(exc)}")
        return None


#: How often the capture asks the OS which output is the default (``Capture._settle``).
FOLLOW_CHECK_S = 1.0
#: An open source that has pushed nothing for this long is dead: a loopback pushes silence too
#: (measured 2026-11-27: 47,600 samples a second with nothing playing), so a stall means the device
#: went away (a USB DAC reset, Bluetooth headphones off, the laptop slept) and it is opened again.
STALL_S = 2.0
#: With no source to open at all, look again this often: the device may come back.
RETRY_S = 2.0


def default_output_name() -> str:
    """The OS default output's name, or "" when it cannot be read."""
    try:
        return str(load_soundcard().default_speaker().name)
    except Exception:  # noqa: BLE001
        return ""


def device_names(kind: str) -> "list[str]":
    """Names for the settings page: outputs to listen to ("system") or microphones ("mic")."""
    try:
        sc = load_soundcard()
        if kind == "mic":
            return [str(m.name) for m in sc.all_microphones(include_loopback=False)
                    if not getattr(m, "isloopback", False)]
        return [str(m.name) for m in sc.all_speakers()]
    except Exception:  # noqa: BLE001
        return []


class Source(NamedTuple):
    """One candidate capture device."""

    device: object
    samplerate: int
    channels: int
    extra: object
    label: str
    kind: str
    backend: str = "sd"

    @property
    def is_tap(self) -> bool:
        """True if this listens to output rather than to a room."""
        return self.kind in ("loopback", "monitor")


class _LoopbackStream:
    """A soundcard loopback recorder, pumped into the ring by its own thread."""

    def __init__(self, mic, samplerate: int, channels: int, blocksize: int, ring: "RingBuffer"):
        self._mic = mic
        self._sr = int(samplerate)
        self._ch = max(1, int(channels))
        self._bs = int(blocksize)
        self._ring = ring
        self._running = True
        self.error: BaseException | None = None
        self.pushed = 0
        self.opened = False
        self._ready = threading.Event()
        _OPEN.add(self)
        _hook_exit()                     # a device can come from soundcard without load_soundcard
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=5.0)
        if self.error is not None:
            raise self.error

    def _pump(self) -> None:
        mine = _com_init()
        _calm_soundcard()
        try:
            with self._mic.recorder(
                samplerate=self._sr, channels=self._ch, blocksize=self._bs
            ) as rec:
                self.opened = True
                self._ready.set()
                while self._running:
                    data = rec.record(numframes=self._bs)
                    if data is not None and len(data):
                        self.pushed += len(data)
                        self._ring.push(np.asarray(data, dtype=np.float32))
        except Exception as exc:  # noqa: BLE001
            self.error = exc
        finally:
            self._ready.set()
            if mine:
                _com_uninit()

    def stop(self) -> None:
        self._running = False

    def close(self) -> None:
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.5)


class RingBuffer:
    """Fixed-size circular buffer of interleaved stereo frames."""

    __slots__ = ("_buf", "_cap", "_fresh", "_lock", "_pushes", "_w", "_written")

    def __init__(self, capacity: int):
        self._cap = int(capacity)
        self._buf = np.zeros((self._cap, 2), dtype=np.float32)
        self._w = 0
        self._written = 0
        self._lock = threading.Lock()
        self._fresh = threading.Event()
        self._pushes: deque = deque(maxlen=PUSH_LOG)

    @property
    def written(self) -> int:
        return self._written

    def clear(self) -> None:
        with self._lock:
            self._buf[:] = 0.0
            self._w = 0
            self._written = 0
            self._pushes.clear()

    def push_log(self) -> list[tuple[int, float]]:
        """Recent pushes as (samples written after it, monotonic time), oldest first."""
        with self._lock:
            return list(self._pushes)

    def push(self, block: np.ndarray) -> None:
        """block: (n,) mono or (n, ch)."""
        if block.ndim == 1:
            block = block[:, None]
        if block.shape[1] == 1:
            block = np.repeat(block, 2, axis=1)
        elif block.shape[1] > 2:
            block = block[:, :2]

        n = block.shape[0]
        if n == 0:
            return
        if not np.isfinite(block).all():
            block = np.where(np.isfinite(block), block, 0.0)
        if n >= self._cap:
            block = block[-self._cap :]
            n = self._cap

        with self._lock:
            end = self._w + n
            if end <= self._cap:
                self._buf[self._w : end] = block
            else:
                split = self._cap - self._w
                self._buf[self._w :] = block[:split]
                self._buf[: end - self._cap] = block[split:]
            self._w = end % self._cap
            self._written += n
            self._pushes.append((self._written, time.monotonic()))
        self._fresh.set()

    def wait(self, timeout: float) -> None:
        """Sleep until the next :meth:`push`, or ``timeout`` seconds."""
        self._fresh.wait(timeout)
        self._fresh.clear()

    def latest(self, n: int) -> Optional[np.ndarray]:
        """The most recent n frames as ``(n, 2)``, or None if not filled yet."""
        return self.window(n, self._written)

    def window(self, n: int, end: int) -> Optional[np.ndarray]:
        """``n`` frames ending at absolute frame index ``end`` (exclusive)."""
        n = min(int(n), self._cap)
        with self._lock:
            if end < n or end > self._written:
                return None
            start = end - n
            if start < self._written - self._cap:
                return None
            s = start % self._cap
            if s + n <= self._cap:
                return self._buf[s : s + n].copy()
            split = self._cap - s
            out = np.empty((n, 2), dtype=np.float32)
            out[:split] = self._buf[s:]
            out[split:] = self._buf[: n - split]
            return out


def _shut(stream) -> None:
    """Stop and close a stream; closed even when stopping it fails."""
    if stream is None:
        return
    for step in (stream.stop, stream.close):
        try:
            step()
        except Exception:  # noqa: BLE001 — a device that is gone
            pass


class Capture:
    """Opens the best available loopback source and feeds a RingBuffer."""

    def __init__(self, device=None, on_status: Callable[[str], None] | None = None,
                 allow_mic: bool = False, source: str = "system", source_device: str = ""):
        self.ring = RingBuffer(int(48000 * RING_SECONDS))
        self.samplerate = 48000
        self.status = "starting capture…"
        self.label = ""
        self._forced = device
        self._allow_mic = allow_mic
        self._source = source if source in ("system", "mic") else "system"
        self._device_name = source_device or ""
        self._on_status = on_status
        self.on_mic = False
        self._stream = None
        self._running = False
        self._skip = 0
        self._skipped: list[str] = []
        self._cands: "list[Source] | None" = None
        self.notes: list[str] = []
        self._thread: threading.Thread | None = None
        self._session = 0
        self._own = threading.Lock()        # who holds ``_stream``: see ``_keep``
        _CAPTURES.add(self)

    #: Set by stop(): a start that was put off (the app starts capture after its first frame)
    #: must not undo a stop that came first.
    stop_asked = False

    def start(self) -> None:
        self.stop_asked = False
        try:
            self._cands = self.candidates()
        except Exception as exc:  # noqa: BLE001
            self._cands = None
            self.notes.append(f"enumeration on the calling thread failed: {exc}")

        with self._own:
            self._running = True
            self._session += 1
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.stop_asked = True
        self._running = False
        self._close()

    def set_source(self, source: str, device: str = "") -> None:
        """Listen to the system ("system") or a microphone ("mic"); ``device`` a name, or "" for
        the OS default of that kind. Reopens at once; manual picks are forgotten."""
        self._source = source if source in ("system", "mic") else "system"
        self._device_name = device or ""
        self._skip = 0
        self._reopen()

    @property
    def source(self) -> str:
        return self._source

    def next_source(self) -> None:
        """Drop the current source and reopen on the next candidate."""
        self._skip += 1
        self._reopen()

    def reset_source(self) -> None:
        """Forget manual picks and go back to the OS default output."""
        self._skip = 0
        self._reopen()

    def _reopen(self) -> None:
        self._running = False
        self._close()
        time.sleep(0.05)
        self.start()

    def _close(self, session: int | None = None) -> None:
        """Close what is open; with ``session``, only while that one is still the current one."""
        with self._own:
            if session is not None and session != self._session:
                return
            stream, self._stream = self._stream, None
        _shut(stream)

    def _keep(self, stream, session: int) -> bool:
        """Make ``stream`` the open one, or close it when the source was changed while it opened.

        Put over the new session's stream, as it was, that one lost its last reference while
        PortAudio still called into it, and the whole process died (an access violation, not an
        exception): the source changed a few times in a row could do it (2026-12-26)."""
        with self._own:
            if self._running and session == self._session:
                old, self._stream = self._stream, stream
                kept = True
            else:
                old, kept = stream, False
        _shut(old)
        return kept

    def _say(self, text: str) -> None:
        self.status = text
        from .. import crash
        crash.note(f"audio: {text}")
        if self._on_status:
            try:
                self._on_status(text)
            except Exception:
                pass

    def candidates(self) -> "list[Source]":
        """Ordered capture candidates, output taps first."""
        import sounddevice as sd

        out: list[Source] = []
        seen: set = set()

        if self._forced is not None:
            info = sd.query_devices(self._forced)
            loop = None
            if info["max_input_channels"] == 0:
                loop = sd.WasapiSettings(loopback=True)
            chans = int(info["max_output_channels"] or info["max_input_channels"] or 2)
            out.append(
                Source(
                    self._forced,
                    int(info.get("default_samplerate") or 48000),
                    max(1, min(2, chans)),
                    loop,
                    f"forced: {info['name']}",
                    "loopback" if loop is not None else "monitor",
                )
            )
            return out

        self.notes = []

        if self._source == "mic":
            return self._mic_candidates()

        try:
            sc = load_soundcard()

            default_src = default_tap(self.notes)
            if default_src is not None:
                out.append(default_src)

            loops = [m for m in sc.all_microphones(include_loopback=True)
                     if getattr(m, "isloopback", False)]
            if not loops:
                self.notes.append("soundcard found no loopback endpoints")

            default_name = default_src.label.split(": ", 1)[-1] if default_src else None
            for m in loops:
                if default_name and m.name == default_name:
                    continue
                out.append(
                    Source(
                        m, 48000, max(1, min(2, int(getattr(m, "channels", 2) or 2))),
                        None, f"loopback: {m.name}", "loopback", "sc",
                    )
                )
        except ImportError:
            self.notes.append(
                "soundcard is not installed — it is what provides WASAPI loopback. "
                "Run: pip install soundcard"
            )
        except Exception as exc:  # noqa: BLE001
            self.notes.append(f"soundcard loopback unavailable: {explain_hresult(exc)}")

        loopback_settings = None
        try:
            loopback_settings = sd.WasapiSettings(loopback=True)
        except TypeError:
            pass
        except Exception:  # noqa: BLE001
            pass

        if loopback_settings is not None:
            wasapi = [
                (i, api) for i, api in enumerate(sd.query_hostapis())
                if "wasapi" in api["name"].lower()
            ]
            if not wasapi:
                names = ", ".join(a["name"] for a in sd.query_hostapis())
                self.notes.append(f"no WASAPI host API found. Available: {names}")

            for _, api in wasapi:
                default = api.get("default_output_device", -1)
                devs = list(api.get("devices", []))
                if not devs:
                    self.notes.append("WASAPI host API reports no devices")
                if default is not None and default >= 0:
                    devs = [default] + [d for d in devs if d != default]

                for dev in devs:
                    try:
                        info = sd.query_devices(dev)
                        if info["max_output_channels"] < 1 or dev in seen:
                            continue
                        seen.add(dev)
                        out.append(
                            Source(
                                dev,
                                int(info.get("default_samplerate") or 48000),
                                max(1, min(2, int(info["max_output_channels"]))),
                                loopback_settings,
                                f"loopback: {info['name']}",
                                "loopback",
                            )
                        )
                    except Exception as exc:  # noqa: BLE001
                        self.notes.append(f"device {dev} skipped: {exc!r}")
                break

        if not any(s.kind == "loopback" for s in out):
            self.notes.append(
                "No WASAPI loopback endpoint was offered — this is spektr's main "
                "capture path on Windows, so something above needs fixing."
            )

        try:
            for i, d in enumerate(sd.query_devices()):
                name = d["name"].lower()
                if d["max_input_channels"] > 0 and any(
                    k in name
                    for k in (
                        "stereo mix", "loopback", "what u hear", "monitor",
                        "blackhole", "soundflower", "virtual line", "pipewire",
                    )
                ):
                    out.append(
                        Source(
                            i,
                            int(d.get("default_samplerate") or 48000),
                            max(1, min(2, int(d["max_input_channels"]))),
                            None,
                            f"monitor: {d['name']}",
                            "monitor",
                        )
                    )
        except Exception:
            pass

        if self._device_name:
            named = [c for c in out if c.label.split(": ", 1)[-1] == self._device_name]
            out = named + [c for c in out if c not in named]
        out.append(Source(None, 48000, 1, None, "microphone (NOT system audio)", "mic"))
        return out

    def _mic_candidates(self) -> "list[Source]":
        """The microphones, the picked one (or the OS default) first. Only when the user asked."""
        out: list[Source] = []
        try:
            sc = load_soundcard()
            mics = [m for m in sc.all_microphones(include_loopback=False)
                    if not getattr(m, "isloopback", False)]
            want = self._device_name
            if not want:
                try:
                    want = str(sc.default_microphone().name)
                except Exception:  # noqa: BLE001
                    want = ""
            mics.sort(key=lambda m: m.name != want)
            for m in mics:
                out.append(Source(m, 48000, max(1, min(2, int(getattr(m, "channels", 1) or 1))),
                                  None, f"microphone: {m.name}", "mic", "sc"))
        except Exception as exc:  # noqa: BLE001
            self.notes.append(f"soundcard microphones unavailable: {explain_hresult(exc)}")
        out.append(Source(None, 48000, 1, None, "microphone: default input", "mic"))
        return out

    def _open_source(self, src: "Source"):
        """Open whichever backend this source belongs to."""
        if src.backend == "sc":
            stream = _LoopbackStream(src.device, src.samplerate, src.channels, 512, self.ring)
            self.samplerate = src.samplerate
            return stream
        return self._open(src.device, src.samplerate, src.channels, src.extra)

    def _open(self, dev, sr, ch, extra):
        import sounddevice as sd

        def callback(indata, frames, t, status):
            self.ring.push(np.asarray(indata, dtype=np.float32))

        rates = [sr] + [r for r in (48000, 44100, 96000) if r != sr]
        chans = [ch] + [c for c in (2, 1) if c != ch]
        last = None
        for rate in rates:
            for c in chans:
                stream = None
                try:
                    stream = sd.InputStream(
                        device=dev,
                        channels=c,
                        samplerate=rate,
                        blocksize=BLOCK,
                        latency="low",
                        callback=callback,
                        extra_settings=extra,
                    )
                    stream.start()
                    self.samplerate = rate
                    return stream
                except Exception as exc:
                    last = exc
                    _shut(stream)       # opened, but it would not start
        raise last

    def _run(self) -> None:
        mine = _com_init()
        session = self._session
        try:
            # Again and again while this session runs: nothing could be opened, or what was open
            # died (``_settle``). The device list is read afresh each time.
            while self._run_inner(session) == "retry":
                if not self._wait_retry(session):
                    break
                self._cands = None
                self._close(session)
        finally:
            if mine:
                _com_uninit()

    def _run_inner(self, session: int) -> str | None:
        last_err = None
        self._skipped = []

        try:
            cands = self._cands if self._cands is not None else self.candidates()
        except (ImportError, OSError) as exc:
            self._say(backend_help(exc).splitlines()[0])
            return
        except Exception as exc:  # noqa: BLE001
            self._say(f"could not enumerate audio devices: {exc}")
            return

        taps = [c for c in cands if c.is_tap]
        mics = [c for c in cands if not c.is_tap]
        manual = self._skip > 0

        order = list(taps)
        if manual or self._allow_mic:
            order += mics
        if order:
            skip = self._skip % len(order)
            order = order[skip:] + order[:skip]

        for src in order:
            if not self._running or session != self._session:
                return
            try:
                stream = self._open_source(src)
            except Exception as exc:
                last_err = f"{src.label} -> {explain_hresult(exc)}"
                self._skipped.append(last_err)
                continue
            if not self._keep(stream, session):
                return
            return self._settle(src, session)

        if not self._running or session != self._session:
            return

        for src in mics:
            if not self._running or session != self._session:
                return
            try:
                stream = self._open_source(src)
            except Exception as exc:
                last_err = f"{src.label} -> {exc}"
                continue
            if not self._keep(stream, session):
                return
            return self._settle(src, session)

        self._say(f"no audio source, looking again. last error: {last_err}")
        return "retry"

    def _wait_retry(self, session: int) -> bool:
        """``RETRY_S`` of waiting before the devices are tried again; False when stopped first. A
        device unplugged and plugged back in is picked up again without a restart."""
        end = time.monotonic() + RETRY_S
        while time.monotonic() < end:
            if not self._running or session != self._session:
                return False
            time.sleep(0.1)
        return self._running and session == self._session

    def _stream_dead(self) -> bool:
        """The open stream has failed: its pump thread died or stopped with an error (soundcard),
        or PortAudio stopped it (sounddevice)."""
        stream = self._stream
        if stream is None:
            return True
        if getattr(stream, "error", None) is not None:
            return True
        thread = getattr(stream, "_thread", None)
        if thread is not None and not thread.is_alive():
            return True
        active = getattr(stream, "active", None)
        return active is False

    def _settle(self, src: Source, session: int) -> str | None:
        """Hold the chosen source open until asked to stop; ``"retry"`` when it died."""
        self.label = src.label
        self.on_mic = src.kind == "mic"

        why = ""
        if self._skip > 0:
            why = f"  |  manual pick {self._skip + 1} — press D for the default output"
        elif self._skipped and src.kind != "loopback":
            why = "  |  skipped " + "; ".join(self._skipped[:2])

        if self.on_mic:
            self._say(f"microphone — {src.label}. No output tap opened.{why}")
        else:
            self._say(f"listening — {src.label}{why}")

        quiet_since = time.time()
        reported_quiet = False
        from .analysis import GATE_RMS

        # On the OS default output with nothing picked: when the default changes (headphones to
        # speakers), follow it, or spektr listens to a device nothing plays on any more.
        follow = (self._source == "system" and self._forced is None and self._skip == 0
                  and not self._device_name and src.backend == "sc" and src.kind == "loopback")
        heard_as = src.label.split(": ", 1)[-1]
        checked = time.time()
        written, moved = self.ring.written, time.monotonic()

        while self._running and session == self._session:
            now = time.monotonic()
            if self.ring.written != written:
                written, moved = self.ring.written, now
            if self._stream_dead() or now - moved > STALL_S:
                self._say(f"lost {heard_as} — opening it again")
                return "retry"
            buf = self.ring.latest(2048)
            if buf is not None:
                rms = float(np.sqrt(np.mean(buf.mean(axis=1) ** 2)))
            else:
                rms = 0.0
            if rms > GATE_RMS:
                quiet_since = time.time()
                if reported_quiet and not self.on_mic:
                    self._say(f"listening — {src.label}")
                    reported_quiet = False
            elif not reported_quiet and time.time() - quiet_since > 3.0 and not self.on_mic:
                self._say(f"{src.label} — nothing playing (press d for another source)")
                reported_quiet = True
            if follow and time.time() - checked >= FOLLOW_CHECK_S:
                checked = time.time()
                now_default = default_output_name()
                if now_default and now_default != heard_as:
                    self._say(f"default output is now {now_default} — following it")
                    threading.Thread(target=self._reopen, daemon=True).start()
                    return
            time.sleep(0.2)


def backend_help(exc: BaseException) -> str:
    text = str(exc).lower()
    if isinstance(exc, ImportError):
        return "sounddevice is not installed — pip install sounddevice"
    if "portaudio" in text:
        return (
            "PortAudio not found — spektr needs it to reach your sound card.\n"
            "  Debian/Ubuntu:  sudo apt install libportaudio2\n"
            "  Fedora:         sudo dnf install portaudio\n"
            "  Arch:           sudo pacman -S portaudio\n"
            "  macOS:          brew install portaudio\n"
            "  Windows:        it ships with sounddevice; try pip install -U sounddevice"
        )
    return f"could not reach the audio backend: {exc}"


def diagnose(seconds: float = 2.0) -> str:
    """Open every candidate in turn and report what it actually delivers."""
    from .analysis import Analyser

    cap = Capture()
    try:
        cands = cap.candidates()
    except (ImportError, OSError) as exc:
        return backend_help(exc)

    probe = Analyser(cap.ring, lambda: cap.samplerate)
    gate = probe.gate

    import sounddevice as sd

    lines = ["environment"]
    lines.append(f"  sounddevice      {getattr(sd, '__version__', 'unknown')}  (playback devices, monitors, mic)")
    try:
        sc = load_soundcard()

        loops = [m for m in sc.all_microphones(include_loopback=True)
                 if getattr(m, "isloopback", False)]
        lines.append(
            f"  soundcard        {_pkg_version(sc, 'SoundCard')}  "
            f"— {len(loops)} WASAPI loopback endpoint(s)"
        )
        try:
            lines.append(f"  default output   {sc.default_speaker().name}")
        except Exception as exc:  # noqa: BLE001
            lines.append(f"  default output   could not be read — {explain_hresult(exc)}")
        picked = default_tap()
        lines.append(
            f"  spektr will use  {picked.label}" if picked
            else "  spektr will use  (default output loopback unavailable — see notes below)"
        )
    except ImportError:
        lines.append("  soundcard        NOT INSTALLED — this is what provides loopback")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"  soundcard        present but unusable — {explain_hresult(exc)}")
    try:
        apis = sd.query_hostapis()
        lines.append(
            "  host APIs        "
            + ", ".join(f"{a['name']} ({len(a.get('devices', []))} devices)" for a in apis)
        )
    except Exception as exc:  # noqa: BLE001
        lines.append(f"  host APIs        could not query: {exc!r}")

    counts: dict = {}
    for c in cands:
        counts[c.kind] = counts.get(c.kind, 0) + 1
    lines.append(
        "  candidates       "
        + (", ".join(f"{n}x {k}" for k, n in counts.items()) or "none")
    )

    for note in getattr(cap, "notes", []):
        lines.append(f"  ! {note}")

    lines += [
        "",
        f"Play something now — probing each source for {seconds:.0f}s.",
        f"Noise gate is {gate:.2e}; anything below that is treated as silence.",
        "",
        f"  {'source':<44} {'rms':>10} {'peak':>8} {'x gate':>8}  verdict",
    ]

    best = None
    for src in cands:
        try:
            cap.ring.clear()
            stream = cap._open_source(src)
        except Exception as exc:
            lines.append(
                f"  {src.label[:44]:<44} {'—':>10} {'—':>8} {'—':>8}  "
                f"cannot open: {explain_hresult(exc)}"
            )
            continue

        end = time.time() + seconds
        peak = 0.0
        acc, n = 0.0, 0
        while time.time() < end:
            buf = cap.ring.latest(2048)
            if buf is not None:
                mono = buf.mean(axis=1)
                peak = max(peak, float(np.abs(mono).max()))
                acc += float(np.sqrt(np.mean(mono * mono)))
                n += 1
            time.sleep(0.05)
        try:
            stream.stop()
            stream.close()
        except Exception:
            pass

        rms = acc / max(n, 1)
        ratio = rms / gate if gate else 0.0
        if ratio < 1:
            verdict = "silent"
        elif ratio < 4:
            verdict = "barely above the gate"
        else:
            verdict = "AUDIO" if src.is_tap else "audio (microphone!)"
        if src.is_tap and ratio >= 4 and best is None:
            best = src

        lines.append(
            f"  {src.label[:44]:<44} {rms:10.2e} {peak:8.3f} {ratio:8.1f}  {verdict}"
        )

    lines.append("")
    if best is not None:
        lines.append(f"Looks good — spektr should select: {best.label}")
        return "\n".join(lines)

    has_loopback = any(c.kind == "loopback" for c in cands)
    if not has_loopback:
        lines += [
            "No loopback endpoint was offered at all — that is the problem.",
            "",
            "Loopback comes from the `soundcard` package, not sounddevice:",
            "PortAudio has no WASAPI loopback flag, so sounddevice cannot do it at",
            "any version. Without soundcard you are left with Stereo Mix, which",
            "Windows mutes by default.",
            "",
            "  pip install soundcard",
            "",
            "then re-run spektr --diagnose and check the environment block above.",
        ]
    else:
        lines += [
            "Loopback endpoints exist but none carried audio. Either nothing was",
            "playing during the probe, or Windows is outputting somewhere else.",
            "",
            "  - play something loud, then re-run this",
            "  - check the Windows volume mixer is sending to that endpoint",
            "  - spektr --devices, then spektr --device <n> to force one",
        ]

    stereo_mix = [c for c in cands if "stereo mix" in c.label.lower()]
    if stereo_mix:
        lines += [
            "",
            "Note: Stereo Mix showed up but read as near-silent. It is disabled or",
            "muted by default on most Realtek installs. Sound settings → Recording →",
            "Stereo Mix → Properties → Levels, and raise it — but fixing loopback",
            "above is the better answer, since Stereo Mix is lower quality.",
        ]
    return "\n".join(lines)


def monitor(seconds: float = 12.0) -> str:
    """Run the app's own capture path headlessly and report what arrives."""
    from .analysis import Analyser

    out = []

    def say(text):
        out.append(text)
        print(text, flush=True)

    cap = Capture()
    an = Analyser(cap.ring, lambda: cap.samplerate)
    cap.start()
    an.start()

    cands = cap._cands or []
    kinds = {}
    for c in cands:
        kinds[c.kind] = kinds.get(c.kind, 0) + 1
    say("  candidates: " + (", ".join(f"{n}x {k}" for k, n in kinds.items()) or "none"))
    for c in cands[:6]:
        say(f"    {c.label}")
    if cap.notes:
        say("  notes:")
        for note in cap.notes:
            say(f"    {note}")
    say("")
    say("Play something now. Watching the same pipeline the visualiser uses.")
    say("")
    say(f"  {'t':>5}  {'frames':>9}  {'rms':>9}  {'gate':>6}  {'sens':>9}  {'bars':>5}  source")
    try:
        end = time.time() + seconds
        while time.time() < end:
            time.sleep(1.0)
            frames = cap.ring.written
            buf = cap.ring.latest(4096)
            rms = float(np.sqrt(np.mean(buf * buf))) if buf is not None else 0.0
            frame = an.frame
            gate = "shut" if frame.silent else "open"
            peak = float(frame.bands.max()) if frame.bands.size else 0.0
            t = seconds - (end - time.time())
            say(f"  {t:5.1f}  {frames:>9}  {rms:9.2e}  {gate:>6}  {an._sens:9.1f}  "
                f"{peak:5.2f}  {cap.label or cap.status}")
    finally:
        an.stop()
        cap.stop()

    say("")
    stream = cap._stream
    pushed = getattr(stream, "pushed", None)
    if pushed is not None:
        say(f"  the capture backend pushed {pushed} frames "
            f"(recorder opened: {getattr(stream, 'opened', '?')})")
    if cap._skipped:
        say("  sources skipped on the way here:")
        for note in cap._skipped:
            say(f"    {note}")

    say("")
    if cap.ring.written == 0:
        say("  Nothing reached the ring: the capture backend is not delivering.")
    elif all("0.00e+00" in line for line in out[-int(seconds) - 4:] if "  " in line):
        say("  The device is open but every block is digital silence.")
    else:
        say("  Audio reached the ring — if the display is still flat the problem")
        say("  is downstream of capture, not in device selection.")
    return "\n".join(out)


def describe_devices() -> str:
    try:
        import sounddevice as sd
    except (ImportError, OSError) as exc:
        return backend_help(exc)

    lines = [f"sounddevice {sd.__version__}", "", "host apis:"]
    for i, api in enumerate(sd.query_hostapis()):
        lines.append(f"  [{i}] {api['name']}  default_out={api.get('default_output_device')}")
    lines += ["", "devices:"]
    for i, d in enumerate(sd.query_devices()):
        lines.append(
            f"  [{i:>2}] in={d['max_input_channels']:>2} "
            f"out={d['max_output_channels']:>2} {d['name']}"
        )
    try:
        sc = load_soundcard()

        loops = [m for m in sc.all_microphones(include_loopback=True)
                 if getattr(m, "isloopback", False)]
        lines += ["", f"soundcard {_pkg_version(sc, 'SoundCard')}"
                      f" — {len(loops)} WASAPI loopback endpoint(s)"]
        for m in loops:
            lines.append(f"  {m.name}")
    except ImportError:
        lines += ["", "soundcard NOT installed — no WASAPI loopback. pip install soundcard"]
    except Exception as exc:
        lines += ["", f"soundcard present but unusable: {exc!r}"]
    return "\n".join(lines)
