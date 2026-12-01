from __future__ import annotations

import argparse
import json
import locale
import re
from collections import defaultdict
from pathlib import Path

from pypdf import PdfReader


WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    return WHITESPACE.sub("", text).replace("\u00ad", "")


def flatten_outline(reader: PdfReader) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []

    def walk(items, depth: int = 0) -> None:
        for item in items:
            if isinstance(item, list):
                walk(item, depth + 1)
                continue
            rows.append(
                {
                    "title": getattr(item, "title", str(item)),
                    "level": depth,
                    "physical_page": reader.get_destination_page_number(item) + 1,
                }
            )

    walk(reader.outline)
    return rows


def section_maps(
    outline_rows: list[dict[str, object]], page_count: int
) -> tuple[list[dict[str, int]], dict[int, int]]:
    starts = sorted(
        {int(row["physical_page"]) for row in outline_rows if int(row["level"]) == 0}
    )
    if not starts:
        raise ValueError("PDF has no top-level outline entries")
    sections: list[dict[str, int]] = []
    logical_by_physical: dict[int, int] = {}
    logical_start = 1
    for index, physical_start in enumerate(starts):
        if index:
            previous = sections[-1]
            previous_end = previous["logical_start"] + physical_start - previous["physical_start"] - 1
            candidate = previous_end + 1
            logical_start = candidate if candidate % 2 == 1 else candidate + 1
        physical_end = starts[index + 1] - 1 if index + 1 < len(starts) else page_count
        section = {
            "physical_start": physical_start,
            "physical_end": physical_end,
            "logical_start": logical_start,
        }
        sections.append(section)
        for physical in range(physical_start, physical_end + 1):
            logical_by_physical[physical] = logical_start + physical - physical_start
    return sections, logical_by_physical


def chapter_ranges(
    toc_entries: list[dict[str, object]],
    outline_rows: list[dict[str, object]],
    page_count: int,
) -> dict[str, tuple[int, int]]:
    top_outline = [row for row in outline_rows if int(row["level"]) == 0]
    top_toc = [row for row in toc_entries if int(row["level"]) == 0 and row.get("chapter") != "index"]
    if len(top_toc) > len(top_outline):
        raise ValueError("More chapter entries than top-level PDF outline entries")
    ranges: dict[str, tuple[int, int]] = {}
    for index, toc in enumerate(top_toc):
        start = int(top_outline[index]["physical_page"])
        end = (
            int(top_outline[index + 1]["physical_page"]) - 1
            if index + 1 < len(top_outline)
            else page_count
        )
        ranges[str(toc["chapter"])] = (start, end)
    return ranges


def locate_snippet(snippet: str, page_text: list[str], start: int, end: int) -> int | None:
    value = normalize(snippet)
    for length in (80, 60, 45, 32, 24, 18, 12, 8, 6):
        if len(value) < length:
            continue
        needle = value[:length]
        for physical in range(start, end + 1):
            if needle in page_text[physical - 1]:
                return physical
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Build deterministic static TOC and Chinese index maps")
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--build-report", required=True, type=Path)
    parser.add_argument("--toc-output", required=True, type=Path)
    parser.add_argument("--index-output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()

    reader = PdfReader(args.pdf)
    build = json.loads(args.build_report.read_text(encoding="utf-8"))
    outline_rows = flatten_outline(reader)
    sections, logical_by_physical = section_maps(outline_rows, len(reader.pages))
    report_toc = [
        row for row in build["toc_entries"] if str(row.get("chapter")) != "index"
    ]
    outline_content = [row for row in outline_rows if row["title"] != "索引"]
    if len(report_toc) != len(outline_content):
        raise ValueError(
            f"TOC/outline count mismatch: report={len(report_toc)} outline={len(outline_content)}"
        )

    toc_map: list[dict[str, object]] = []
    title_mismatches: list[dict[str, str]] = []
    for expected, actual in zip(report_toc, outline_content):
        if normalize(str(expected["title"])) != normalize(str(actual["title"])):
            title_mismatches.append(
                {"expected": str(expected["title"]), "actual": str(actual["title"])}
            )
        physical = int(actual["physical_page"])
        toc_map.append(
            {
                "title": expected["title"],
                "level": expected["level"],
                "chapter": expected["chapter"],
                "bookmark": expected["bookmark"],
                "page": logical_by_physical[physical],
            }
        )

    index_outline = next((row for row in outline_rows if row["title"] == "索引"), None)
    if index_outline is not None:
        physical = int(index_outline["physical_page"])
        toc_map.append(
            {
                "title": "索引",
                "level": 0,
                "chapter": "index",
                "bookmark": "toc_index",
                "page": logical_by_physical[physical],
            }
        )

    page_text = [normalize(page.extract_text() or "") for page in reader.pages]
    ranges = chapter_ranges(report_toc, outline_rows, len(reader.pages))
    by_term_page: dict[tuple[str, str, int], dict[str, object]] = {}
    unmapped: list[dict[str, object]] = []
    for occurrence in build["index_occurrences"]:
        chapter = str(occurrence["chapter"])
        start, end = ranges[chapter]
        physical = locate_snippet(str(occurrence["snippet"]), page_text, start, end)
        if physical is None:
            unmapped.append(occurrence)
            continue
        logical = logical_by_physical[physical]
        key = (str(occurrence["term_id"]), str(occurrence["label"]), logical)
        by_term_page.setdefault(
            key,
            {
                "page": logical,
                "physical_page": physical,
                "bookmark": occurrence["bookmark"],
            },
        )

    grouped: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    for (term_id, label, _), page in by_term_page.items():
        grouped[(term_id, label)].append(page)

    locale.setlocale(locale.LC_COLLATE, "Chinese_China.936")
    index_map = [
        {
            "term_id": term_id,
            "label": label,
            "pages": sorted(pages, key=lambda item: int(item["page"])),
        }
        for (term_id, label), pages in grouped.items()
    ]
    index_map.sort(key=lambda item: locale.strxfrm(str(item["label"])))

    for path, data in ((args.toc_output, toc_map), (args.index_output, index_map)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {
        "pdf_pages": len(reader.pages),
        "outline_entries": len(outline_rows),
        "toc_entries": len(toc_map),
        "title_mismatches": title_mismatches,
        "sections": sections,
        "index_entries": len(index_map),
        "index_page_links": sum(len(entry["pages"]) for entry in index_map),
        "unmapped_occurrences": len(unmapped),
        "unmapped_samples": unmapped[:20],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if title_mismatches or unmapped:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
