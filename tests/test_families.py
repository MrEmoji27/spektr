"""Every mode has one place in the family tree (modes/families.py), and the tree names no
stranger: the picker sorts and labels by it, the Android app sections by it."""
from __future__ import annotations

from spektr_audio import modes as M
from spektr_audio.modes import families


def _listed_names():
    return [m.name for m in M.MODES if m.name != "None"]


def test_every_mode_has_a_place_in_the_tree():
    loose = [n for n in _listed_names() if families._base(n) not in families._PLACE]
    assert not loose, f"place these in modes/families.py: {loose}"


def test_the_tree_names_only_modes_that_exist_once_each():
    names = [n for subs in families.FAMILIES.values() for ms in subs.values() for n in ms]
    assert len(names) == len(set(names)), "a mode in two places"
    real = {families._base(n) for n in _listed_names()}
    assert not [n for n in names if n not in real], "the tree names a mode that is not registered"


def test_a_variant_sits_with_its_base_and_a_stranger_falls_back_by_group():
    assert families.place("Scope (o)") == families.place("Scope") == ("traces", "waves")
    assert families.place("Some Plugin Mode", "lofi") == ("night", "scenes")
    assert families.label("Lanterns") == "night · scenes"


def test_sorting_keeps_kin_together():
    names = sorted(_listed_names(), key=families.order)
    seen, last = [], None
    for n in names:
        fam = families.family(n)
        if fam != last:
            assert fam not in seen, f"{fam} split in two"
            seen.append(fam)
            last = fam
