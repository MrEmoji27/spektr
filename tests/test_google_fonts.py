"""Free fonts from Google Fonts on the desktop (googlefonts.py, Shift+F "get more fonts…"): the font
under the cursor is fetched and shown, Enter keeps it, Esc drops it, Delete removes one kept, as
easily (2026-12-09). The network is faked: a shipped font file stands in for Google's."""
from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest

from spektr_audio import config, googlefonts, ownfonts
from spektr_audio.ui.pickers import FontPicker

REAL_GET = googlefonts._get     # conftest puts an offline one in its place

SHIPPED = Path(ownfonts.__file__).parent / "fonts"
# Stand-ins: the family Google would send under each name.
FILES = {"Anton": "Anton-Regular.ttf", "Press Start 2P": "PressStart2P-Regular.ttf"}


def _fake_google(monkeypatch, asked=None):
    def get(url, limit):
        if asked is not None:
            asked.append(url)
        if url.startswith(googlefonts.CSS):
            name = url[len(googlefonts.CSS):].replace("+", " ")
            if name not in FILES:
                raise googlefonts.FetchError("Google Fonts has no font by that name")
            return (f"@font-face {{ font-family: '{name}'; font-style: normal; "
                    f"src: url(https://fonts.gstatic.com/s/x/{FILES[name]}) format('truetype'); }}").encode()
        return (SHIPPED / url.rsplit("/", 1)[1]).read_bytes()
    monkeypatch.setattr(googlefonts, "_get", get)


def test_the_css_gives_the_upright_ttf_on_google_s_host_only():
    css = ("@font-face { font-style: italic; src: url(https://fonts.gstatic.com/a.ttf); }"
           "@font-face { font-style: normal; src: url(https://evil.example/b.ttf); }"
           "@font-face { font-style: normal; src: url(https://fonts.gstatic.com/c.ttf); }")
    assert googlefonts.font_url(css) == "https://fonts.gstatic.com/c.ttf"


def test_fetch_keep_and_remove(monkeypatch, tmp_path):
    _fake_google(monkeypatch)
    font = googlefonts.preview("Anton")
    assert ownfonts.find("file:Anton") == font                  # shown, not kept
    assert not any(f.family == "Anton" for f in ownfonts.scan())
    kept = googlefonts.keep("Anton", font.path)
    assert kept.path.parent == ownfonts.folder() and googlefonts.is_downloaded(kept)
    assert ownfonts.preview() is None
    googlefonts.remove(kept)
    assert not kept.path.exists() and not any(f.family == "Anton" for f in ownfonts.scan())


def test_a_bad_answer_never_leaves_a_font(monkeypatch):
    def junk(url, limit):
        if url.startswith(googlefonts.CSS):
            return b"@font-face { font-style: normal; src: url(https://fonts.gstatic.com/x.ttf); }"
        return b"<html>not a font</html>"
    monkeypatch.setattr(googlefonts, "_get", junk)
    try:
        googlefonts.preview("Anton")
    except googlefonts.FetchError as exc:
        assert "not a font" in str(exc)
    else:
        raise AssertionError("junk was taken for a font")
    assert not list(googlefonts.preview_folder().glob("*"))


def test_a_file_the_user_put_there_is_never_removed():
    where = ownfonts.folder()
    where.mkdir(parents=True, exist_ok=True)
    shutil.copy(SHIPPED / "Anton-Regular.ttf", where / "Anton-Regular.ttf")
    own = next(f for f in ownfonts.scan(fresh=True) if f.family == "Anton")
    assert not googlefonts.is_downloaded(own)


def _run(tmp_path, monkeypatch, mode, steps, **settings):
    from spektr_audio.app import Spektr
    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, **settings), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode(mode)
            app.notify = lambda message, **kw: seen.setdefault("notes", []).append(message)
            for step in steps:
                if step == "wait":
                    await pilot.pause(1.2)
                    continue
                if step.startswith("type:"):
                    for ch in step[5:]:
                        await pilot.press(ch if ch != " " else "space")
                    await pilot.pause(0.2)
                    continue
                await pilot.press(step)
                await pilot.pause(0.2)
                pickers = list(app.screen.query(FontPicker))
                seen.setdefault("titles", []).append(pickers[0]._title if pickers else None)
            seen["style"] = app.settings.lyric_style
            seen["tty"] = app.settings.tty_style

    asyncio.run(run())
    return seen


def test_shift_f_reaches_the_free_fonts_and_esc_puts_the_old_font_back(tmp_path, monkeypatch):
    _fake_google(monkeypatch)
    seen = _run(tmp_path, monkeypatch, "Lyrics", ["F", "type:get more", "enter", "type:Anton", "wait", "escape"],
                lyric_style="serif")
    assert any(t and t.startswith("free fonts") for t in seen["titles"])
    assert seen["style"] == "serif"
    assert not any(f.family == "Anton" for f in ownfonts.scan(fresh=True))
    assert not list(googlefonts.preview_folder().glob("*.ttf"))


def test_enter_keeps_it_and_delete_takes_it_away(tmp_path, monkeypatch):
    _fake_google(monkeypatch)
    seen = _run(tmp_path, monkeypatch, "Lyrics", ["F", "type:get more", "enter", "type:Anton", "wait", "enter", "wait"],
                lyric_style="serif")
    assert seen["style"] == "file:Anton", seen.get("notes")
    font = next(f for f in ownfonts.scan(fresh=True) if f.family == "Anton")
    assert googlefonts.is_downloaded(font)
    seen = _run(tmp_path, monkeypatch, "Lyrics", ["F", "type:Anton", "delete", "escape"], lyric_style="file:Anton")
    assert not font.path.exists()
    assert seen["style"] == "clean"


def test_tty_lists_monospaced_fonts_only(tmp_path, monkeypatch):
    from spektr_audio.app import Spektr
    got = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode("TTY")
            app._pick_google_font("TTY")
            await pilot.pause(0.2)
            got["items"] = list(app.screen.query(FontPicker).first()._items)

    asyncio.run(run())
    mono = {f.name for f in googlefonts.families() if f.mono}
    assert got["items"] and set(got["items"]) <= mono and "VT323" in got["items"]


def test_a_small_answer_that_unpacks_huge_is_refused(monkeypatch):
    """The size is checked while unpacking: 20 KB of gzip can hold 20 MB."""
    import gzip
    import io

    class Answer(io.BytesIO):
        headers = {"Content-Encoding": "gzip"}

    monkeypatch.setattr(googlefonts.urllib.request, "urlopen",
                        lambda *a, **k: Answer(gzip.compress(b"0" * 20_000_000)))
    with pytest.raises(googlefonts.FetchError):
        REAL_GET("https://fonts.googleapis.com/x", 200_000)
