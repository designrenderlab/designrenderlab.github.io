#!/usr/bin/env python3
"""
Write WebP twins of the article images, for build.py's <picture> tags.

    pip install Pillow          # once
    python3 scripts/make_webp.py

For every JPEG/PNG in assets/images/ (except favicons, logos and the OG
images, which social sites fetch as JPEG/PNG) it writes <stem>.webp next to
it, and for thumbnails (<stem>-thumb.*) also a <stem>-thumb-800.webp for the
home page and archive cards. A twin that would not be smaller than its
original is not written, so build.py serves the original there. Existing
twins newer than their original are left alone. Run it after adding images,
then run build.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

IMAGES = Path(__file__).resolve().parent.parent / "assets" / "images"
SKIP_PREFIXES = ("favicon", "apple-touch-icon", "logo", "og-", "calc-staging-cost-og")
QUALITY = 80


def save_webp(img: Image.Image, dest: Path, original_bytes: int) -> str:
    tmp = dest.with_name(dest.stem + ".tmp.webp")
    img.save(tmp, "WEBP", quality=QUALITY, method=6)
    if tmp.stat().st_size >= original_bytes:
        tmp.unlink()
        if dest.exists():
            dest.unlink()
        return "skipped (not smaller)"
    tmp.replace(dest)
    return f"{original_bytes // 1024} KB -> {dest.stat().st_size // 1024} KB"


def main() -> int:
    for src in sorted(IMAGES.iterdir()):
        if src.suffix.lower() not in (".jpg", ".jpeg", ".png") or src.name.startswith(SKIP_PREFIXES):
            continue
        if src.stem.endswith("-800"):
            continue  # an old 800px raster variant; the WebP one is made from the full image
        dest = IMAGES / f"{src.stem}.webp"
        dest800 = IMAGES / f"{src.stem}-800.webp"
        wide = False
        if not src.stem.endswith("-thumb"):
            with Image.open(src) as probe:
                wide = probe.width > 1000
        if (dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime
                and (not wide or dest800.exists())):
            continue
        with Image.open(src) as im:
            im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
            print(f"{dest.name}: {save_webp(im, dest, src.stat().st_size)}")
            if src.stem.endswith("-thumb") or wide:
                # 800px twin: card thumbnails, and article figures wider than
                # 1000px, which phones and the 720px column get via srcset.
                small = im.resize((800, round(im.height * 800 / im.width)), Image.LANCZOS)
                print(f"{dest800.name}: {save_webp(small, dest800, src.stat().st_size)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
