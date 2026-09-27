"""Compatibility surface for the UI shell and command-line entry point."""

from . import cli as _cli


def _shell():
    from .ui import app as _app

    return _app


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    if name in vars(_cli):
        return getattr(_cli, name)
    try:
        return getattr(_shell(), name)
    except AttributeError:
        raise AttributeError(f"module 'spektr_audio.app' has no attribute {name!r}") from None


def __dir__():
    return sorted(set(globals()).union(vars(_shell()), vars(_cli)))


if __name__ == "__main__":
    _cli.main()
