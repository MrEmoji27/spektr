"""The doctor's deep checks: measured on the spot, never raising, always saying what to do."""

import numpy as np

from spektr_audio import checkup, doctor


def test_speed_times_the_users_mode_first_and_the_references_after():
    rows = checkup.speed(80, 24, "Bars", 60)
    names = [c.name for c in rows]
    assert names[0] == "Bars (yours)"
    assert "Pulse" in names and "Crosscurrent" in names
    assert all("ms a frame at 80 x 24" in c.value for c in rows)


def test_a_mode_too_slow_for_the_rate_is_a_warning_with_a_fix(monkeypatch):
    monkeypatch.setattr(checkup, "mode_ms", lambda name, w, h: 15.0)
    rows = checkup.speed(80, 24, "Bars", 60)
    mine = rows[0]
    assert mine.status == doctor.WARN and "Fix:" in mine.advice
    assert all(c.status != doctor.WARN for c in rows[1:]), "only your own mode is a problem"


def test_a_mode_that_crashes_is_named_not_raised(monkeypatch):
    def boom(name, w, h):
        raise ValueError("bad")
    monkeypatch.setattr(checkup, "mode_ms", boom)
    rows = checkup.speed(80, 24, "Bars", 60)
    assert rows and all(c.status == doctor.BAD and "Fix:" in c.advice for c in rows)


def test_an_unknown_mode_is_left_out():
    rows = checkup.speed(80, 24, "No Such Mode", 60)
    assert [c.name for c in rows] == ["Bars", "Pulse", "Crosscurrent"]


def test_the_analyser_is_timed():
    c = checkup.analyser()
    assert c.status in (doctor.OK, doctor.WARN)
    assert "ms a hop" in c.value and "% of one core" in c.value


def test_listen_tells_silence_from_sound(monkeypatch):
    import spektr_audio.audio.capture as cap_mod

    class Ring:
        def __init__(self, level):
            self.level, self.written = level, 0

        def latest(self, n):
            return np.full((n, 2), self.level, dtype=np.float32)

    class Fake:
        level = 0.0

        def __init__(self):
            self.ring = Ring(Fake.level)

        def start(self):
            self.ring.written = 48000

        def stop(self):
            pass

    monkeypatch.setattr(cap_mod, "Capture", Fake)
    monkeypatch.setattr(checkup.time, "sleep", lambda s: setattr(fake_ring[0], "written", 96000))
    fake_ring = [None]
    orig_init = Fake.__init__

    def init(self):
        orig_init(self)
        fake_ring[0] = self.ring
    monkeypatch.setattr(Fake, "__init__", init)

    assert checkup.listen().value == "digital silence"
    Fake.level = 0.1
    c = checkup.listen()
    assert c.status == doctor.OK and c.value == "sound, peak -20 dB"


def test_the_engine_checks_need_no_terminal_and_print_as_ascii():
    rows = checkup.engine_checks(60, 20, "Bars", 60)
    text = doctor.report(rows)
    assert text.isascii()
    for c in doctor.problems(rows):
        assert "Fix:" in c.advice, c.name


def test_the_startup_check_stays_quick():
    rows = doctor.collect(env={}, system="Linux", audio=False)
    assert not any(c.area == "speed" for c in rows), "the start-up check measures nothing"


def test_the_doctor_checks_the_lyric_faces_and_letter_fonts(monkeypatch, tmp_path):
    """2026-12-09: the doctor says whether the shipped lyric faces are all there, which of your own
    .ttf/.otf it found, and whether the lyric modes can write real text."""
    from spektr_audio import checkup, fontstyles, ownfonts
    from spektr_audio.doctor import INFO, OK, WARN
    from spektr_audio.render import textraster

    assert checkup.lyric_faces().status == OK
    monkeypatch.setattr(fontstyles, "FILES", fontstyles.FILES + ("Nowhere-Regular.ttf",))
    gone = checkup.lyric_faces()
    assert gone.status == WARN and "Nowhere-Regular.ttf" in gone.advice and "clean" in gone.advice

    monkeypatch.setattr(ownfonts, "scan", lambda fresh=False: ())
    monkeypatch.setattr(ownfonts, "folder", lambda: tmp_path)
    assert checkup.letter_fonts().status == INFO and "none yet" in checkup.letter_fonts().value

    monkeypatch.setattr(textraster, "available", lambda: False)
    off = checkup.real_text()
    assert off.status == INFO and "grid" in off.value and "Windows" in off.advice
    monkeypatch.setattr(textraster, "available", lambda: True)
    assert checkup.real_text().status == OK
