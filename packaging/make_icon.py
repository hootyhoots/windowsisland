"""Generate ``assets/windowsisland.ico`` matching the tray glyph.

The repository ships without a binary icon so source diffs stay
text-only. Run this once on any platform to populate it:

    python packaging/make_icon.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)
OUT = ASSETS / "windowsisland.ico"


def _draw(size: int):
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor, QImage, QPainter
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(20, 20, 22, 240))
    pad = size * 0.06
    h = size * 0.42
    p.drawRoundedRect(int(pad), int((size - h) / 2),
                      int(size - pad * 2), int(h),
                      int(h / 2), int(h / 2))
    p.setBrush(QColor(64, 200, 220, 240))
    dot_r = size * 0.07
    p.drawEllipse(int(size * 0.20 - dot_r),
                  int(size / 2 - dot_r),
                  int(dot_r * 2), int(dot_r * 2))
    p.end()
    return img


def main() -> int:
    try:
        from PyQt6.QtCore import QBuffer, QIODevice  # noqa: F401
    except ImportError:
        print("PyQt6 is required to render the icon.", file=sys.stderr)
        return 1

    images = [_draw(s) for s in (16, 32, 48, 64, 128, 256)]
    # Qt can write multi-resolution .ico files when given a list of QImages.
    from PyQt6.QtGui import QImageWriter
    writer = QImageWriter(str(OUT), b"ico")
    if not writer.canWrite():
        # Fallback: write the largest size as a single-resolution PNG-style ICO.
        if not images[-1].save(str(OUT), "ICO"):
            print(f"Could not write {OUT}", file=sys.stderr)
            return 1
    else:
        for i, img in enumerate(images):
            if i > 0:
                writer.write(img)
            else:
                writer.write(img)
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
