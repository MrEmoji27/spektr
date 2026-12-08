"""Build the Google Fonts list spektr offers to download, from a google/fonts checkout.

    git clone --depth 1 --filter=blob:none --no-checkout https://github.com/google/fonts.git gf
    cd gf && git sparse-checkout set --no-cone '/ofl/*/METADATA.pb' '/apache/*/METADATA.pb' '/ufl/*/METADATA.pb'
    git checkout main
    python tools/build_google_fonts.py <path to gf>

Writes spektr_audio/data/google_fonts.tsv (the desktop) and the same file into the Android assets:
family, category, licence, scripts (comma list), one font a line, sorted by name. Only facts from
the repository's METADATA.pb files (Apache 2.0); no font is copied. The fonts themselves are
fetched by the user, from Google, when they pick one.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = (ROOT / "spektr_audio/data/google_fonts.tsv",
       ROOT / "android/app/src/main/assets/fonts/google-fonts.tsv")
SKIP_SUBSETS = {"menu", "latin-ext", "cyrillic-ext", "greek-ext", "vietnamese", "math", "symbols", "music"}


def read(meta: Path) -> tuple | None:
    text = meta.read_text(encoding="utf-8")
    name = re.search(r'^name: "([^"]+)"', text, re.M)
    cat = re.search(r'^category: "([^"]+)"', text, re.M)
    lic = re.search(r'^license: "([^"]+)"', text, re.M)
    if not (name and cat and lic):
        return None
    if not re.search(r'style: "normal"', text):
        return None
    subsets = [s for s in re.findall(r'^subsets: "([^"]+)"', text, re.M) if s not in SKIP_SUBSETS]
    return name.group(1), cat.group(1).lower().replace("_", " "), lic.group(1), ",".join(subsets)


def main(repo: str) -> None:
    rows = sorted({r for m in Path(repo).glob("*/*/METADATA.pb") if (r := read(m))}, key=lambda r: r[0].lower())
    body = "".join("\t".join(r) + "\n" for r in rows)
    for out in OUT:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("# family\tcategory\tlicence\tscripts (from github.com/google/fonts METADATA.pb, Apache 2.0)\n"
                       + body, encoding="utf-8", newline="\n")
    print(len(rows), "families;", sum(len(body.encode()) for _ in [0]), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
