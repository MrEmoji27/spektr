"""termenv: which terminal, which shell, through what, from the variables and the parent processes."""
import io

import pytest

from spektr_audio import termenv as T


@pytest.mark.parametrize("env,system,parents,want", [
    ({"WT_SESSION": "x"}, "Windows", [], "windows-terminal"),
    ({"TERM_PROGRAM": "vscode"}, "Windows", [], "vscode"),
    ({"TERM_PROGRAM": "WezTerm"}, "Linux", [], "wezterm"),
    ({"TERM_PROGRAM": "mintty", "MSYSTEM": "MINGW64"}, "Windows", [], "mintty"),
    ({"TERM": "xterm-kitty"}, "Linux", [], "kitty"),
    ({"KONSOLE_VERSION": "230804"}, "Linux", [], "konsole"),
    ({"VTE_VERSION": "7200"}, "Linux", [], "vte"),
    ({"TERM": "foot"}, "Linux", [], "foot"),
    ({"ConEmuANSI": "ON"}, "Windows", [], "conemu"),
    ({"TERMINAL_EMULATOR": "JetBrains-JediTerm"}, "Linux", [], "jetbrains"),
    # tmux writes its own name over the terminal's: the other variables decide.
    ({"TERM_PROGRAM": "tmux", "TMUX": "1", "LC_TERMINAL": "iTerm2"}, "Darwin", [], "iterm2"),
    ({"TERM_PROGRAM": "tmux", "TMUX": "1"}, "Linux", [], "unknown"),
    # No variables: the parents say.
    ({}, "Windows", ["python.exe", "pwsh.exe", "WindowsTerminal.exe"], "windows-terminal"),
    ({}, "Windows", ["python.exe", "cmd.exe", "Code.exe"], "vscode"),
    ({}, "Windows", ["python.exe", "pwsh.exe", "explorer.exe"], "conhost"),
    ({}, "Windows", ["python.exe", "cmd.exe", "Tabby.exe"], "pseudo-console"),
    ({}, "Windows", [], "conhost"),
])
def test_the_terminal_is_named(env, system, parents, want):
    assert T.detect(env, system, None, parents).terminal == want


def test_the_window_class_tells_a_pseudo_console_from_conhost():
    assert T.detect({}, "Windows", "PseudoConsoleWindow", ["explorer.exe"]).terminal == "wt-default"
    assert T.detect({}, "Windows", "PseudoConsoleWindow", ["Orca.exe"]).terminal == "pseudo-console"
    assert T.detect({}, "Windows", "ConsoleWindowClass", []).terminal == "conhost"


@pytest.mark.parametrize("env,system,parents,want", [
    ({}, "Windows", ["python.exe", "pwsh.exe"], "pwsh"),
    ({}, "Windows", ["spektr-audio.exe", "powershell.exe"], "powershell"),
    ({}, "Windows", ["python.exe", "cmd.exe", "pwsh.exe"], "cmd"),        # the nearest shell
    ({"PSModulePath": r"C:\Program Files\PowerShell\7\Modules"}, "Windows", [], "pwsh"),
    ({"PSModulePath": r"C:\Users\x\Documents\WindowsPowerShell\Modules"}, "Windows", [], "powershell"),
    ({"SHELL": "/usr/bin/fish"}, "Linux", [], "fish"),
    ({"SHELL": "/bin/zsh"}, "Darwin", ["-zsh"], "zsh"),
])
def test_the_shell_is_named(env, system, parents, want):
    assert T.detect(env, system, None, parents).shell == want


def test_advice_sets_a_variable_the_way_this_shell_does():
    def var(shell, system="Windows"):
        return T.Env(shell=shell, system=system).set_var("COLORTERM", "truecolor")
    assert var("pwsh") == "$env:COLORTERM='truecolor'"
    assert var("cmd") == "set COLORTERM=truecolor"
    assert var("bash", "Linux") == "export COLORTERM=truecolor"
    assert var("fish", "Linux") == "set -x COLORTERM truecolor"
    assert "PowerShell" in var("unknown") and "cmd" in var("unknown")


def test_windows_terminal_tricks_only_where_it_draws_our_own_output():
    assert T.detect({"WT_SESSION": "x"}, "Windows", None, []).local_wt
    assert not T.detect({"WT_SESSION": "x", "TMUX": "1"}, "Windows", None, []).local_wt
    assert not T.detect({"WT_SESSION": "x", "SSH_CONNECTION": "a b"}, "Linux", None, []).local_wt
    assert T.detect({"WT_SESSION": "x", "SSH_TTY": "/dev/pts/0"}, "Linux", None, []).shader is None
    assert T.detect({"TERM_PROGRAM": "ghostty"}, "Linux", None, []).shader == "ghostty"


def test_sixel_does_not_pass_screen_or_zellij():
    assert not T.detect({"STY": "1"}, "Linux", None, []).sixel_through
    assert not T.detect({"ZELLIJ": "0"}, "Linux", None, []).sixel_through
    assert T.detect({"TMUX": "1"}, "Linux", None, []).sixel_through


def test_the_live_env_follows_the_variables(monkeypatch):
    monkeypatch.setenv("WT_SESSION", "x")
    monkeypatch.delenv("TMUX", raising=False)
    monkeypatch.delenv("SSH_CONNECTION", raising=False)
    monkeypatch.delenv("SSH_TTY", raising=False)
    monkeypatch.delenv("SSH_CLIENT", raising=False)
    assert T.detect().terminal == "windows-terminal"
    monkeypatch.delenv("WT_SESSION")
    monkeypatch.delenv("WT_PROFILE_ID", raising=False)
    assert T.detect().terminal != "windows-terminal"


class _Pipe(io.StringIO):
    def isatty(self):
        return False


def test_no_console_is_said_before_starting(monkeypatch):
    monkeypatch.setattr("sys.stdin", _Pipe())
    monkeypatch.setattr("sys.stdout", _Pipe())
    why = T.no_console_reason({"MSYSTEM": "MINGW64"}, "Windows")
    assert why and "winpty" in why
    why = T.no_console_reason({}, "Linux")
    assert why and "piped" in why
    assert T.no_console_reason({"SPEKTR_ALLOW_NO_TTY": "1"}, "Linux") is None


def test_parents_can_be_read_here():
    names = T.parent_names()
    assert isinstance(names, list) and all(isinstance(n, str) for n in names)
