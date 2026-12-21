"""dist/spektr/ (the folder build) as dist/spektr-windows.zip, what the one-line install downloads."""

import zipfile
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"


def pack(folder: Path, target: Path) -> int:
    """Zip the inside of `folder`, so spektr.exe sits at the top; returns the file count."""
    files = sorted(f for f in folder.rglob("*") if f.is_file())
    if folder / "spektr.exe" not in files:
        raise SystemExit(f"no folder build in {folder}: build with SPEKTR_ONEDIR=1 first")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for f in files:
            out.write(f, f.relative_to(folder).as_posix())
    return len(files)


if __name__ == "__main__":
    out = DIST / "spektr-windows.zip"
    n = pack(DIST / "spektr", out)
    print(f"{out.name}: {n} files, {out.stat().st_size / 2**20:.1f} MB")
