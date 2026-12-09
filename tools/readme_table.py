"""Rebuild the README mode table: down the left column, then the right."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
sys.path.insert(0, str(ROOT))

NEW = {
    "Christmas Tree": "a giant Christmas tree, lit from the star down when it comes up: every melody note lights its bulbs, the chord warms the tree, every beat runs a wave of light up to the star and it flares",
    "Breakers": "a beach at night for music with no words: rollers come in from the horizon and break on the downbeat, each melody note is a glint on the water, the chord lights the moon's path",
    "Static Shooting Star": "a night sky over a ridge for music with no words: each melody note sends a meteor across, high notes high, and the chord glows behind the hills",
    "Boombox": "ASCII art that plays: a boombox in characters picked by their shape; kicks punch the cones and hop the box, the tape turns. No music, and it is a still picture",
    "ASCII Orb": "a ringed globe turning in space, all in ASCII: kicks swell it and throw shock rings, the spectrum bulges its rim, the bass widens the ring. It never stands still",
    "Lighthouse": "a lighthouse over a night sea for music with no words: the beam turns once a bar and flashes on the beat, each melody note puts a ship's light on the horizon",
    "Skyline": "a city at night from the road for music with no words: each melody note lights windows, the beat blinks the tower lights and shoves the traffic on",
    "Lanterns": "a lake at night for music with no words: each melody note sends a lantern up from the shore, the chord warms the sky",
    "Lyrics": "the song's words as they are sung, looked up by title and artist",
    "Lyric Line": "only the line being sung, as big as fits, in a font you pick, lit as it is sung",
    "Bootleg": "a netrunner's terminal: the line cut out of a live log in big letters, the word being said on fire, the spectrum in a side panel, its own jack-in boot",
    "TTY": "the song played in a bare terminal: each line printed as it is sung, the one being sung big in classic figlet letters, swept karaoke style",
    "JP LED Wall": "a DJ pad grid: square pads lit together on the beat, in rings, frames, crosses and wipes",
    "Band": "a little band playing what the onset detector hears: every kick, snare and hat lands on the kit",
    "Gonio Beat": "Gonio on the beat: kicks punch the trace and ripple echoes of its shape outward",
    "Lyric Rain": "the song's lines fall down the screen in one steady stream, each crossing the middle bright and swept as it is sung; frozen while paused",
    "Lyric Gonio Hollow": "Lyric Gonio turned inside out: the words are hollow, the beam runs round them and the figure plays all around",
    "Lyric Gonio": "the goniometer's beam writes the line being sung, shaking with the music; between lines the figure plays, a kick echoes the words",
}

HEAD = "| | | | |\n|---|---|---|---|\n"


def main() -> int:
    import spektr_audio.modes as M

    text = README.read_text(encoding="utf-8")
    start = text.index(HEAD)
    body_start = start + len(HEAD)
    end = text.index("\n\n", body_start)
    block = text[body_start:end]

    entries: dict[str, str] = {}
    order: list[str] = []
    for line in block.splitlines():
        parts = [p.strip().strip("|").strip() for p in line.split(" | ")]
        parts += [""] * (5 - len(parts))
        for name, desc in ((parts[0], parts[1]), (parts[2], parts[3])):
            found = re.fullmatch(r"\*\*(.+)\*\*", name)
            if found and desc:
                key = found.group(1)
                entries[key] = desc
                order.append(key)

    listed = [m.name for m in M.listed() if m.name != "None"]
    missing = [n for n in listed if n not in entries and n not in NEW]
    extra = [n for n in entries if n not in listed]
    if missing or extra:
        print(f"table and registry disagree: missing {missing}, stale {extra}")
        return 1

    rows = [entries.get(n) or NEW[n] for n in listed]
    half = (len(rows) + 1) // 2
    left, right = rows[:half], rows[half:]
    out = []
    for i in range(max(len(left), len(right))):
        left_cell = f"**{listed[i]}** | {left[i]}" if i < len(left) else " | "
        right_cell = (f"**{listed[i + half]}** | {right[i]}"
                      if i < len(right) else " | ")
        out.append(f"| {left_cell} | {right_cell} |")
    new_block = "\n".join(out)
    README.write_text(text[:body_start] + new_block + text[end:], encoding="utf-8")
    print(f"{len(rows)} modes, {len(out)} rows, left column then right")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
