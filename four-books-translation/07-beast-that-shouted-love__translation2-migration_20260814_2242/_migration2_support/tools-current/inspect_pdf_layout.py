from __future__ import annotations

import argparse
import json
from pathlib import Path

import pdfplumber


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect PDF lines, spans, and character geometry.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--pages", required=True, help="Comma-separated one-based pages or ranges")
    parser.add_argument("--chars", action="store_true", help="Include raw character geometry")
    args = parser.parse_args()

    pages: list[int] = []
    for item in args.pages.split(","):
        item = item.strip()
        if "-" in item:
            start, end = (int(value) for value in item.split("-", 1))
            pages.extend(range(start, end + 1))
        elif item:
            pages.append(int(item))

    with pdfplumber.open(args.pdf) as document:
        for page_number in pages:
            page = document.pages[page_number - 1]
            print(f"===== PDF PAGE {page_number} =====")
            words = page.extract_words(
                use_text_flow=True,
                keep_blank_chars=False,
                extra_attrs=["fontname", "size"],
            )
            for word_index, word in enumerate(words):
                record = {
                    "word": word_index,
                    "text": word["text"],
                    "size": round(float(word.get("size", 0)), 2),
                    "font": word.get("fontname"),
                    "bbox": [round(float(word[key]), 1) for key in ("x0", "top", "x1", "bottom")],
                }
                print(json.dumps(record, ensure_ascii=False))
            if args.chars:
                for char_index, char in enumerate(page.chars):
                    print(json.dumps({
                        "char": char_index,
                        "text": char.get("text", ""),
                        "size": round(float(char.get("size", 0)), 2),
                        "font": char.get("fontname"),
                        "bbox": [round(float(char[key]), 1) for key in ("x0", "top", "x1", "bottom")],
                    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
