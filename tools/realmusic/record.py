"""Record what is playing while you tap along.

    python tools/realmusic/record.py <song-id> [--split tune|holdout]

space beat · b bar start · s section (type a label, enter) · n note · q stop
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from realmusic import library, wavio  # noqa: E402
from realmusic.clock import ClockMap  # noqa: E402


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, cwd=Path(__file__).parent).stdout.strip()
    except OSError:
        return "unknown"


class Session:
    """The recording, its taps and notes, all on the recording's own clock."""

    def __init__(self, song_id: str, ring, samplerate: int) -> None:
        self.song_id = song_id
        self.dir = library.song_dir(song_id)
        self.ring = ring
        self.rate = int(samplerate)
        self.origin = ring.written
        self._read = ring.written
        self._wav = wavio.Writer(self.dir / "audio.wav", self.rate)
        self.clock: ClockMap | None = None
        self.counts = {k: 0 for k in ("beat", "bar", "section", "note")}

    def _seconds(self, mono: float) -> float:
        """Where a monotonic time falls in the recording, in seconds.

        The map is rebuilt from the current push log rather than built once at
        start: the log is still empty when the session begins, and a map built
        then would go stale as the device jitters. Before any audio has
        arrived there is nothing to map against, so it is the start.
        """
        log = self.ring.push_log()
        if log:
            self.clock = ClockMap(log, self.rate, self.origin)
        return 0.0 if self.clock is None else self.clock.seconds_at(mono)

    def pump(self) -> None:
        """Append whatever arrived since the last pump.

        The ring is read by absolute position, so this never drops and never
        double-writes as long as it runs more often than the ring wraps. If the
        app is ever starved for longer than the ring holds, the frames that
        already wrapped out are gone: what is left is still written, and the
        read position still moves on.
        """
        end = self.ring.written
        want = end - self._read
        block = self.ring.window(want, end)
        if block is None and want > 0:
            block = self.ring.latest(want)
        if block is not None and len(block):
            self._wav.append(block)
            self._read = end

    def tap(self, kind: str, mono: float, label: str = "") -> None:
        self.counts[kind] += 1
        library.append_jsonl(self.dir / "taps.raw.jsonl",
                             {"kind": kind, "t": self._seconds(mono), "label": label})

    def note(self, text: str, mono: float) -> None:
        self.counts["note"] += 1
        library.append_jsonl(self.dir / "notes.jsonl",
                             {"t": self._seconds(mono), "text": text})

    def close(self, capture_info: dict) -> None:
        self.pump()
        self._wav.close()
        import spektr

        library.write_json(self.dir / "capture.json",
                           {"samplerate": self.rate, "spektr": spektr.__version__,
                            "commit": _commit(), **capture_info})
        if not (self.dir / "source.json").exists():
            library.write_json(self.dir / "source.json", {"kind": "live"})


def main() -> None:
    import argparse

    from textual.app import App, ComposeResult
    from textual.widgets import Input, Static

    from spektr.audio.capture import Capture

    ap = argparse.ArgumentParser()
    ap.add_argument("song_id")
    ap.add_argument("--split", choices=("tune", "holdout"), default="tune")
    args = ap.parse_args()

    cap = Capture()
    cap.start()
    time.sleep(1.0)                                   # let the device settle
    session = Session(args.song_id, cap.ring, cap.samplerate)
    library.set_split(args.song_id, args.split)
    t_start = time.monotonic()

    class Recorder(App):
        BINDINGS = [("space", "tap('beat')", "beat"), ("b", "tap('bar')", "bar"),
                    ("s", "ask('section')", "section"), ("n", "ask('note')", "note"),
                    ("q", "stop", "stop")]

        def compose(self) -> ComposeResult:
            yield Static(id="status")
            yield Input(placeholder="label, then enter", id="ask")

        def on_mount(self) -> None:
            self._asking = None
            self.query_one("#ask").display = False
            self.set_interval(0.1, self._tick)

        def _tick(self) -> None:
            session.pump()
            c = session.counts
            self.query_one("#status", Static).update(
                f"recording {args.song_id} from {cap.label}  "
                f"{time.monotonic() - t_start:6.1f} s\n"
                f"beats {c['beat']}  bars {c['bar']}  sections {c['section']}  notes {c['note']}\n"
                "space beat · b bar · s section · n note · q stop")

        def action_tap(self, kind: str) -> None:
            session.tap(kind, time.monotonic())

        def action_ask(self, what: str) -> None:
            self._asking = (what, time.monotonic())
            box = self.query_one("#ask", Input)
            box.display = True
            box.focus()

        def on_input_submitted(self, event: Input.Submitted) -> None:
            what, mono = self._asking
            if what == "section":
                session.tap("section", mono, event.value.strip())
            else:
                session.note(event.value.strip(), mono)
            event.input.value = ""
            event.input.display = False
            self._asking = None
            self.set_focus(None)

        def action_stop(self) -> None:
            self.exit()

    Recorder().run()
    sizes = [b - a for (a, _), (b, _) in zip(cap.ring.push_log(), cap.ring.push_log()[1:])]
    block = int(sorted(sizes)[len(sizes) // 2]) if sizes else 0
    cap.stop()
    session.close({"device": cap.label, "block": block})
    print(f"saved {library.song_dir(args.song_id)}")


if __name__ == "__main__":
    main()
