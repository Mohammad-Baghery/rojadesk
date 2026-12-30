#!/usr/bin/env python3
"""Regenerate the Windows app icons from branding/icon.png (square, 512 px or more).

    pip install pillow
    python branding/make_icons.py
"""

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "branding" / "icon.png"
ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]


def main():
    icon = Image.open(SOURCE).convert("RGBA")
    if icon.width != icon.height or icon.width < 512:
        print(f"error: {SOURCE} must be square and at least 512 px, got {icon.size}")
        return 1

    def png(relative, size):
        icon.resize((size, size), Image.LANCZOS).save(ROOT / relative, optimize=True)

    def ico(relative, sizes, **options):
        images = [icon.resize((n, n), Image.LANCZOS) for n in sizes]
        images[-1].save(
            ROOT / relative,
            format="ICO",
            sizes=[(n, n) for n in sizes],
            append_images=images[:-1],
            **options,
        )

    ico("res/icon.ico", ICO_SIZES)
    ico("flutter/windows/runner/resources/app_icon.ico", ICO_SIZES)
    ico("res/tray-icon.ico", [32], bitmap_format="bmp")
    png("res/icon.png", 1024)
    # Window, tray and title bar icon at run time; without it the upstream icon.svg shows.
    png("flutter/assets/icon.png", 256)
    return 0


if __name__ == "__main__":
    sys.exit(main())
