"""Banners: laid out like the panels, painted in the theme, with a strip that plays the mode."""
import asyncio
import re
import threading

import numpy as np
import pytest

from spektr_audio import config
from spektr_audio.palette import BUILTIN
from spektr_audio.render.palette import contrast_ratio
from spektr_audio.ui import banner, namecard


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
    assert "\n\n[dim]spektr --doctor" in out and "─" not in out   # a blank line sets it apart, no rule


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


def _app(tmp_path):
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15), config_dir=tmp_path)
    app.action_show_status = lambda: None                  # the startup banner would land mid-test
    return app


def _banners(app):
    return list(app.screen.query(banner.Banner))


def test_a_banner_is_drawn_in_the_panel_style(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            for b in _banners(app):
                b.remove()
            banner.show(app, "this terminal", [("terminal", "use Windows Terminal"),
                                               ("font", "pick Cascadia Mono")],
                        hint="spektr --doctor", severity="warning", timeout=30)
            await pilot.pause(0.6)
            card = next(b for b in _banners(app) if b.heading == "this terminal")
            seen["width"] = card.content_size.width
            seen["border"] = card.styles.border_left[0]
            seen["text"] = "\n".join(line.plain for line in card.render().renderables)
            seen["title"] = str(card.border_title)
            from textual.widgets._toast import Toast

            seen["toasts"] = len(app.screen.query(Toast))

    asyncio.run(run())
    assert seen["width"] == banner.BODY                     # 54 less the bar and the padding
    assert seen["border"] == "round"                                # a framed postcard
    assert "this terminal" in seen["title"]                           # the title sits in the frame
    assert "Cascadia" in seen["text"] and "spektr --doctor" in seen["text"]
    assert seen["toasts"] == 0                               # Textual's own toasts are not used


# ── how long, and which one ────────────────────────────────────────────────

def test_each_kind_stays_its_own_time_and_never_under_three_seconds():
    assert banner.life_for("information", None, "x") == 4.0
    assert banner.life_for("warning", None, "x") == 6.0
    assert banner.life_for("error", None, "x") == 10.0
    assert banner.life_for("information", 1, "mode — Bars") == banner.QUICK_S == 3.0
    assert banner.life_for("warning", 2, "x") == 6.0         # a warning is never rushed
    assert banner.life_for("warning", 14, "x") == 14.0       # but may ask for longer


def test_long_text_gets_more_time_to_read():
    assert banner.life_for("information", None, "x" * 400) == 4.0 + (400 - 160) / banner.READ_CHARS


def test_a_notice_is_known_by_what_it_is_about():
    assert banner.key_of("", "mode — Bars") == banner.key_of("", "mode — Scope") == "mode"
    assert banner.key_of("", "sensitivity ×1.20") == "sensitivity"
    assert banner.key_of("song titles", "anything") == "song"


# ── the theme ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", sorted(BUILTIN))
def test_the_card_takes_its_colours_from_the_theme_and_stays_readable(name):
    theme = BUILTIN[name]
    for severity in ("information", "warning", "error"):
        c = banner.colours(theme, severity)
        assert contrast_ratio(c["ink"], c["paper"]) >= 4.5, (name, severity)
        assert contrast_ratio(c["edge"], c["paper"]) >= 2.4, (name, severity)


def test_different_themes_give_different_cards_and_kinds_differ():
    a, b = banner.colours(BUILTIN["gruvbox"], "information"), banner.colours(BUILTIN["nord"], "information")
    assert a["paper"] != b["paper"] and a["edge"] != b["edge"]
    info, err = banner.colours(BUILTIN["classic"], "information"), banner.colours(BUILTIN["classic"], "error")
    assert info["edge"] != err["edge"]


# ── the mode ───────────────────────────────────────────────────────────────

BANDS = np.linspace(0.0, 1.0, 32)
WAVE = np.sin(np.linspace(0, 12, 256))


def _card_frame(name, t, h=5, energy=0.3, bands=BANDS, wave=WAVE, w=50):
    from spektr_audio import modes
    from spektr_audio.render.palette import Palette

    group = modes.get(name).group if modes.get(name) else "spectrum"
    return namecard.frame(name, group, w, h, t, bands, wave, energy, 0.3, Palette(BUILTIN["hot-pink"]), "#202020")


def test_every_mode_has_its_own_name_animation():
    from spektr_audio import modes

    plan = namecard.plan()
    assert set(plan) == set(modes.names())
    assert len(set(plan.values())) == len(plan)                       # no two modes share one
    assert {effect for effect, _ in plan.values()} == set(namecard.EFFECTS)
    assert plan["Maelstrom"][0] == "whirl"


def _font_height(name):
    from spektr_audio import fonts

    key = namecard.font_of(name)
    art = fonts.render(key, fonts.prepare(namecard._shown_name(name), fonts.load(key)))
    return art.height, art.width


def test_every_card_is_pixel_blocks_and_never_falls_to_another_look():
    """One look for every card: RubiFont, or miniwi for a long name. At the full
    card (7 x 50) no name may fall to any other font."""
    from spektr_audio import modes

    for m in modes.MODES:
        key = namecard.font_of(m.name)
        assert key in namecard.CARD_FONTS, m.name
        chars, _ = namecard._art(namecard._shown_name(m.name), 7, 50, 0, m.name)
        assert chars.shape == _font_height(m.name), m.name
    assert namecard.font_of("Bars") == "rubifont"
    assert namecard.font_of("Dither Storm Extreme") == "miniwi"


def test_a_family_shares_a_font_but_each_member_moves_its_own_way():
    plan = namecard.plan()
    for fam in namecard.FAMILIES:
        effects = [plan[n][0] for n in fam]
        assert len(set(effects)) == len(effects), fam


def test_a_roomy_effect_never_gets_a_tall_font():
    """bob, snow, drop... move the name up and down: they draw it in two rows less."""
    plan = namecard.plan()
    for name, (effect, _) in plan.items():
        if effect in namecard.ROOMY:
            assert _font_height(name)[0] <= 5, (name, effect)


@pytest.mark.parametrize("h", [1, 3, 5, 7])
def test_every_name_card_fills_the_picture_exactly(h):
    from spektr_audio import modes

    for m in modes.MODES:
        for t in (0.0, 1.3, 4.2):
            rows = _card_frame(m.name, t, h=h)
            assert len(rows) == h and all(r.cell_len == 50 for r in rows), m.name


def test_a_name_card_spells_the_name_and_moves():
    rows = _card_frame("Bars", 2.0, h=3, w=60)
    flat = "".join(r.plain for r in rows).replace(" ", "")
    assert flat                                                       # drawn, in a font
    for name in ("Maelstrom", "Falling Bricks", "Snow", "ECG", "Boot"):
        frames = {"|".join(r.plain for r in _card_frame(name, t)) for t in (0.2, 0.9, 1.7, 2.6)}
        assert len(frames) > 1, name


def test_two_modes_with_the_same_effect_still_differ():
    plan = namecard.plan()
    whirls = [n for n, (e, _) in plan.items() if e == "whirl"]
    assert len(whirls) >= 2
    one, two = (["|".join(r.plain for r in _card_frame(n, 1.0))] for n in whirls[:2])
    assert one != two


def test_a_name_card_survives_no_music_and_tiny_space():
    assert _card_frame("Bars", 1.0, bands=None, wave=None, energy=0.0)
    assert _card_frame("Bars", 1.0, w=3) == []
    assert len(_card_frame("An Unknown Plugin Mode", 1.0)) == 5


# ── living on screen ───────────────────────────────────────────────────────

def test_every_notify_becomes_a_banner_and_a_newer_one_of_the_same_kind_replaces_it(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            for b in _banners(app):
                b.remove()
            await pilot.pause(0.1)
            app.notify("mode — Bars", timeout=1)
            app.notify("mode — Scope", timeout=1)
            await pilot.pause(0.5)
            modes = [b for b in _banners(app) if b.kind == "mode"]
            seen["count"], seen["text"] = len(modes), modes[0].text
            seen["direct"] = app.viz._painting_directly()

    asyncio.run(run())
    assert seen["count"] == 1 and seen["text"] == "mode — Scope"
    assert seen["direct"] is True                            # a settled banner: the direct writer goes round it


def test_a_banner_unfolds_counts_down_and_folds_away(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            for b in _banners(app):
                b.remove()
            await pilot.pause(0.1)
            app.notify("hello there", timeout=1)
            await pilot.pause(0.06)
            card = next(b for b in _banners(app) if b.text == "hello there")
            seen["arriving"] = (card.region.x, card.region.height)
            await pilot.pause(0.6)
            seen["arrived"] = (card.region.x, card.region.height)
            seen["left"] = card.remaining
            await pilot.pause(3.2)
            seen["gone"] = card not in _banners(app)
            seen["up"] = app.banners_up

    asyncio.run(run())
    assert seen["arriving"][0] == seen["arrived"][0]         # in its place from the first frame
    assert seen["arriving"][1] < seen["arrived"][1]          # and it unfolded upward
    assert 0 < seen["left"] < banner.QUICK_S
    assert seen["gone"]


def test_hovering_holds_a_banner_and_a_click_sends_it_away(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            for b in _banners(app):
                b.remove()
            await pilot.pause(0.1)
            app.notify("read me slowly", timeout=1)
            await pilot.pause(0.05)
            await pilot.pause(0.5)
            card = next(b for b in _banners(app) if b.text == "read me slowly")
            card.held = True
            before = card.remaining
            await pilot.pause(0.5)
            seen["held"] = card.remaining == before
            card.held = False
            await pilot.click(card)
            seen["leaving"] = card.leaving
            for _ in range(60):                                  # a busy machine runs timers late
                await pilot.pause(0.05)
                if card not in _banners(app):
                    break
            seen["gone"] = card not in _banners(app)

    asyncio.run(run())
    assert seen["held"] and seen["leaving"] and seen["gone"]


def test_no_more_than_a_handful_stack_up(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.pause(0.2)
            for i in range(9):
                app.notify(f"note{i} — x", timeout=30)
            await pilot.pause(0.8)
            seen["live"] = len([b for b in _banners(app) if not b.leaving])

    asyncio.run(run())
    assert seen["live"] <= banner.MAX_SHOWN


def test_notify_is_safe_from_another_thread(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            t = threading.Thread(target=lambda: app.notify("from a worker — hi", timeout=5))
            t.start()
            t.join()
            await pilot.pause(0.4)
            seen["kinds"] = [b.kind for b in _banners(app)]

    asyncio.run(run())
    assert "from" in seen["kinds"]


def test_the_banner_follows_the_live_theme_and_mode(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.viz.apply_theme("gruvbox")
            app.notify("look — here", timeout=30)
            await pilot.pause(0.4)
            card = next(b for b in _banners(app) if b.kind == "look")
            seen["gruvbox"] = str(card.styles.background)
            app.viz.apply_theme("nord")
            await pilot.pause(0.3)
            seen["nord"] = str(card.styles.background)
            seen["group"] = card._feed()[0]
            app.viz.set_mode("Scope")
            await pilot.pause(0.2)
            seen["scope"] = card._feed()[0]

    asyncio.run(run())
    assert seen["gruvbox"] != seen["nord"]
    assert seen["scope"] == "scope" and seen["group"] != "scope"


# ── each one its own ───────────────────────────────────────────────────────

def test_each_kind_arrives_its_own_way():
    assert len({banner.ENTRANCE[k] for k in ("information", "warning", "error")}) == 3
    assert banner.ENTRANCE["warning"][1] == "out_back"            # overshoots, then settles


def test_an_error_blinks_once_it_is_open_and_then_holds_still():
    land = banner.ENTRANCE["error"][0]
    assert not banner.blink_at(0.0)
    seen = [banner.blink_at(land + i / 200) for i in range(1, int(banner.BLINK_S * 200))]
    assert any(seen) and not all(seen)
    assert not banner.blink_at(land + banner.BLINK_S + 0.01)
    assert banner.arrive_at("error", land + banner.BLINK_S / 2, 9) == (9, False)   # still moving: it blinks
    assert banner.arrive_at("error", land + banner.BLINK_S + 0.01, 9) == (9, True)


def test_the_text_types_itself_in_without_changing_height():
    from rich.text import Text

    body = Text.from_markup("[b]source[/b]  loopback\nsecond line")
    start = banner.reveal(body, 0.0)
    middle = banner.reveal(body, banner.REVEAL_S / 2)
    done = banner.reveal(body, banner.REVEAL_S)
    assert len(start.plain) == len(middle.plain) == len(body.plain)
    assert start.plain.strip() == "" and start.plain.count("\n") == 1
    assert 0 < len(middle.plain.replace(" ", "").replace("\n", "")) < len(body.plain.replace(" ", "").replace("\n", ""))
    assert done.plain == body.plain and done.spans == body.spans


def test_each_entrance_moves_its_own_way():
    def path(kind):
        return [banner.arrive_at(kind, i / 100, 12)[0] for i in range(120)]

    info, warn, err = path("information"), path("warning"), path("error")
    assert info[0] == warn[0] == err[0] == banner.FOLDED            # each starts as its bottom edge
    assert info[-1] == warn[-1] == err[-1] == 12
    for rows in (info, warn, err):
        assert all(b >= a for a, b in zip(rows, rows[1:])), "only ever unfolds: no cell is given back"
        assert all(banner.FOLDED <= r <= 12 for r in rows)
    assert len({tuple(info), tuple(warn), tuple(err)}) == 3
    assert err.index(12) < info.index(12)                           # an error snaps open
    assert banner.leave_at(0.0, 12) == (12, False) and banner.leave_at(1.0, 12) == (banner.FOLDED, True)
    down = [banner.leave_at(i / 100, 12)[0] for i in range(30)]
    assert all(b <= a for a, b in zip(down, down[1:]))


def test_entrances_end_where_they_belong_on_screen(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.pause(0.2)
            for b in _banners(app):
                b.remove()
            await pilot.pause(0.1)
            app.notify("careful — now", severity="warning", timeout=30)
            app.notify("broken — badly", severity="error", timeout=30)
            await pilot.pause(0.03)
            cards = {b.severity: b for b in _banners(app)}
            seen["start"] = {k: c.region.x for k, c in cards.items()}
            for _ in range(60):
                await pilot.pause(0.05)
                if all(c._motion is None for c in cards.values()):
                    break
            seen["end"] = {k: c.region.x for k, c in cards.items()}

    asyncio.run(run())
    assert seen["end"]["warning"] == seen["end"]["error"] == 100 - 54 - 1    # one cell clear of the edge
    assert all(seen["start"][k] >= seen["end"][k] for k in seen["end"])


def test_a_replaced_notice_flashes_and_types_again_and_a_leaving_one_folds(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            for b in _banners(app):
                b.remove()
            await pilot.pause(0.1)
            app.notify("mode — Bars", timeout=30)
            await pilot.pause(0.6)
            card = next(b for b in _banners(app) if b.kind == "mode")
            born = card.born
            app.notify("mode — Scope", timeout=30)
            await pilot.pause(0.05)
            seen["flash"] = card.flash_until > card.born and card.born > born
            seen["open"] = card.region.height
            card.dismiss()
            for _ in range(40):         # a busy machine may not have folded it a step yet
                await pilot.pause(0.05)
                if card.region.height < seen["open"]:
                    break
            seen["folding"] = card.region.height
            seen["x"] = (card.region.x, float(card.styles.opacity))

    asyncio.run(run())
    assert seen["flash"]
    assert seen["folding"] < seen["open"]
    assert seen["x"] == (100 - 54 - 1, 1.0), "it never slides or fades: nothing for pixels to fight"


# ── a mini view of the mode ────────────────────────────────────────────────

def test_a_banner_shows_the_real_mode_small_in_the_theme(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode("Plasma")
            app.viz.apply_theme("hot-pink")
            await pilot.pause(0.1)
            mini = app.viz.mini_frame(40, banner.MINI_ROWS)
            seen["rows"] = len(mini) if mini else 0
            seen["cached"] = app.viz.mini_frame(40, banner.MINI_ROWS) is mini
            app.notify("[b]source[/b]  x", title="listening", timeout=30)
            await pilot.pause(0.6)
            card = next(b for b in _banners(app) if b.heading == "listening")
            lines = [r.plain for r in card.render().renderables]
            seen["head"] = lines[0]                 # the words ride the top edge (``banner.crawl``)
            seen["picture"] = len(lines) - 2

    asyncio.run(run())
    assert seen["rows"] == banner.MINI_ROWS and seen["cached"]
    assert "listening" in seen["head"] and "Plasma · hot-pink" in seen["head"]
    assert seen["picture"] >= banner.PICTURE_ROWS[0]                 # the postcard's picture


def test_no_mini_for_the_blank_mode_and_a_mode_that_breaks_small_falls_back(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode("None")
            seen["none"] = app.viz.mini_frame(40, banner.MINI_ROWS)
            from spektr_audio.modes import get

            real = get("Bars")
            original = real.fn

            def broken(ctx):
                if ctx.h < 6:
                    raise RuntimeError("too small")
                return original(ctx)

            object.__setattr__(real, "fn", broken)
            try:
                app.viz.set_mode("Bars")
                await pilot.pause(0.2)
                seen["broken"] = app.viz.mini_frame(40, banner.MINI_ROWS)
                seen["quarantined"] = "Bars" in getattr(app.viz.quarantine, "disabled", set())
                seen["still_drawn"] = app.viz.mode_name == "Bars"
            finally:
                object.__setattr__(real, "fn", original)

    asyncio.run(run())
    assert seen["none"] is None and seen["broken"] is None
    assert not seen["quarantined"] and seen["still_drawn"]       # the big picture is not punished


def test_the_mini_view_never_moves_the_lyrics_clock(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            ticks = []
            real = app.lyrics_view
            app.lyrics_view = lambda tick=0.0, silent=False: (ticks.append(tick), real(tick=tick, silent=silent))[1]
            app.viz.set_mode("Lyrics")
            app.viz._mini_cache = (None, None)
            app.viz.mini_frame(40, banner.MINI_ROWS)
            seen["ticks"] = list(ticks)   # a copy: the app's own render ticks keep coming after this

    asyncio.run(run())
    assert seen["ticks"] and all(t == 0.0 for t in seen["ticks"])


# ── barebones ───────────────────────────────────────────────────────────────

def _bare_app(tmp_path, **settings):
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15, **settings), config_dir=tmp_path)
    app.action_show_status = lambda: None
    return app


def test_barebones_banners_are_plain_cards_that_just_appear_and_go(tmp_path):
    seen = {}

    async def run() -> None:
        app = _bare_app(tmp_path, barebones=True, eco="off")
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.notify("[b]source[/b]  x", title="listening", severity="error", timeout=30)
            await pilot.pause(0.1)
            card = next(b for b in _banners(app) if b.heading == "listening")
            seen["x"], seen["home"] = card.region.x, 100 - 54 - 1
            seen["motion"] = card._motion
            lines = [r.plain for r in card.render().renderables]
            seen["lines"] = lines
            seen["mini"] = app.viz.mini_frame(40, banner.MINI_ROWS)
            card.dismiss()
            await pilot.pause(0.05)
            seen["gone"] = card not in _banners(app)

    asyncio.run(run())
    assert seen["x"] == seen["home"] and seen["motion"] is None       # no slide, no shake
    assert len(seen["lines"]) == 2                                    # text and clock: no picture
    assert "source  x" in seen["lines"][0]                            # typed in at once
    assert seen["mini"] is None
    assert seen["gone"]                                               # no slide out


def test_barebones_cuts_between_modes_instead_of_morphing(tmp_path):
    seen = {}

    async def run() -> None:
        app = _bare_app(tmp_path, barebones=True)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode("Plasma", dissolve=True)
            seen["bare"] = app.viz._dissolve_from
            app._set_barebones(False)
            app.viz.set_mode("Bars", dissolve=True)
            seen["full"] = app.viz._dissolve_from

    asyncio.run(run())
    assert seen["bare"] is None and seen["full"] == "Plasma"


def test_eco_alone_strips_nothing(tmp_path):
    seen = {}

    async def run() -> None:
        app = _bare_app(tmp_path, eco="on")
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            assert app.viz.eco_active() and not app.settings.barebones
            app.viz.set_mode("Plasma", dissolve=True)
            seen["morph"] = app.viz._dissolve_from
            app.notify("still — moving", timeout=30)
            await pilot.pause(0.03)
            card = next(b for b in _banners(app) if b.kind == "still")
            seen["motion"] = card._motion is not None
            seen["mini"] = app.viz.mini_frame(40, banner.MINI_ROWS) is not None

    asyncio.run(run())
    assert seen["morph"] is not None and seen["motion"] and seen["mini"]


def test_the_barebones_row_is_in_the_panel_and_saved(tmp_path):
    from spektr_audio.app import Spektr
    from spektr_audio.ui.widget import AudioVisualizer

    app = Spektr(settings=config.Settings(), config_dir=tmp_path)
    viz = AudioVisualizer(settings=app.settings)
    rows, values = app._settings_rows(viz, app.settings)
    row = next(r for r in rows if r.key == "barebones")
    assert tuple(row.choices) == (False, True) and values["barebones"] is False
    assert "eco" in row.about() and "morph" in row.about()
    app._set_barebones(True)
    assert config.load(tmp_path).barebones is True
    assert config.Settings(barebones="yes").clamp().barebones is False


# ── one theme for the whole interface ──────────────────────────────────────

def test_the_whole_interface_wears_the_spektr_theme_and_auto_hands_it_back(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.viz.apply_theme("nord")
            await pilot.pause(0.1)
            seen["nord"] = (app.theme, app.get_css_variables()["background"].lower(),
                            app.get_css_variables()["accent"].lower())
            app.viz.apply_theme("gruvbox")
            await pilot.pause(0.1)
            seen["gruvbox"] = app.get_css_variables()["background"].lower()
            app.viz.apply_theme("auto")
            await pilot.pause(0.1)
            seen["auto"] = app.theme

    asyncio.run(run())
    assert seen["nord"] == (banner.CHROME_THEME, BUILTIN["nord"].bg.lower(), BUILTIN["nord"].accent.lower())
    assert seen["gruvbox"] == BUILTIN["gruvbox"].bg.lower()
    assert seen["auto"] != banner.CHROME_THEME              # auto follows Textual's own theme again


def test_banners_sit_above_the_panels(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            await pilot.press("c")
            await pilot.pause(0.2)
            layers = app.screen.layers
            seen["order"] = layers.index("banners") > layers.index("overlay")
            seen["rack"] = app._banners.styles.layer

    asyncio.run(run())
    assert seen["order"] and seen["rack"] == "banners"


def test_every_theme_makes_a_chrome_with_readable_cards():
    for name, theme in BUILTIN.items():
        t = banner.chrome_theme(theme)
        assert t.background == (theme.bg or "#000000")
        c = banner.colours(theme, "information")
        assert contrast_ratio(c["ink"], c["paper"]) >= 4.5, name


@pytest.mark.parametrize("style", ["postcard", "name", "minimal"])
def test_the_banner_style_setting_picks_the_picture(tmp_path, style):
    seen = {}

    async def run() -> None:
        app = _bare_app(tmp_path, banner_style=style)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode("Plasma")
            await pilot.pause(0.1)
            calls = []
            real, shot = app.viz.mini_frame, app.viz.postcard
            app.viz.mini_frame = lambda w, h: (calls.append(1), real(w, h))[1]
            app.viz.postcard = lambda w, h, paper: (calls.append(2), shot(w, h, paper))[1]
            app.notify("[b]source[/b]  x", title="listening", timeout=30)
            await pilot.pause(0.6)
            card = next(b for b in _banners(app) if b.heading == "listening")
            got = card.render()
            seen["lines"] = got.plain.split("\n") if hasattr(got, "plain") else [r.plain for r in got.renderables]
            seen["live"] = bool(calls)

    asyncio.run(run())
    picture = len(seen["lines"]) - 2
    if style == "minimal":                       # a subtitle: the words alone, no picture, no bar
        assert seen["lines"][0].startswith("listening") and not seen["live"]
        assert not any(set(r) <= set("━─") and r for r in seen["lines"])
    else:
        assert picture >= banner.PICTURE_ROWS[0]
        assert seen["live"] == (style == "postcard")


def test_a_junk_banner_style_falls_back_to_postcard():
    assert config.Settings(banner_style="huge").clamp().banner_style == "postcard"


def test_a_warning_or_an_error_is_a_letter_not_a_postcard(tmp_path):
    seen = {}

    async def run() -> None:
        app = _bare_app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode("Plasma")
            banner.show(app, "song titles", [("system", "Windows is not answering")],
                        hint="spektr --doctor", severity="warning", timeout=30)
            await pilot.pause(0.6)
            card = next(b for b in _banners(app) if b.heading == "song titles")
            seen["lines"] = [r.plain for r in card.render().renderables]

    asyncio.run(run())
    body, bar = seen["lines"]
    assert "Windows is not answering" in body and "spektr --doctor" in body
    assert set(bar) <= set("━─")


def test_a_mode_that_draws_nothing_small_gets_its_name_instead(tmp_path):
    seen = {}

    async def run() -> None:
        app = _bare_app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode("Falling Bricks Wide")
            await pilot.pause(0.1)
            seen["mini"] = app.viz.mini_frame(50, 5)
            app.notify("[b]source[/b]  x", title="listening", timeout=30)
            await pilot.pause(0.6)
            card = next(b for b in _banners(app) if b.heading == "listening")
            lines = [r.plain for r in card.render().renderables]
            seen["picture"] = "".join(lines[:-2]).strip()

    asyncio.run(run())
    assert seen["mini"] is None and seen["picture"]


def test_a_minimal_note_is_glass_the_mode_runs_round_its_letters(tmp_path):
    """Since 2026-12-01: no box, no bar, no strip. Only the cells under the letters
    are dark and left to Textual; the picture takes every other cell, the gap between the words
    too. A warning is glass as well (2026-12-03): a stripe in its colour down its left, its sign
    by its heading."""
    seen = {}

    async def run() -> None:
        app = _bare_app(tmp_path, banner_style="minimal")
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            app.notify("Lanterns", title="mode", timeout=30)
            app.notify("careful", title="warn", severity="warning", timeout=30)
            await pilot.pause(0.8)
            note = next(b for b in _banners(app) if b.heading == "mode")
            warn = next(b for b in _banners(app) if b.heading == "warn")
            line = note.render()
            seen["text"] = line.plain
            seen["dark"] = [line.get_style_at_offset(app.console, i).bgcolor is not None
                            for i in range(len(line.plain))]
            seen["border"] = note.styles.border.top[0]
            seen["clear"] = note.styles.background.a == 0
            seen["boxes"] = [(r.width, r.height) for r in note.glass_boxes()]
            seen["regions"] = app.banner_regions()
            seen["note_box"] = note.region
            seen["warn_border"] = warn.styles.border.top[0]
            seen["warn_text"] = warn.render().plain

    asyncio.run(run())
    assert seen["text"] == "mode  Lanterns"
    assert seen["dark"] == [True] * 4 + [False] * 2 + [True] * 8    # dark under letters, clear between
    assert seen["border"] in ("", "none") and seen["clear"]
    assert seen["boxes"] == [(4, 1), (8, 1)]
    assert seen["note_box"] not in seen["regions"]                 # the picture is not cut out whole
    assert seen["warn_border"] in ("", "none")
    assert seen["warn_text"].split("\n") == ["▌ ▲ warn", "▌ careful"]


def test_a_glass_alerts_stripe_is_its_time_left():
    """No bar in minimal: the stripe goes dim from the top as a warning's time runs out."""
    from rich.text import Text

    def lit(left):
        out = banner.alert_rows(Text("a\nb\nc\nd"), "#ff0000", "#333333", left)
        rows = out.split("\n")
        return [r.spans[0].style.color.triplet.hex == "#ff0000" for r in rows]

    assert lit(1.0) == [True] * 4
    assert lit(0.5) == [False, False, True, True]
    assert lit(0.01) == [False, False, False, True]


def test_a_glass_letter_takes_the_pictures_colour_under_it_dimmed_only_to_read():
    """A cell is pixels or a letter, never both: black under each letter read as bars. The
    letter's cell takes the picture's colour there instead, pulled toward the background only as
    far as the ink needs (contrast 4.5)."""
    from spektr_audio.render.palette import contrast_ratio

    deep = banner._glass_style("#5a0a14", "#000000", "#f0e0e0").bgcolor.triplet.hex
    bright = banner._glass_style("#ff4060", "#000000", "#f0e0e0").bgcolor.triplet.hex
    assert deep == "#5a0a14"                               # already dark enough: the picture's own
    assert bright != "#ff4060" and contrast_ratio("#f0e0e0", bright) >= 4.5


def test_the_widget_reads_the_pictures_colour_in_a_cell():


    from textual.geometry import Region

    from spektr_audio.render.palette import Palette
    from spektr_audio.ui.widget import AudioVisualizer

    viz = AudioVisualizer(settings=config.Settings())
    viz.palette = Palette(BUILTIN["hot-pink"])
    top = len(viz.palette.hexes) - 1
    codes = np.array([[0x28FF, 0x2800], [0x28FF, 0x2800]], dtype=np.int64)     # one cell full, one empty
    cidx = np.full((2, 2), top, dtype=np.int64)
    viz._shown = (Region(10, 5, 2, 2), codes, cidx, None, None, 1, True, viz.palette)
    lit, empty = viz.glass_colour(10, 5), viz.glass_colour(11, 5)
    assert lit == viz.palette.hexes[top].lower() or lit.lower() == viz.palette.hexes[top].lower()
    assert empty.lower() == (viz.palette.theme.bg or "#000000").lower()
    assert viz.glass_colour(50, 50) is None


@pytest.mark.parametrize("effect", namecard.EFFECTS)
def test_every_name_card_effect_keeps_the_name_readable(effect):
    """The name must read (2026-12-03). After its entrance (typed, dropped, flown in), with no
    beat to bounce it, every effect shows each letter cell of the name as its own glyph, lit at least
    READ_FLOOR, in nearly every frame. Moves go to the light and to the cells round the word."""
    from types import SimpleNamespace

    import numpy as np

    W, H = 48, 7
    G0, own, y0, x0, ah, aw = namecard._grid("Lanterns", effect, 1, W, H)
    M0 = G0 != namecard.BLANK
    yy, xx = np.mgrid[0:H, 0:W]
    whole = []
    for k in range(30, 120):
        t = k / 30
        g = SimpleNamespace(G=G0, M=M0, own=own, y0=y0, x0=x0, ah=ah, aw=aw, h=H, w=W, yy=yy, xx=xx,
                            cy=(H - 1) / 2, cx=(W - 1) / 2, t=t, v=1, dir=1, speed=1.0, k=1.3, e=0.5, p=0.0,
                            levels=np.full(W, 0.5), wave=np.sin(np.linspace(0, 9, W) + t),
                            grad=(xx / (W - 1) + t * 0.04) % 1.0, seed=12345)
        out, L, K = namecard.EFFECT_FN[effect](g)
        letter = (out == G0) & (K == 1)
        L = np.where(letter, np.maximum(L, namecard.READ_FLOOR), L)
        if effect == "bob":                              # whole letters ride a row: each column keeps its glyphs, lit
            ok = [sorted(out[:, x][out[:, x] != namecard.BLANK].tolist()) == sorted(G0[:, x][M0[:, x]].tolist())
                  and bool((L[:, x][out[:, x] != namecard.BLANK] >= namecard.READ_FLOOR).all()) for x in range(W)]
            whole.append(np.mean([ok[x] for x in range(W) if M0[:, x].any()]))
            continue
        whole.append((letter & (L >= namecard.READ_FLOOR))[M0].mean())
    assert np.mean(np.array(whole) >= 0.98) >= 0.95, (effect, min(whole))


def test_a_postcards_words_hold_at_the_title_then_slide_along_the_top_edge_and_come_back():
    first = "".join(c or "─" for c in banner.ticker("mode — Plasma", 50, 0.0))
    assert first.startswith("── mode — Plasma ")               # where a title sits
    held = banner.ticker("mode — Plasma", 50, banner.CRAWL_HOLD * 0.9)
    assert "".join(c or "─" for c in held) == first
    later = "".join(c or "─" for c in banner.ticker("mode — Plasma", 50, banner.CRAWL_HOLD + 1.0))
    assert later != first and "Plasma" in later
    seen = set()
    for i in range(200):                                       # a full lap: every letter shows up again
        seen.add("".join(c or "─" for c in banner.ticker("mode — Plasma", 50, banner.CRAWL_HOLD + i / 10)))
    assert first in seen


def test_a_crawled_postcard_is_a_closed_box_with_the_time_on_its_bottom_edge():
    from rich.text import Text

    rows = banner.crawl([Text("ab"), Text("x" * 80)], 20, "mode — Bars", 0.0, "#ffffff", "#444444",
                        "#eeeeee", 0.5)
    plain = [r.plain for r in rows]
    assert all(len(p) == 20 for p in plain)                    # long rows cropped, short padded
    assert plain[0][0] == "╭" and plain[0][-1] == "╮" and "mode — Bars" in plain[0]
    assert plain[1].startswith("│ab") and plain[1].endswith("│")
    assert plain[-1] == "╰" + "━" * 9 + "─" * 9 + "╯"


def test_words_too_long_or_too_wide_stay_inside_the_postcard():
    assert banner.crawl_fits("mode — Bars", 54)
    assert not banner.crawl_fits("x" * 60, 54)
    assert not banner.crawl_fits("モード", 54)
