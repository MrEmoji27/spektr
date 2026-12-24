"""The packaged program carries every file that is loaded by a computed name.

PyInstaller reads import statements. It cannot see ``import_module(f".{name}")``, so the spec has to
collect those packages itself, or the exe dies the first time it reaches for one.
"""

import re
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
