"""Banners read like the panels: a tag column, wrapped text, a dim hint."""
import asyncio
import re

from spektr_audio.ui import banner


def _plain(markup: str) -> list[str]:
    return [re.sub(r"\[/?[a-z ]*\]", "", line).replace("\\[", "[") for line in markup.split("\n")]


def test_tags_line_up_and_wrapped_text_hangs_under_its_own_column():
    out = banner.rows([("terminal", "one two three four five six seven eight nine ten"),
                       ("font", "short")], width=30)
    lines = _plain(out)
    assert lines[0].startswith("terminal  one two")
    assert lines[-1].startswith("font      short")
    for line in lines[1:-1]:
        assert line.startswith(" " * 10), line
    assert all(len(line) <= 30 for line in lines)


def test_a_word_longer_than_the_column_is_broken_not_lost():
    out = _plain(banner.rows([("path", "x" * 70)], width=30))
    assert "".join(out).replace("path", "").replace(" ", "") == "x" * 70
    assert all(len(line) <= 30 for line in out)


def test_square_brackets_in_text_cannot_become_markup():
    out = banner.rows([("note", "see [bold] and [38;2;1m")], width=40)
    assert r"\[bold]" in out and r"\[38;2;1m" in out


def test_a_hint_is_dim_and_set_apart():
    out = banner.compose([("a", "b")], hint="spektr --doctor", width=40)
    assert out.endswith("[dim]spektr --doctor[/dim]")
    assert "─" in out  # divider line separates hint from main content


def test_startup_notes_split_at_the_first_colon_only():
    assert banner.note_rows(["terminal: fix: install it", "no tag here"]) == [
        ("terminal", "fix: install it"), ("", "no tag here")]


def test_the_status_becomes_a_source_row():
    assert banner.status_banner("listening — loopback: Headphones (X)") == (
        "listening", [("source", "loopback: Headphones (X)")])
    title, rows = banner.status_banner("no audio source. last error: boom")
    assert title == "audio" and rows == [("status", "no audio source. last error: boom")]


def test_the_level_readout_is_one_row_each():
    rows = banner.level_rows(rms=0.202, gate=8e-5, silent=False, confidence=1.0)
    assert [t for t, _ in rows] == ["input", "gate", "over", "strength"]
    assert dict(rows)["strength"] == "100%" and dict(rows)["over"] == "2525.0x"
    quiet = dict(banner.level_rows(rms=1e-6, gate=8e-5, silent=True, confidence=0.0))
    assert "below" in quiet["input"]


def test_width_follows_a_narrow_terminal():
    class A:
        class size:  # noqa: N801
            width = 40
    assert banner.width_for(A) == 30                   # 90% of 40, less the bar and the padding
    A.size.width = 200
    assert banner.width_for(A) == banner.BODY


def test_a_toast_is_drawn_in_the_panel_style(tmp_path):
    from spektr_audio import config
    from spektr_audio.app import Spektr

    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15), config_dir=tmp_path)
        async with app.run_test(size=(100, 30), notifications=True) as pilot:
            banner.show(app, "this terminal", [("terminal", "use Windows Terminal"),
                                               ("font", "pick Cascadia Mono")],
                        hint="spektr --doctor", severity="warning", timeout=30)
            await pilot.pause(0.3)
            from textual.widgets._toast import Toast

            toast = app.screen.query(Toast).first()
            seen["width"] = toast.size.width
            seen["border"] = toast.styles.border_left[0]
            seen["text"] = toast.render().plain

    asyncio.run(run())
    assert seen["width"] == 49 and seen["width"] < banner.BODY  # 54 less the bar and padding
    assert seen["border"] == "tall"
    assert "terminal" in seen["text"] and "Cascadia" in seen["text"]
