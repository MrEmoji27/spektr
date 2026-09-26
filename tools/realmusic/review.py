"""Listen back with a click on every tap, fix them, save a reviewed copy.

    python tools/realmusic/review.py <song-id>
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from realmusic import library, taps, wavio  # noqa: E402

CLICK_HZ = {"beat": 1500.0, "bar": 3000.0, "section": 600.0}
CLICK_S = 0.012


def mix_clicks(audio: np.ndarray, rate: int, review: taps.Review) -> np.ndarray:
    out = audio.copy()
    n = int(CLICK_S * rate)
    env = np.exp(-np.linspace(0.0, 6.0, n)).astype(np.float32)
    for tap in review.taps:
        i = int(round(tap.t * rate))
        if i < 0 or i >= out.shape[0]:
            continue
        k = min(n, out.shape[0] - i)
        tone = 0.5 * env[:k] * np.sin(2 * np.pi * CLICK_HZ[tap.kind] * np.arange(k) / rate)
        out[i:i + k] += tone[:, None].astype(np.float32)
    return np.clip(out, -1.0, 1.0)


class Player:
    """Plays a buffer from a position, in small chunks, so it can stop and seek."""

    CHUNK = 2048

    def __init__(self, rate: int) -> None:
        self.rate = rate
        self.pos = 0
        self.playing = False
        self._buf = np.zeros((0, 2), np.float32)
        self._stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def load(self, buf: np.ndarray) -> None:
        self._buf = buf

    def _run(self) -> None:
        import soundcard as sc
        with sc.default_speaker().player(samplerate=self.rate, channels=2) as p:
            while not self._stop.is_set():
                if not self.playing or self.pos >= self._buf.shape[0]:
                    self.playing = self.playing and self.pos < self._buf.shape[0]
                    time.sleep(0.02)
                    continue
                chunk = self._buf[self.pos:self.pos + self.CHUNK]
                self.pos += chunk.shape[0]
                p.play(chunk)

    def close(self) -> None:
        self._stop.set()


def main() -> None:
    import argparse

    from textual.app import App, ComposeResult
    from textual.widgets import Input, Static

    ap = argparse.ArgumentParser()
    ap.add_argument("song_id")
    args = ap.parse_args()
    d = library.song_dir(args.song_id)
    audio, rate = wavio.read(d / "audio.wav")
    review = taps.load_reviewed(args.song_id) or taps.Review(taps.load_raw(args.song_id))
    player = Player(rate)
    player.load(mix_clicks(audio, rate, review))
    state = {"cursor": 0, "dirty": False, "amb": None, "asking": None}

    def playhead() -> float:
        return player.pos / rate

    def remix() -> None:
        player.load(mix_clicks(audio, rate, review))
        state["dirty"] = True

    class Reviewer(App):
        BINDINGS = [
            ("space", "play", "play"), ("left", "seek(-2)", "back"), ("right", "seek(2)", "on"),
            ("comma", "step(-1)", "prev tap"), ("full_stop", "step(1)", "next tap"),
            ("left_square_bracket", "nudge(-0.005)", "earlier"),
            ("right_square_bracket", "nudge(0.005)", "later"),
            ("m", "to_playhead", "move here"), ("x", "delete", "delete"),
            ("j", "add('beat')", "beat"), ("b", "add('bar')", "bar"),
            ("s", "add('section')", "section"), ("a", "ambiguous", "ambiguous"),
            ("n", "note", "note"), ("w", "save", "save"), ("q", "quit_asking", "quit"),
        ]

        def compose(self) -> ComposeResult:
            yield Static(id="status")
            yield Input(placeholder="note, then enter", id="ask")

        def on_mount(self) -> None:
            self.query_one("#ask").display = False
            self.set_interval(0.1, self._tick)

        def _tick(self) -> None:
            t = playhead()
            i = state["cursor"]
            cur = review.taps[i] if review.taps and i < len(review.taps) else None
            here = f"{cur.kind} at {cur.t:.3f} s" if cur else "no taps"
            amb = "  marking ambiguous from %.2f" % state["amb"] if state["amb"] is not None else ""
            self.query_one("#status", Static).update(
                f"{args.song_id}   {'playing' if player.playing else 'paused'}  {t:7.2f} s\n"
                f"tap {i + 1} of {len(review.taps)}: {here}{amb}"
                f"{'   unsaved' if state['dirty'] else ''}\n"
                "space play · ← → seek · , . tap · [ ] 5 ms · m here · x delete · "
                "j b s add · a ambiguous · n note · w save · q quit")

        def action_play(self) -> None:
            player.playing = not player.playing

        def action_seek(self, s: float) -> None:
            player.pos = int(max(0, min(audio.shape[0], player.pos + s * rate)))

        def action_step(self, d: int) -> None:
            if review.taps:
                state["cursor"] = max(0, min(len(review.taps) - 1, state["cursor"] + d))
                player.pos = int(max(0.0, review.taps[state["cursor"]].t - 1.0) * rate)

        def action_nudge(self, dt: float) -> None:
            if review.taps:
                tap = review.taps[state["cursor"]]
                review.move(state["cursor"], dt)
                state["cursor"] = review.taps.index(tap)
                remix()

        def action_to_playhead(self) -> None:
            if review.taps:
                tap = review.taps[state["cursor"]]
                review.set_time(state["cursor"], playhead())
                state["cursor"] = review.taps.index(tap)
                remix()

        def action_delete(self) -> None:
            if review.taps:
                review.delete(state["cursor"])
                state["cursor"] = max(0, min(state["cursor"], len(review.taps) - 1))
                remix()

        def action_add(self, kind: str) -> None:
            review.add(kind, playhead())
            state["cursor"] = review.nearest(playhead(), kind) or 0
            remix()

        def action_ambiguous(self) -> None:
            if state["amb"] is None:
                state["amb"] = playhead()
            else:
                review.mark_ambiguous(state["amb"], playhead())
                state["amb"] = None
                state["dirty"] = True

        def action_note(self) -> None:
            state["asking"] = playhead()
            box = self.query_one("#ask", Input)
            box.display = True
            box.focus()

        def on_input_submitted(self, event: Input.Submitted) -> None:
            library.append_jsonl(d / "notes.jsonl",
                                 {"t": round(state["asking"], 3), "mode": "", "text": event.value.strip()})
            event.input.value = ""
            event.input.display = False
            self.set_focus(None)

        def action_save(self) -> None:
            taps.save_reviewed(args.song_id, review)
            state["dirty"] = False

        def action_quit_asking(self) -> None:
            if state["dirty"]:
                taps.save_reviewed(args.song_id, review)
            self.exit()

    Reviewer().run()
    player.close()


if __name__ == "__main__":
    main()

