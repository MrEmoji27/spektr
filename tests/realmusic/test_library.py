import json

from realmusic import library


def test_library_created_on_first_use(songs):
    assert library.root() == songs and songs.is_dir()
    assert library.songs() == []


def test_write_json_is_atomic_and_readable(songs):
    p = library.song_dir("a") / "x.json"
    library.write_json(p, {"k": 1})
    assert library.read_json(p, None) == {"k": 1}
    assert not list(p.parent.glob("*.tmp"))


def test_jsonl_appends(songs):
    p = library.song_dir("a") / "t.jsonl"
    library.append_jsonl(p, {"n": 1})
    library.append_jsonl(p, {"n": 2})
    assert [r["n"] for r in library.read_jsonl(p)] == [1, 2]


def test_split_and_ledger(songs):
    library.set_split("a", "tune")
    library.set_split("b", "holdout")
    assert library.split() == {"a": "tune", "b": "holdout"}
    library.ledger("final check", "abc123")
    rows = library.read_jsonl(songs / "holdout-ledger.jsonl")
    assert rows[0]["reason"] == "final check" and rows[0]["commit"] == "abc123"


def test_songs_lists_folders_with_audio(songs):
    (library.song_dir("with") / "audio.wav").write_bytes(b"x")
    library.song_dir("without")
    assert library.songs() == ["with"]


def test_file_hash(songs):
    p = library.song_dir("a") / "f.json"
    assert library.file_hash(p) is None
    p.write_text(json.dumps([1]))
    assert len(library.file_hash(p)) == 16
