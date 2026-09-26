
from realmusic import library, taps


def _review():
    return taps.Review([taps.Tap("beat", 1.0), taps.Tap("beat", 0.5), taps.Tap("bar", 0.5)])


def test_taps_sort_and_keep_their_raw_time():
    r = _review()
    assert [t.t for t in r.taps] == [0.5, 0.5, 1.0]
    i = r.nearest(1.0, "beat")
    r.move(i, 0.02)
    assert r.taps[i].t == 1.02 and r.taps[i].raw_t == 1.0


def test_delete_add_and_ambiguous_spans_leave_the_reference():
    r = _review()
    r.add("section", 0.7, "chorus")
    r.mark_ambiguous(0.9, 1.1)
    assert list(taps.reference(r, "beat")) == [0.5]
    r.delete(r.nearest(0.5, "bar"))
    assert list(taps.reference(r, "bar")) == []
    assert taps.reference(r, "section")[0] == 0.7


def test_save_is_atomic_and_raw_is_untouched(songs):
    d = library.song_dir("s")
    library.append_jsonl(d / "taps.raw.jsonl", {"kind": "beat", "t": 1.0, "label": "", "mono": 5.0})
    raw_before = (d / "taps.raw.jsonl").read_bytes()
    r = taps.Review(taps.load_raw("s"))
    r.move(0, -0.01)
    taps.save_reviewed("s", r)
    assert (d / "taps.raw.jsonl").read_bytes() == raw_before
    back = taps.load_reviewed("s")
    assert back.taps[0].t == 0.99 and back.taps[0].raw_t == 1.0
    assert not list(d.glob("*.tmp"))


def test_nearest_on_empty():
    assert taps.Review([]).nearest(1.0) is None
    assert taps.reference(taps.Review([]), "beat").size == 0
