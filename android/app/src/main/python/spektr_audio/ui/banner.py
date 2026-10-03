"""Banners (Textual toasts) laid out like the panels: a tag column, a dim hint."""
from __future__ import annotations

import textwrap

BODY = 52
TAG_MAX = 10
GUIDE_HINT = "spektr --doctor · docs/debugging.md"


def _safe(text: str) -> str:
    return text.replace("[", r"\[")


def width_for(app) -> int:
    """Text width that fits the toast on this terminal (it is 90% wide at most)."""
    return max(16, min(BODY, int(app.size.width * 0.9) - 6))


def rows(pairs: list[tuple[str, str]], width: int = BODY) -> str:
    """Tag column, then the text, wrapped so a long line hangs under its own column."""
    col = min(TAG_MAX, max((len(tag) for tag, _ in pairs), default=0))
    gap = col + 2 if col else 0
    out: list[str] = []
    for tag, text in pairs:
        parts = textwrap.wrap(text, max(8, width - gap), break_long_words=True) or [""]
        head = f"[b]{_safe(tag[:TAG_MAX])}[/b]" + " " * (col - len(tag[:TAG_MAX]) + 2) if col else ""
        for i, part in enumerate(parts):
            out.append((head if i == 0 else " " * gap) + _safe(part))
    return "\n".join(out)


def compose(pairs: list[tuple[str, str]], hint: str = "", width: int = BODY) -> str:
    text = rows(pairs, width)
    if hint:
        lines = [w for part in hint.split("\n")
                 for w in textwrap.wrap(part, width, break_long_words=True)]
        hint_text = "\n".join(f"[dim]{_safe(line)}[/dim]" for line in lines)
        text += f"\n[dim]{'─' * min(width, 50)}[/dim]\n{hint_text}"
    return text


def show(app, title: str, pairs: list[tuple[str, str]], hint: str = "",
         severity: str = "information", timeout: float | None = None) -> None:
    """Show a notification banner.

    Timeout auto-selects by severity if not provided:
    - information: 3.5 seconds (quick notification)
    - warning: 6 seconds (needs attention)
    - error: 10 seconds (critical, longer to read)
    """
    if timeout is None:
        timeout = {"information": 3.5, "warning": 6, "error": 10}.get(severity, 7)
    app.notify(compose(pairs, hint, width_for(app)), title=title, severity=severity,
               timeout=timeout)


def note_rows(notes: list[str]) -> list[tuple[str, str]]:
    """``"terminal: fix it"`` -> ``("terminal", "fix it")``; no tag, no column entry."""
    out = []
    for note in notes:
        tag, sep, text = note.partition(": ")
        out.append((tag, text) if sep else ("", note))
    return out


def status_banner(status: str) -> tuple[str, list[tuple[str, str]]]:
    head, sep, source = status.partition(" — ")
    if sep and head == "listening":
        return "listening", [("source", source)]
    return "audio", [("status", status)]


def level_rows(rms: float, gate: float, silent: bool, confidence: float) -> list[tuple[str, str]]:
    if silent:
        return [("input", f"{rms:.2e}  below the gate"), ("gate", f"{gate:.1e}")]
    ratio = rms / gate if gate else 0.0
    return [("input", f"{rms:.2e}"), ("gate", f"{gate:.1e}"),
            ("over", f"{ratio:.1f}x"), ("strength", f"{confidence * 100:.0f}%")]
