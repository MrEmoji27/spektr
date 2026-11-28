"""Decode a folder of songs to 48 kHz stereo WAVs for the learned beat detector (personal build).

usage: python tools/learnbeat/decode.py SRC_DIR OUT_DIR [--ffmpeg PATH]
Each file becomes OUT_DIR/audio/<prefix><n>.wav; OUT_DIR/index.tsv maps ids to file names, so the
names never reach anything tracked. Audio is decoded by ffmpeg only, never opened otherwise.
"""
import os
import subprocess
import sys

src, out = sys.argv[1], sys.argv[2]
ff = sys.argv[sys.argv.index("--ffmpeg") + 1] if "--ffmpeg" in sys.argv else "ffmpeg"
prefix = sys.argv[sys.argv.index("--prefix") + 1] if "--prefix" in sys.argv else "pl"
os.makedirs(os.path.join(out, "audio"), exist_ok=True)
rows = []
for i, name in enumerate(sorted(os.listdir(src)), 1):
    sid = f"{prefix}{i:03d}"
    rows.append(f"{sid}\t{name}")
    dst = os.path.join(out, "audio", sid + ".wav")
    if os.path.exists(dst):
        continue
    r = subprocess.run([ff, "-nostdin", "-loglevel", "error", "-i", os.path.join(src, name), "-vn",
                        "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", dst], capture_output=True)
    if r.returncode:
        print("failed", sid, r.stderr[-200:])
with open(os.path.join(out, "index.tsv"), "w", encoding="utf-8") as f:
    f.write("\n".join(rows) + "\n")
print(len(rows), "songs")
