from __future__ import annotations

import argparse
import collections
import json
import statistics
import sys
from pathlib import Path

import pdfplumber


def quantize(value: float, digits: int = 1) -> float:
    return round(float(value), digits)


def analyze_page(page: object, page_number: int) -> dict[str, object]:
    chars = [char for char in page.chars if str(char.get("text", "")).strip()]
    font_size_counts: collections.Counter[tuple[str, float]] = collections.Counter()
    for char in chars:
        font_size_counts[(str(char.get("fontname", "")), quantize(char.get("size", 0)))] += 1
    dominant = [
        {"font": font, "size": size, "chars": count}
        for (font, size), count in font_size_counts.most_common(8)
    ]
    words = page.extract_words(keep_blank_chars=False, use_text_flow=True)
    x0 = min((float(word["x0"]) for word in words), default=0)
    x1 = max((float(word["x1"]) for word in words), default=0)
    top = min((float(word["top"]) for word in words), default=0)
    bottom = max((float(word["bottom"]) for word in words), default=0)
    sizes = [float(char.get("size", 0)) for char in chars]
    return {
        "page": page_number,
        "width": quantize(page.width),
        "height": quantize(page.height),
        "word_bbox": [quantize(x0), quantize(top), quantize(x1), quantize(bottom)],
        "approx_margins": {
            "left": quantize(x0),
            "right": quantize(page.width - x1),
            "top": quantize(top),
            "bottom": quantize(page.height - bottom),
        },
        "median_char_size": quantize(statistics.median(sizes)) if sizes else None,
        "dominant_fonts": dominant,
        "text_preview": (page.extract_text() or "")[:400].replace("\n", " / "),
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--pages", required=True, help="Comma-separated one-based page numbers")
    args = parser.parse_args()
    page_numbers = [int(value) for value in args.pages.split(",")]
    with pdfplumber.open(args.pdf) as pdf:
        report = {
            "path": str(args.pdf),
            "pages": [analyze_page(pdf.pages[number - 1], number) for number in page_numbers],
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
