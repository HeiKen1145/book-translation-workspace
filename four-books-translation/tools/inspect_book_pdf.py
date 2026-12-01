from __future__ import annotations

import argparse
import json
from pathlib import Path

from pypdf import PdfReader


def annotation_count(page) -> int:
    annotations = page.get("/Annots")
    if annotations is None:
        return 0
    if hasattr(annotations, "get_object"):
        annotations = annotations.get_object()
    return len(annotations)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--head", type=int, default=10)
    parser.add_argument("--tail", type=int, default=8)
    args = parser.parse_args()

    reader = PdfReader(args.pdf)
    page_text = [page.extract_text() or "" for page in reader.pages]
    report = {
        "pages": len(reader.pages),
        "outline_top_level": len(reader.outline),
        "annotations": sum(annotation_count(page) for page in reader.pages),
        "searchable_pages": sum(bool(text.strip()) for text in page_text),
        "text_chars": sum(len(text) for text in page_text),
        "page_sizes": sorted(
            {
                (round(float(page.mediabox.width), 3), round(float(page.mediabox.height), 3))
                for page in reader.pages
            }
        ),
        "page_labels": reader.page_labels,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))

    def walk_outline(items, depth: int = 0) -> None:
        for item in items:
            if isinstance(item, list):
                walk_outline(item, depth + 1)
                continue
            title = getattr(item, "title", str(item))
            try:
                page_number = reader.get_destination_page_number(item) + 1
            except Exception:
                page_number = None
            print(f"OUTLINE\t{depth}\t{page_number}\t{title}")

    walk_outline(reader.outline)
    indexes = list(range(min(args.head, len(reader.pages))))
    indexes.extend(range(max(len(reader.pages) - args.tail, len(indexes)), len(reader.pages)))
    for index in indexes:
        print(f"\n--- PAGE {index + 1} ---\n{page_text[index][:5000]}")


if __name__ == "__main__":
    main()
