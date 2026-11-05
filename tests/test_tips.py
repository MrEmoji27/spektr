"""The tips board: an LED sign that scrolls one tip past, now and then, and only when wanted."""

import asyncio
import random
import time

from spektr_audio import config
from spektr_audio.ui import tips


def test_the_board_is_two_rows_the_width_of_the_screen():
    bits = tips._bitmap("TRY THE GLOW")
    assert bits.shape[0] == 8
    lines = tips.board(bits, 40.0, 30).plain.split("\n")
    assert len(lines) == 2 and all(len(row) == 30 for row in lines)


def test_text_enters_at_the_right_and_leaves_at_the_left():
    bits = tips._bitmap("HI")
    empty = tips.board(bits, 0.0, 20).plain
    assert set(empty.replace("\n", "")) == {"⣿"}, "before it enters: only unlit LEDs"
    arriving = tips.board(bits, 6.0, 20).plain.split("\n")[0]
    assert arriving[:15] == "⣿" * 15 and arriving[-3:] != "⣿⣿⣿", "it comes in from the right"
    gone = tips.board(bits, 40.0 + bits.shape[1], 20).plain
    assert set(gone.replace("\n", "")) == {"⣿"}


def test_every_tip_can_be_drawn():
    for _, text, _ in tips.TIPS:
        unknown = {c for c in text.upper() if c not in tips._GLYPHS and c != " "}
        assert not unknown, f"{text!r} has letters the LED font lacks: {unknown}"


def test_a_tip_comes_once_before_any_comes_round_again():
    picker = tips.TipPicker([("a", "A", lambda app: True), ("b", "B", lambda app: True),
                             ("c", "C", lambda app: False)], rng=random.Random(1))
    first = {picker.next(None), picker.next(None)}
    assert first == {"A", "B"}, "both before a repeat, and never the one not worth saying"
    assert picker.next(None) in ("A", "B")


def test_a_tip_that_cannot_judge_itself_is_skipped():
    def broken(app):
        raise AttributeError("no such setting")
    picker = tips.TipPicker([("x", "X", broken)])
    assert picker.next(None) is None


def _run(tmp_path, tips_on=True, open_panel=False):
    from spektr_audio.app import Spektr

    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(tips=tips_on), config_dir=tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            if open_panel:
                app.action_settings()
                await pilot.pause(0.1)
            app._tip_at = time.monotonic() - 1
            app._maybe_tip()
            await pilot.pause(0.2)
            seen["showing"] = app._tip_board.showing
            seen["text"] = app._tip_board.text
            seen["rows"] = [s.key for s in getattr(app, "_last_rows", [])]

    asyncio.run(run())
    return seen


def test_the_app_shows_a_tip_when_it_is_due(tmp_path):
    seen = _run(tmp_path)
    assert seen["showing"] and seen["text"] in {t for _, t, _ in tips.TIPS}


def test_tips_off_means_no_tips(tmp_path):
    assert not _run(tmp_path, tips_on=False)["showing"]


def test_never_over_an_open_panel(tmp_path):
    assert not _run(tmp_path, open_panel=True)["showing"]


def test_tips_are_on_by_default_and_in_settings():
    from spektr_audio.app import Spektr

    assert config.Settings().tips is True
    app = Spektr(settings=config.Settings())
    from spektr_audio.widget import AudioVisualizer

    rows, values = app._settings_rows(AudioVisualizer(settings=app.settings), app.settings)
    assert "tips" in [r.key for r in rows] and values["tips"] is True
