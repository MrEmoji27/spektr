"""Generate every icon in the project from the one logo in ``assets/spektr.png``."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ModuleNotFoundError:
    sys.exit("this script needs Pillow:  pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "assets" / "spektr.png"
ICO = Path(__file__).with_name("spektr.ico")
RES = ROOT / "android" / "app" / "src" / "main" / "res"

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]

BG = (0, 0, 0, 255)

DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}

CANVAS_UNITS = 108
MARK_UNITS = 54


def load_mark() -> Image.Image:
    """The logo cropped to its ink, with the black field turned to alpha."""
    src = Image.open(SOURCE).convert("RGB")
    lum = src.convert("L")
    mark = src.copy()
    mark.putalpha(lum)
    box = lum.point(lambda v: 255 if v > 8 else 0).getbbox()
    if box is None:
        sys.exit(f"{SOURCE} looks empty — nothing above the noise floor to crop")
    return mark.crop(box)


def on_canvas(mark: Image.Image, canvas: int, mark_w: int) -> Image.Image:
    """The mark centred on a transparent square of ``canvas`` pixels."""
    w, h = mark.size
    scaled = mark.resize((mark_w, max(1, round(h * mark_w / w))), Image.LANCZOS)
    out = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    out.alpha_composite(
        scaled, ((canvas - scaled.width) // 2, (canvas - scaled.height) // 2)
    )
    return out


def write_ico(mark: Image.Image) -> None:
    size = 512
    tile = on_canvas(mark, size, round(size * 0.78))
    plate = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=size // 8, fill=BG
    )
    plate.alpha_composite(tile)
    plate.save(ICO, sizes=[(s, s) for s in ICO_SIZES])
    print(f"wrote {ICO.relative_to(ROOT)}  ({', '.join(f'{s}x{s}' for s in ICO_SIZES)})")


def write_android(mark: Image.Image) -> None:
    for bucket, factor in DENSITIES.items():
        canvas = round(CANVAS_UNITS * factor)
        fg = on_canvas(mark, canvas, round(MARK_UNITS * factor))
        out = RES / f"mipmap-{bucket}"
        out.mkdir(parents=True, exist_ok=True)
        fg.save(out / "ic_launcher_foreground.png")

        legacy_px = round(48 * factor)
        legacy = Image.new("RGBA", (legacy_px, legacy_px), BG)
        legacy.alpha_composite(on_canvas(mark, legacy_px, round(legacy_px * 0.82)))
        legacy.save(out / "ic_launcher.png")
        print(f"wrote {out.relative_to(ROOT)}/  ({canvas}px adaptive, {legacy_px}px legacy)")


def main() -> None:
    mark = load_mark()
    print(f"read {SOURCE.relative_to(ROOT)} — mark is {mark.width}x{mark.height}")
    write_ico(mark)
    write_android(mark)


if __name__ == "__main__":
    main()
