"""The lyric modes get a tighter glow (user, 2026-12-09: the full 16 px glow ran from the big line
into the lines under it). glow.tighten rewrites the installed shader; Windows Terminal reloads it."""
from __future__ import annotations

import asyncio
import re

from spektr_audio import config, glow


def _radius(text: str) -> float:
    return float(re.search(r"#define\s+RADIUS\s+([0-9.]+)", text).group(1))


def test_tight_then_full_again(tmp_path):
    dst = glow.installed_shader("windows-terminal", tmp_path)
    full = dst.read_text(encoding="utf-8")
    assert glow.tighten(True, tmp_path) and _radius(dst.read_text(encoding="utf-8")) == glow.LYRIC_RADIUS
    assert not glow.tighten(True, tmp_path)                 # unchanged: not written again
    assert glow.tighten(False, tmp_path) and dst.read_text(encoding="utf-8") == full
    assert _radius(full) > glow.LYRIC_RADIUS


def test_no_installed_shader_no_write(tmp_path):
    assert not glow.tighten(True, tmp_path)
    assert not (tmp_path / "shaders").exists()


def test_the_app_tightens_for_lyric_modes_only_and_puts_it_back(tmp_path, monkeypatch):
    from spektr_audio.app import Spektr

    # Never the real terminal's settings: the glow's on and off are stubbed.
    monkeypatch.setattr(glow, "session_on", lambda *a, **k: "")
    monkeypatch.setattr(glow, "cleanup", lambda *a, **k: None)
    monkeypatch.setattr(glow, "state", lambda *a, **k: "on")
    monkeypatch.setattr(glow, "switch", lambda *a, **k: "")

    dst = glow.installed_shader("windows-terminal", tmp_path)
    seen = []

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, glow=True), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.3)
            for mode in ("Lyrics", "Bars"):
                app.viz.set_mode(mode)
                await pilot.pause(0.9)
                seen.append(_radius(dst.read_text(encoding="utf-8")))
            app.viz.set_mode("Lyrics")
            await pilot.pause(0.9)
        seen.append(_radius(dst.read_text(encoding="utf-8")))      # after quitting

    asyncio.run(run())
    assert seen[0] == glow.LYRIC_RADIUS and seen[1] > glow.LYRIC_RADIUS and seen[2] > glow.LYRIC_RADIUS
