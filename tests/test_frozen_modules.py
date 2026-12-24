"""The packaged program carries every file that is loaded by a computed name.

PyInstaller reads import statements. It cannot see ``import_module(f".{name}")``, so the spec has to
collect those packages itself, or the exe dies the first time it reaches for one.
"""

import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "spektr_audio"


def _loaded_by_computed_name() -> set[str]:
    found = set()
    for path in PACKAGE.rglob("*.py"):
        if re.search(r"import_module\(\s*f[\"']", path.read_text("utf-8")):
            found.add(".".join(path.parent.relative_to(ROOT).parts))
    return found


def test_the_spec_collects_every_package_loaded_by_a_computed_name():
    spec = (ROOT / "packaging" / "spektr.spec").read_text("utf-8")
    collected = set(re.findall(r'^hiddenimports \+= collect_submodules\("([\w.]+)"\)', spec, re.M))
    needed = _loaded_by_computed_name()
    assert {"spektr_audio.modes", "spektr_audio.platform"} <= needed
    assert needed <= collected, f"not in the exe: {sorted(needed - collected)}"


def _fit_linux(env, *there):
    entry = runpy.run_path(str(ROOT / "packaging" / "entry.py"), run_name="entry")
    entry["fit_linux"](env, exists=lambda path: path in there)
    return env


def test_the_linux_binary_finds_the_certificates_of_the_system_it_runs_on():
    arch = "/etc/ssl/certs/ca-certificates.crt"
    assert _fit_linux({}, arch) == {"SSL_CERT_FILE": arch}
    assert _fit_linux({}) == {}
    assert _fit_linux({"SSL_CERT_FILE": "/mine"}, arch) == {"SSL_CERT_FILE": "/mine"}
    assert _fit_linux({"SSL_CERT_DIR": "/mine"}, arch) == {"SSL_CERT_DIR": "/mine"}


def test_programs_the_linux_binary_starts_get_their_own_libraries():
    assert _fit_linux({"LD_LIBRARY_PATH": "/tmp/_MEI1"}) == {}
    assert _fit_linux({"LD_LIBRARY_PATH": "/tmp/_MEI1:/opt/x", "LD_LIBRARY_PATH_ORIG": "/opt/x"}) == {"LD_LIBRARY_PATH": "/opt/x"}
