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
    said = glow.switch(True, {}, tmp_path)
    assert "no glow here" in said
    assert "Windows Terminal" in said and "Ghostty" in said, "where it does work"
    assert "Kitty" in said and "Alacritty" in said, "and where it never will"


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
            seen["file"] = json.loads(path.read_text(encoding="utf-8"))["profiles"]["list"][0]

    asyncio.run(run())
    assert (seen["before"], seen["after"]) == ("off", "on")
    assert glow.WT_KEY in seen["file"], "in the terminal's settings while spektr runs"
    after = json.loads(path.read_text(encoding="utf-8"))["profiles"]["list"][0]
    assert glow.WT_KEY not in after, "and out of them once it quits"


def test_the_glow_lasts_only_while_spektr_runs(tmp_path, monkeypatch):
    """2026-11-05: the first version left the user's whole shell glowing after spektr quit."""
    import asyncio

    from spektr_audio import config
    from spektr_audio.app import Spektr

    env, path = _wt(tmp_path)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "config.json").write_text(json.dumps({"glow": True}), encoding="utf-8")
    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.load(cfg), config_dir=cfg)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.3)
            seen["running"] = glow.state()

    asyncio.run(run())
    assert seen["running"] == "on", "wanted, so on while spektr runs"
    assert glow.state() == "off", "and gone when it quits"


def test_a_crash_leftover_is_taken_out_at_the_next_start(tmp_path):
    env, path = _wt(tmp_path)
    cfg = tmp_path / "cfg"
    glow.session_on(env, cfg)
    assert glow.state(env) == "on" and glow._marker(cfg).exists()
    # spektr dies here; the next start (or spektr --glow-off) runs cleanup
    assert glow.cleanup(cfg) == "Glow off."
    assert glow.state(env) == "off" and not glow._marker(cfg).exists()


def test_cleanup_never_touches_a_glow_set_by_hand(tmp_path):
    env, path = _wt(tmp_path)
    cfg = tmp_path / "cfg"
    glow.switch(True, env, cfg)            # by hand: no marker
    assert glow.cleanup(cfg) is None
    assert glow.state(env) == "on"


def test_the_glow_never_outlives_spektr_the_watcher_takes_it_out(tmp_path):
    """2026-11-07: after a native crash, and after spektr was killed, the shell kept glowing until
    spektr next started. The watcher waits on spektr's process, however it ends, then cleans up."""
    import subprocess
    import sys

    env, path = _wt(tmp_path)
    cfg = tmp_path / "cfg"
    glow.session_on(env, cfg)
    mark = json.loads((cfg / "shaders" / "glow-on.json").read_text(encoding="utf-8"))
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        mark["pid"] = child.pid                       # the glow belongs to that "spektr" ...
        (cfg / "shaders" / "glow-on.json").write_text(json.dumps(mark), encoding="utf-8")
        child.kill()                                  # ... which is killed, no clean-up of its own
        child.wait()
        assert glow.state(env) == "on"
        assert glow.watch(child.pid, cfg) == 0
    finally:
        child.kill()
    assert glow.state(env) == "off" and not (cfg / "shaders" / "glow-on.json").exists()


def test_a_watcher_never_takes_out_a_newer_spektrs_glow(tmp_path):
    env, path = _wt(tmp_path)
    cfg = tmp_path / "cfg"
    glow.session_on(env, cfg)                         # the marker names this process
    assert glow.cleanup(cfg, owner=1) is None         # an old spektr's watcher: not its glow
    assert glow.state(env) == "on"
    assert glow.cleanup(cfg) == "Glow off."


def test_the_watcher_is_started_hidden_with_spektrs_pid_and_folder(tmp_path, monkeypatch):
    import os
    import subprocess
    import sys

    seen = []
    monkeypatch.delenv("SPEKTR_NO_GLOW_WATCH", raising=False)
    monkeypatch.setattr(glow, "_watcher", None)
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: seen.append((cmd, kw)) or object())
    glow._watch_from(tmp_path)
    glow._watch_from(tmp_path)                        # once per run
    assert len(seen) == 1
    cmd, kw = seen[0]
    assert cmd[-3:] == ["--glow-watch", str(os.getpid()), str(tmp_path)]
    assert kw["stdin"] is subprocess.DEVNULL and kw["stdout"] is subprocess.DEVNULL
    if sys.platform == "win32":
        assert kw["creationflags"] & 0x08000000, "no window of its own"
    else:
        assert kw["start_new_session"]


def test_spektr_glow_watch_runs_the_watcher_and_exits(tmp_path):
    import subprocess
    import sys

    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    done = subprocess.run([sys.executable, "-m", "spektr_audio", "--glow-watch", str(dead.pid), str(tmp_path)],
                          capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr
