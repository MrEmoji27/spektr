"""Generate every icon in the project from the two logos in ``assets/``.

The logo (Roshan, RRDOJ; December 2026) is a white S cut in five pieces, on a field: black
(``assets/spektr-dark.png``) or blue (``assets/spektr.png``). Both are 1024 px squares and the
mark sits in the same place on each. Run this only when the logo changes:

    python packaging/make_icon.py

It writes:

* ``assets/spektr.svg``: the favicon. Blue field, black when the browser is in dark mode.
* ``assets/spektr-light.svg``, ``assets/spektr-dark.svg``: one field each, for a page that
  switches its own theme (the site swaps them in ``showTheme``).
* ``packaging/spektr.ico``: the Windows program and installer icon, the blue logo with its
  corners rounded (a black square vanishes on a dark taskbar).
* ``android/.../mipmap-*/ic_launcher_foreground.png``: the mark alone on transparency, sized to
  the adaptive icon's safe circle; ``ic_launcher.png``: the blue logo, for launchers before 8.0.
* ``android/.../drawable/ic_launcher_monochrome.xml``, ``ic_notification.xml``: the mark as a
  vector, for themed icons and the status bar.

The vectors come from tracing the mark (OpenCV contours, simplified to within a pixel of the
1024 px drawing), so this needs Pillow and opencv-python.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ModuleNotFoundError:
    sys.exit("this script needs Pillow and numpy:  pip install pillow numpy")

ROOT = Path(__file__).resolve().parent.parent
LIGHT = ROOT / "assets" / "spektr.png"
DARK = ROOT / "assets" / "spektr-dark.png"
ICO = Path(__file__).with_name("spektr.ico")
RES = ROOT / "android" / "app" / "src" / "main" / "res"

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}

#: The adaptive icon's canvas, and the mark's width on it: the S is near square with two square
#: corners, so 46 units keeps its diagonal (65) inside the 66-unit safe circle every mask shows.
CANVAS_UNITS = 108
MARK_UNITS = 46
#: The status-bar icon: the mark fills a 24-unit box but for this margin.
NOTE_UNITS, NOTE_MARGIN = 24, 1.5
#: How far a traced edge may stray from the drawing, in its pixels.
TRACE_TOLERANCE = 0.8


def field(path: Path) -> str:
    """The logo's field colour, read from its corner."""
    r, g, b = Image.open(path).convert("RGB").getpixel((4, 4))
    return f"#{r:02X}{g:02X}{b:02X}"


def load_mark() -> Image.Image:
    """The white mark, alone, at full size: the dark logo's light as alpha."""
    src = Image.open(DARK).convert("L")
    mark = Image.new("RGBA", src.size, (255, 255, 255, 0))
    mark.putalpha(src)
    return mark


def trace() -> tuple[list[np.ndarray], tuple[int, int, int, int], int]:
    """The mark's pieces as polygons in the drawing's pixels, its ink box, and the drawing's size."""
    try:
        import cv2
    except ModuleNotFoundError:
        sys.exit("tracing the mark needs OpenCV:  pip install opencv-python")
    lum = np.asarray(Image.open(DARK).convert("L"))
    ink = (lum > 127).astype(np.uint8)
    found, _ = cv2.findContours(ink, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    pieces = [cv2.approxPolyDP(c, TRACE_TOLERANCE, True)[:, 0, :].astype(np.float64)
              for c in found if cv2.contourArea(c) > 100]
    if not pieces:
        sys.exit(f"{DARK} looks empty: no mark to trace")
    pieces.sort(key=lambda p: (round(p[:, 1].min() / 50), p[:, 0].min()))
    allp = np.concatenate(pieces)
    box = (int(allp[:, 0].min()), int(allp[:, 1].min()), int(allp[:, 0].max()) + 1, int(allp[:, 1].max()) + 1)
    return pieces, box, lum.shape[1]


def path_data(pieces, scale: float = 1.0, dx: float = 0.0, dy: float = 0.0, digits: int = 1) -> str:
    """SVG / Android path data for the pieces, each point ``p * scale + (dx, dy)``."""
    out = []
    for p in pieces:
        q = p * scale + (dx, dy)
        pts = [f"{x:.{digits}f},{y:.{digits}f}" for x, y in q]
        out.append("M" + pts[0] + "L" + " ".join(pts[1:]) + "Z")
    return "".join(out)


def write_svgs(pieces, size: int, light: str, dark: str) -> None:
    mark = path_data(pieces)
    head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}">'
    auto = (head + f"<style>rect{{fill:{light}}}@media (prefers-color-scheme:dark){{rect{{fill:{dark}}}}}</style>"
            f'<rect width="{size}" height="{size}"/><path fill="#FFF" d="{mark}"/></svg>\n')
    (ROOT / "assets" / "spektr.svg").write_text(auto, encoding="utf-8")
    for name, colour in (("light", light), ("dark", dark)):
        one = head + f'<rect width="{size}" height="{size}" fill="{colour}"/><path fill="#FFF" d="{mark}"/></svg>\n'
        (ROOT / "assets" / f"spektr-{name}.svg").write_text(one, encoding="utf-8")
    print("wrote assets/spektr.svg (follows the browser), spektr-light.svg, spektr-dark.svg")


def rounded(img: Image.Image, radius_share: float = 0.125) -> Image.Image:
    """The image with its corners rounded off to transparency."""
    img = img.convert("RGBA")
    cut = Image.new("L", img.size, 0)
    ImageDraw.Draw(cut).rounded_rectangle([0, 0, img.width - 1, img.height - 1],
                                          radius=int(img.width * radius_share), fill=255)
    img.putalpha(cut)
    return img


def write_ico() -> None:
    rounded(Image.open(LIGHT).resize((512, 512), Image.LANCZOS)).save(ICO, sizes=[(s, s) for s in ICO_SIZES])
    print(f"wrote {ICO.relative_to(ROOT)}  ({', '.join(f'{s}x{s}' for s in ICO_SIZES)})")


def write_android(mark: Image.Image, box) -> None:
    ink = mark.crop(box)
    for bucket, factor in DENSITIES.items():
        canvas = round(CANVAS_UNITS * factor)
        w = round(MARK_UNITS * factor)
        scaled = ink.resize((w, max(1, round(ink.height * w / ink.width))), Image.LANCZOS)
        fg = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
        fg.alpha_composite(scaled, ((canvas - scaled.width) // 2, (canvas - scaled.height) // 2))
        out = RES / f"mipmap-{bucket}"
        out.mkdir(parents=True, exist_ok=True)
        fg.save(out / "ic_launcher_foreground.png")
        legacy_px = round(48 * factor)
        Image.open(LIGHT).convert("RGBA").resize((legacy_px, legacy_px), Image.LANCZOS).save(out / "ic_launcher.png")
        print(f"wrote {out.relative_to(ROOT)}/  ({canvas}px adaptive, {legacy_px}px legacy)")


def vector_xml(note: str, units: int, d: str) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!-- {note}
     Written by packaging/make_icon.py from the traced logo: do not edit by hand. -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="{units}dp"
    android:height="{units}dp"
    android:viewportWidth="{units}"
    android:viewportHeight="{units}">
    <path
        android:fillColor="#FFFFFFFF"
        android:pathData="{d}" />
</vector>
"""


def write_vectors(pieces, box) -> None:
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    k = MARK_UNITS / w
    d = path_data(pieces, k, (CANVAS_UNITS - w * k) / 2 - x0 * k, (CANVAS_UNITS - h * k) / 2 - y0 * k, 2)
    (RES / "drawable" / "ic_launcher_monochrome.xml").write_text(vector_xml(
        "The logo's mark for themed icons: the launcher tints it, so no colour of its own;\n"
        "     laid out on the 108-unit adaptive canvas like the foreground.", CANVAS_UNITS, d), encoding="utf-8")
    k = (NOTE_UNITS - 2 * NOTE_MARGIN) / max(w, h)
    d = path_data(pieces, k, (NOTE_UNITS - w * k) / 2 - x0 * k, (NOTE_UNITS - h * k) / 2 - y0 * k, 2)
    (RES / "drawable" / "ic_notification.xml").write_text(vector_xml(
        "The logo's mark for the status bar: the system tints it and draws it small, so\n"
        "     the silhouette only, filling its box.", NOTE_UNITS, d), encoding="utf-8")
    print("wrote res/drawable/ic_launcher_monochrome.xml, ic_notification.xml")


def write_background(colour: str) -> None:
    (RES / "values" / "ic_launcher_background.xml").write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<!-- The logo's blue field, read from assets/spektr.png by packaging/make_icon.py. -->
<resources>
    <color name="ic_launcher_background">#FF{colour[1:]}</color>
</resources>
""", encoding="utf-8")
    print(f"wrote res/values/ic_launcher_background.xml ({colour})")


def main() -> None:
    light, dark = field(LIGHT), field(DARK)
    pieces, box, size = trace()
    print(f"traced {len(pieces)} pieces, {sum(len(p) for p in pieces)} points; ink box {box}; fields {light} {dark}")
    write_svgs(pieces, size, light, dark)
    write_ico()
    write_android(load_mark(), box)
    write_vectors(pieces, box)
    write_background(light)


if __name__ == "__main__":
    main()
