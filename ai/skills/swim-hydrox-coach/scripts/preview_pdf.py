#!/usr/bin/env python3
"""Rasterize a PDF so its pages can be looked at, and report page count and size.

Usage: uvx --with pymupdf python -I preview_pdf.py PDF OUT_DIR [--dpi 110]
Writes OUT_DIR/page-NN.png and prints JSON: pages, page size in mm, files.
"""
import json
import os
import sys

import pymupdf


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    pdf, out = argv[1], argv[2]
    dpi = int(argv[argv.index("--dpi") + 1]) if "--dpi" in argv else 110
    os.makedirs(out, exist_ok=True)
    doc = pymupdf.open(pdf)
    files = []
    for i, page in enumerate(doc, start=1):
        path = os.path.join(out, f"page-{i:02d}.png")
        page.get_pixmap(dpi=dpi).save(path)
        files.append(path)
    w, h = doc[0].rect.width, doc[0].rect.height
    print(json.dumps({"pages": doc.page_count,
                      "page_mm": [round(w / 72 * 25.4), round(h / 72 * 25.4)],
                      "files": files}, indent=2))


if __name__ == "__main__":
    main(sys.argv)
