"""The tips board: an LED sign that scrolls one tip past, now and then, and only when wanted."""

import asyncio
import random
import time

from spektr_audio import config
from spektr_audio.ui import tips


def test_the_line_is_one_row_the_width_of_its_window():
    text = tips.line("TRY THE GLOW", 20.0, 30)
    assert "\n" not in text.plain and len(text.plain) == 30


def test_text_drifts_in_from_the_right_and_fades_at_the_edges():
    msg = "press c for settings"
    assert tips.line(msg, 0.0, 30).plain.strip() == "", "before it enters: nothing"
    mid = tips.line(msg, 28.0, 30, fg="#ffffff", bg="#000000")   # starts 2 cells in: in the fade
    assert msg in mid.plain
    colours = [span.style.color.get_truecolor() for span in mid.spans]
    edge, middle = colours[0], colours[len(colours) // 2]
    assert sum(edge) < sum(middle), "dimmer at the edge than in the middle"
    assert max(middle) < 255, "muted, never the full text colour"
    assert tips.line(msg, 30.0 + len(msg) + 1, 30).plain.strip() == "", "and gone at the left"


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


def _run(tmp_path, tips_on=True, open_panel=False, size=None):
    from spektr_audio.app import Spektr

    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(tips=tips_on), config_dir=tmp_path)
        async with app.run_test(size=(size or (160, 40))) as pilot:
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


def test_no_room_beside_the_footer_keys_means_no_tip(tmp_path):
    """At 80 columns the keys fill the footer: the tip waits rather than covering the picture."""
    assert not _run(tmp_path, size=(80, 30))["showing"]


def test_the_tip_sits_in_the_footer_past_its_last_key(tmp_path):
    from textual.widgets import Footer
    from textual.widgets._footer import FooterKey

    from spektr_audio.app import Spektr

    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(), config_dir=tmp_path)
        async with app.run_test(size=(160, 40)) as pilot:
            await pilot.pause(0.2)
            app._tip_at = time.monotonic() - 1
            app._maybe_tip()
            await pilot.pause(0.3)
            footer = app.query_one(Footer)
            seen["board"] = app._tip_board.region
            seen["footer"] = footer.region
            seen["keys_end"] = max(k.region.right for k in footer.query(FooterKey))

    asyncio.run(run())
    b, f = seen["board"], seen["footer"]
    assert b.height == 1 and b.y == f.y, "one row, on the footer's own row"
    assert b.x > seen["keys_end"] and b.right <= f.right, "in the empty end, clear of the keys"


def test_never_over_an_open_panel(tmp_path):
    assert not _run(tmp_path, open_panel=True)["showing"]


def test_tips_are_on_by_default_and_in_settings():
    from spektr_audio.app import Spektr

    assert config.Settings().tips is True
    app = Spektr(settings=config.Settings())
    from spektr_audio.widget import AudioVisualizer

    rows, values = app._settings_rows(AudioVisualizer(settings=app.settings), app.settings)
    assert "tips" in [r.key for r in rows] and values["tips"] is True
