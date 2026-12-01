from __future__ import annotations

import argparse
import json
from pathlib import Path

from pypdf import PdfReader


def dereference(value):
    return value.get_object() if hasattr(value, "get_object") else value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    reader = PdfReader(str(args.pdf))
    fonts: dict[tuple[str, str], bool] = {}
    broken_links: list[dict[str, str | int]] = []
    link_count = 0
    for page_number, page in enumerate(reader.pages, 1):
        resources = dereference(page.get("/Resources", {}))
        page_fonts = dereference(resources.get("/Font", {})) if resources else {}
        for key, reference in (page_fonts or {}).items():
            font = dereference(reference)
            name = str(font.get("/BaseFont", key))
            subtype = str(font.get("/Subtype", ""))
            descendants = [dereference(item) for item in font.get("/DescendantFonts", [])]
            # Type 3 fonts carry their glyph programs directly in /CharProcs;
            # they do not use a separate /FontFile stream.
            embedded = subtype == "/Type3" and font.get("/CharProcs") is not None
            for candidate in [font, *descendants]:
                descriptor = dereference(candidate.get("/FontDescriptor"))
                if descriptor and any(descriptor.get(item) is not None for item in ("/FontFile", "/FontFile2", "/FontFile3")):
                    embedded = True
            fonts[(name, subtype)] = fonts.get((name, subtype), True) and embedded
        for annotation in page.get("/Annots", []) or []:
            item = dereference(annotation)
            if str(item.get("/Subtype")) == "/Link":
                link_count += 1
                if item.get("/Dest") is None and item.get("/A") is None:
                    broken_links.append({"page": page_number, "object": str(annotation)})
    report = {
        "metadata": {key: str(value) for key, value in (reader.metadata or {}).items()},
        "fonts": [
            {"name": name, "subtype": subtype, "embedded": embedded}
            for (name, subtype), embedded in sorted(fonts.items())
        ],
        "all_fonts_embedded": bool(fonts) and all(fonts.values()),
        "link_annotations": link_count,
        "broken_link_annotations": broken_links,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["all_fonts_embedded"] or broken_links:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
