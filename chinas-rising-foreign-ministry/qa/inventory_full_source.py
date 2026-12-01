from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from lxml import etree


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = {"w": W, "r": R}
NUMBER_WORDS = {
    "ONE",
    "TWO",
    "THREE",
    "FOUR",
    "FIVE",
    "SIX",
    "SEVEN",
    "EIGHT",
    "NINE",
    "TEN",
    "ELEVEN",
    "TWELVE",
}

SECTION_BOUNDS = [
    ("front", 0, 261),
    ("introduction", 261, 346),
    ("chapter-1", 346, 531),
    ("chapter-2", 531, 715),
    ("chapter-3", 715, 940),
    ("chapter-4", 940, 1095),
    ("chapter-5", 1095, 1235),
    ("conclusion", 1235, 1405),
    ("appendix-a", 1405, 1568),
    ("appendix-b", 1568, 1707),
    ("notes", 1707, 1978),
    ("references", 1978, 2786),
    ("index", 2786, 3131),
]


def paragraph_text(paragraph: etree._Element) -> str:
    return " ".join("".join(paragraph.xpath(".//w:t/text()", namespaces=NS)).split())


def features(paragraph: etree._Element) -> dict[str, object]:
    sizes = [
        int(value)
        for value in paragraph.xpath(".//w:rPr/w:sz/@w:val", namespaces=NS)
        if value.isdigit()
    ]
    runs = paragraph.xpath(".//w:r[w:t]", namespaces=NS)
    styles = paragraph.xpath("./w:pPr/w:pStyle/@w:val", namespaces=NS)
    before = paragraph.xpath("./w:pPr/w:spacing/@w:before", namespaces=NS)
    return {
        "max_half_points": max(sizes) if sizes else 0,
        "all_bold": bool(runs) and all(run.xpath("./w:rPr/w:b", namespaces=NS) for run in runs),
        "style": styles[0] if styles else None,
        "space_before_twips": int(before[0]) if before and before[0].isdigit() else 0,
        "has_section_break": bool(paragraph.xpath("./w:pPr/w:sectPr", namespaces=NS)),
        "has_page_break": bool(paragraph.xpath(".//w:br[@w:type='page']", namespaces=NS)),
    }


def marker_kind(text: str, f: dict[str, object]) -> str | None:
    compact = re.sub(r"[^A-Z0-9]", "", text.upper())
    if compact in NUMBER_WORDS or re.fullmatch(r"CHAPTER(?:\d+|ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE)", compact):
        return "chapter_marker"
    lowered = text.casefold()
    if lowered in {"conclusion", "introduction", "preface", "acknowledgements", "acknowledgments"}:
        return "major_marker"
    if lowered in {"notes", "references", "bibliography", "index"}:
        return "apparatus_marker"
    if len(text) <= 180 and (
        bool(f["all_bold"])
        or int(f["max_half_points"]) >= 22
        or (int(f["max_half_points"]) >= 20 and int(f["space_before_twips"]) >= 200)
    ):
        return "heading_candidate"
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--json", required=True, type=Path)
    args = parser.parse_args()

    with ZipFile(args.source) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
        rel_root = etree.fromstring(archive.read("word/_rels/document.xml.rels"))
        relationships = {
            rel.get("Id"): rel.get("Target")
            for rel in rel_root.findall(f"{{{PKG_REL}}}Relationship")
        }
    paragraphs = root.xpath("//w:body/w:p", namespaces=NS)

    body = root.find(".//w:body", namespaces=NS)
    tables: list[dict[str, object]] = []
    paragraph_cursor = 0
    if body is not None:
        for body_index, child in enumerate(body):
            if child.tag == f"{{{W}}}p":
                paragraph_cursor += 1
                continue
            if child.tag != f"{{{W}}}tbl":
                continue
            rows = []
            for table_row in child.xpath("./w:tr", namespaces=NS):
                row = []
                for cell in table_row.xpath("./w:tc", namespaces=NS):
                    cell_text = " ".join(
                        paragraph_text(paragraph)
                        for paragraph in cell.xpath("./w:p", namespaces=NS)
                        if paragraph_text(paragraph)
                    )
                    row.append(cell_text)
                rows.append(row)
            tables.append(
                {
                    "table": len(tables) + 1,
                    "body_index": body_index,
                    "paragraph_before": paragraph_cursor - 1,
                    "rows": len(rows),
                    "columns_max": max((len(row) for row in rows), default=0),
                    "cells": rows,
                }
            )

    nonempty: list[dict[str, object]] = []
    markers: list[dict[str, object]] = []
    image_blocks: list[dict[str, object]] = []
    for index, paragraph in enumerate(paragraphs):
        text = paragraph_text(paragraph)
        image_ids = paragraph.xpath(".//*[local-name()='blip']/@r:embed", namespaces=NS)
        images = [relationships.get(image_id, image_id) for image_id in image_ids]
        if images:
            image_blocks.append({"paragraph": index, "text": text, "images": images})
        if not text:
            continue
        f = features(paragraph)
        row = {
            "paragraph": index,
            "text": text,
            "images": images,
            **f,
        }
        nonempty.append(row)
        kind = marker_kind(text, f)
        if kind:
            markers.append({"kind": kind, **row})

    section_stats = []
    for name, start, end in SECTION_BOUNDS:
        section_rows = [row for row in nonempty if start <= int(row["paragraph"]) < end]
        text = " ".join(str(row["text"]) for row in section_rows)
        section_stats.append(
            {
                "section": name,
                "paragraph_start": start,
                "paragraph_end_exclusive": end,
                "nonempty_paragraphs": len(section_rows),
                "word_like_tokens": len(re.findall(r"\b[\w’'-]+\b", text)),
            }
        )

    report = {
        "source": str(args.source.resolve()),
        "paragraph_count": len(paragraphs),
        "nonempty_paragraph_count": len(nonempty),
        "tables": tables,
        "image_blocks": image_blocks,
        "marker_counts": dict(Counter(row["kind"] for row in markers)),
        "section_stats": section_stats,
        "markers": markers,
        "nonempty_paragraphs": nonempty,
    }
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in report if key != "nonempty_paragraphs"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
