from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from pypdf import PdfReader


def flatten_outline(reader: PdfReader, limit: int) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []

    def walk(items: list[object], depth: int = 0) -> None:
        for item in items:
            if len(rows) >= limit:
                return
            if isinstance(item, list):
                walk(item, depth + 1)
                continue
            try:
                page = reader.get_destination_page_number(item) + 1
            except Exception:
                page = None
            rows.append(
                {
                    "depth": depth,
                    "page": page,
                    "title": getattr(item, "title", str(item)),
                }
            )

    try:
        walk(reader.outline)
    except Exception as exc:
        rows.append({"depth": 0, "page": None, "title": f"OUTLINE_ERROR: {exc!r}"})
    return rows


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", nargs="+", type=Path)
    parser.add_argument("--outline-limit", type=int, default=100)
    parser.add_argument("--outline-match")
    args = parser.parse_args()

    report: list[dict[str, object]] = []
    for path in args.pdf:
        reader = PdfReader(path)
        first_page = reader.pages[0]
        outline = flatten_outline(reader, args.outline_limit)
        if args.outline_match:
            matcher = re.compile(args.outline_match)
            outline = [row for row in outline if matcher.search(str(row["title"]))]
        report.append(
            {
                "path": str(path),
                "pages": len(reader.pages),
                "mediabox_points": [
                    float(first_page.mediabox.width),
                    float(first_page.mediabox.height),
                ],
                "outline": outline,
            }
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
