"""Turning the terminal's glow on and off from spektr's settings: only spektr's own line, ever."""

import json

from spektr_audio import glow

GUID = "{2c4de342-38b7-51cf-b940-2309a097f518}"

WT_FILE = """// Windows Terminal settings, as it writes them, comments and all
{
    "defaultProfile": "%s",
    "profiles": {
        "defaults": {},
        "list": [
            {
                "guid": "%s",
                "name": "PowerShell", // the one spektr runs in
                "font": {"face": "Cascadia Mono"},
            },
            {"guid": "{0caa0dad-35be-5f56-a8ff-afceeeaa6101}", "name": "cmd"}
        ]
    },
    /* themes and the rest */
    "schemes": []
}
""" % (GUID, GUID)


def _wt(tmp_path, text=WT_FILE):
    local = tmp_path / "local"
    path = local / "Packages" / "Microsoft.WindowsTerminal_8wekyb3d8bbwe" / "LocalState" / "settings.json"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    env = {"WT_SESSION": "x", "WT_PROFILE_ID": GUID, "LOCALAPPDATA": str(local)}
    return env, path


def test_windows_terminal_glow_goes_on_this_profile_and_off_again(tmp_path):
    env, path = _wt(tmp_path)
    cfg = tmp_path / "cfg"
    assert glow.state(env) == "off"

    said = glow.switch(True, env, cfg)
    assert "Glow on for this profile" in said
    data = json.loads(path.read_text(encoding="utf-8"))
    mine, other = data["profiles"]["list"]
    shader = mine[glow.WT_KEY]
    assert shader == str(cfg / "shaders" / "glow.hlsl") and (cfg / "shaders" / "glow.hlsl").exists()
    assert glow.WT_KEY not in other and glow.WT_KEY not in data["profiles"]["defaults"]
    assert mine["font"] == {"face": "Cascadia Mono"}, "the rest of the file survives"
    assert path.with_name("settings.json.spektr-backup").read_text(encoding="utf-8") == WT_FILE
    assert glow.state(env) == "on"

    assert glow.switch(False, env, cfg) == "Glow off."
    assert glow.WT_KEY not in json.loads(path.read_text(encoding="utf-8"))["profiles"]["list"][0]
    assert glow.state(env) == "off"


def test_someone_elses_shader_is_left_alone(tmp_path):
    env, path = _wt(tmp_path)
    data = json.loads(glow._strip_jsonc(WT_FILE))
    data["profiles"]["list"][0][glow.WT_KEY] = "C:\\shaders\\crt.hlsl"
    path.write_text(json.dumps(data), encoding="utf-8")
    before = path.read_text(encoding="utf-8")
    assert glow.state(env) == "other shader"
    assert "another shader" in glow.switch(True, env, tmp_path / "cfg")
    assert "another shader" in glow.switch(False, env, tmp_path / "cfg")
    assert path.read_text(encoding="utf-8") == before


def test_a_profile_missing_from_the_file_falls_back_to_the_defaults(tmp_path):
    env, path = _wt(tmp_path)
    env["WT_PROFILE_ID"] = "{11111111-1111-1111-1111-111111111111}"
    assert "every profile" in glow.switch(True, env, tmp_path / "cfg")
    assert glow.WT_KEY in json.loads(path.read_text(encoding="utf-8"))["profiles"]["defaults"]


def test_comments_and_commas_inside_strings_survive_the_strip():
    text = '{"a": "http://x//y", "b": "/* no */", "c": [1, 2,], }'
    assert json.loads(glow._strip_jsonc(text)) == {"a": "http://x//y", "b": "/* no */", "c": [1, 2]}


def test_ghostty_gets_one_marked_line_and_loses_only_that(tmp_path):
    env = {"TERM_PROGRAM": "ghostty", "XDG_CONFIG_HOME": str(tmp_path / "xdg")}
    path = tmp_path / "xdg" / "ghostty" / "config"
    path.parent.mkdir(parents=True)
    path.write_text("font-size = 13\ntheme = dark\n", encoding="utf-8")
    assert glow.state(env) == "off"
    assert "Glow on" in glow.switch(True, env, tmp_path / "cfg")
    text = path.read_text(encoding="utf-8")
    assert glow.MARK + "\ncustom-shader = " in text and text.endswith("glow.glsl\n")
    assert glow.state(env) == "on"
    glow.switch(False, env, tmp_path / "cfg")
    assert path.read_text(encoding="utf-8") == "font-size = 13\ntheme = dark\n"


def test_a_terminal_without_shaders_is_told_so(tmp_path):
    assert glow.state({}) == "not this terminal"
    assert "Windows Terminal or Ghostty" in glow.switch(True, {}, tmp_path)


def test_the_settings_panel_has_a_glow_row_that_flips_it(tmp_path, monkeypatch):
    import asyncio

    from spektr_audio.app import Spektr
    from spektr_audio.ui.settings import SettingsPanel

    env, path = _wt(tmp_path)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    seen = {}

    async def run() -> None:
        app = Spektr(config_dir=tmp_path / "cfg")
        app.notify = lambda *a, **k: None
        async with app.run_test(size=(120, 40)) as pilot:
            app.action_settings()
            await pilot.pause(0.2)
            panel = app.query_one(SettingsPanel)
            i = next(n for n, s in enumerate(panel._settings) if s.key == "glow")
            seen["before"] = panel._value(panel._settings[i])
            panel.query_one("#rows").highlighted = i
            panel.action_step(1)
            seen["after"] = panel._value(panel._settings[i])

    asyncio.run(run())
    assert (seen["before"], seen["after"]) == ("off", "on")
    assert glow.WT_KEY in json.loads(path.read_text(encoding="utf-8"))["profiles"]["list"][0]
