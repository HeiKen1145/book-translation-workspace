from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

from lxml import etree


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = {"w": W, "r": R}


@dataclass(frozen=True)
class Part:
    key: str
    chapter: str
    start: int
    end: int
    prefix: str


PARTS = [
    Part("front", "front", 0, 261, "front"),
    Part("introduction", "introduction", 261, 346, "intro"),
    Part("chapter-1", "1", 346, 531, "ch01"),
    Part("chapter-2", "2", 531, 715, "ch02"),
    Part("chapter-3", "3", 715, 940, "ch03"),
    Part("chapter-4", "4", 940, 1095, "ch04"),
    Part("chapter-5", "5", 1095, 1235, "ch05"),
    Part("conclusion", "conclusion", 1235, 1405, "concl"),
    Part("appendix-a", "appendix-a", 1405, 1568, "appa"),
    Part("appendix-b", "appendix-b", 1568, 1707, "appb"),
    Part("references", "references", 1978, 2786, "refs"),
    Part("index", "index", 2786, 3131, "index"),
]

NOTE_PARTS = [
    ("introduction", "introduction", "intro", 1722, 1731),
    ("chapter-1", "1", "ch01", 1731, 1757),
    ("chapter-2", "2", "ch02", 1757, 1804),
    ("chapter-3", "3", "ch03", 1804, 1858),
    ("chapter-4", "4", "ch04", 1858, 1904),
    ("chapter-5", "5", "ch05", 1904, 1916),
    ("conclusion", "conclusion", "concl", 1916, 1978),
]

CONTENT_IMAGE_PARAGRAPHS = {603, 804, 1290, 1293, 1304, 1307, 1313, 1317}
SUPERSCRIPT_MAP = str.maketrans("0123456789+-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")
PART_TITLE_PARAGRAPHS = {
    "introduction": {261, 264, 265},
    "chapter-2": {531, 534},
    "chapter-3": {715, 718},
    "chapter-4": {940, 943},
    "chapter-5": {1095, 1098},
    "conclusion": {1235, 1238},
    "appendix-a": {1405, 1408, 1409},
    "appendix-b": {1568, 1571},
}


def paragraph_text(paragraph: etree._Element) -> str:
    return " ".join("".join(paragraph.xpath(".//w:t/text()", namespaces=NS)).split())


def paragraph_text_with_superscripts(paragraph: etree._Element) -> str:
    parts: list[str] = []
    for run in paragraph.xpath(".//w:r", namespaces=NS):
        text = "".join(run.xpath(".//w:t/text()", namespaces=NS))
        if not text:
            continue
        superscript = run.xpath("./w:rPr/w:vertAlign/@w:val", namespaces=NS)
        position = run.xpath("./w:rPr/w:position/@w:val", namespaces=NS)
        sizes = [
            int(value)
            for value in run.xpath("./w:rPr/w:sz/@w:val", namespaces=NS)
            if value.isdigit()
        ]
        raised = bool(superscript and superscript[0] == "superscript") or bool(
            position and position[0].lstrip("-").isdigit() and int(position[0]) > 0
        )
        if raised and sizes and max(sizes) <= 14 and re.fullmatch(r"[0-9+\-=()]+", text):
            text = text.translate(SUPERSCRIPT_MAP)
        parts.append(text)
    return " ".join("".join(parts).split())


def paragraph_features(paragraph: etree._Element) -> dict[str, int | bool | str | None]:
    sizes = [
        int(value)
        for value in paragraph.xpath(".//w:rPr/w:sz/@w:val", namespaces=NS)
        if value.isdigit()
    ]
    runs = paragraph.xpath(".//w:r[w:t]", namespaces=NS)
    styles = paragraph.xpath("./w:pPr/w:pStyle/@w:val", namespaces=NS)
    before = paragraph.xpath("./w:pPr/w:spacing/@w:before", namespaces=NS)
    left = paragraph.xpath("./w:pPr/w:ind/@w:left", namespaces=NS)
    right = paragraph.xpath("./w:pPr/w:ind/@w:right", namespaces=NS)
    return {
        "max_size": max(sizes) if sizes else 0,
        "bold": bool(runs) and all(run.xpath("./w:rPr/w:b", namespaces=NS) for run in runs),
        "style": styles[0] if styles else None,
        "before": int(before[0]) if before and before[0].isdigit() else 0,
        "left": int(left[0]) if left and left[0].lstrip("-").isdigit() else 0,
        "right": int(right[0]) if right and right[0].lstrip("-").isdigit() else 0,
    }


def page_from_running_head(text: str) -> str | None:
    normalized = text.strip()
    patterns = [
        r"^(?:\d+\s+)?(?:Chapter\s+(?:One|Two|Three|Four|Five)|Introduction|Conclusion|Appendix\s+[AB]|Notes(?:\s+to\s+Chapter\s+\d+)?|References|Index)\s*([0-9IOl]{1,4})$",
        r"^([0-9IOl]{1,4})\s+(?:Chapter\s+(?:One|Two|Three|Four|Five)|Introduction|Conclusion|Notes(?:\s+to\s+Chapter\s+\d+)?|References|Index|Appendix\s+[AB])$",
        r"^(?:Chinese Foreign Policy|Diplomacy.s Ascendancy|The Field of Diplomacy in China|Institutional Habitus|China.s Twitter Diplomacy|Representations of Assertiveness).*?([0-9IOl]{1,4})$",
    ]
    for pattern in patterns:
        match = re.match(pattern, normalized, flags=re.I)
        if match:
            return match.group(1).translate(str.maketrans({"I": "1", "O": "0", "l": "1"}))
    return None


def looks_like_running_head(text: str) -> bool:
    return page_from_running_head(text) is not None


def looks_like_heading(text: str, features: dict[str, int | bool | str | None]) -> bool:
    if len(text) > 150 or text.endswith((".", "?", "!", ";", ":")):
        return False
    if bool(features["bold"]):
        return True
    if int(features["max_size"]) >= 22:
        return True
    if int(features["max_size"]) >= 20 and int(features["before"]) >= 200:
        words = re.findall(r"[A-Za-z][A-Za-z’'-]*", text)
        if words and sum(1 for word in words if word[0].isupper()) >= max(1, len(words) - 2):
            return True
    return False


def classify(part: Part, paragraph_index: int, text: str, features: dict[str, int | bool | str | None]) -> tuple[str, str]:
    if text == "This page intentionally left blank":
        return "page_number", "excluded"
    if looks_like_running_head(text) or re.fullmatch(r"[0-9IOl]{1,4}", text):
        return "running_head", "excluded"
    if paragraph_index in PART_TITLE_PARAGRAPHS.get(part.key, set()):
        return "chapter_title", "untranslated"
    if paragraph_index == 804:
        return "caption", "retain_source"
    if part.key == "front":
        if text in {"Contents", "Acknowledgments", "List of Abbreviations"}:
            return "heading", "untranslated"
        return "front_matter", "untranslated"
    if part.key == "references":
        if text == "References":
            return "heading", "untranslated"
        return "bibliography", "retain_source"
    if part.key == "index":
        if text == "Index":
            return "heading", "untranslated"
        return "index_entry", "retain_source"
    if re.match(r"^(Figure|Table)\s+\d+\s*[.:]", text, flags=re.I):
        return "caption", "untranslated"
    if looks_like_heading(text, features):
        return "heading", "untranslated"
    if int(features["left"]) >= 360 and len(text) >= 60:
        return "quotation", "untranslated"
    return "paragraph", "untranslated"


def source_images(paragraph: etree._Element, relationships: dict[str, str]) -> list[str]:
    ids = paragraph.xpath(".//*[local-name()='blip']/@r:embed", namespaces=NS)
    return [relationships.get(image_id, image_id) for image_id in ids]


def make_row(
    *,
    segment_id: str,
    chapter: str,
    kind: str,
    status: str,
    source_name: str,
    paragraph: int | None,
    page: str | None,
    source_text: str,
    normalized_text: str | None = None,
    assets: list[str] | None = None,
    extra_locator: dict[str, object] | None = None,
) -> dict[str, object]:
    locator: dict[str, object] = {"file": source_name}
    if paragraph is not None:
        locator["paragraph"] = paragraph
    if page:
        locator["page"] = page
    if extra_locator:
        locator.update(extra_locator)
    row: dict[str, object] = {
        "id": segment_id,
        "chapter": chapter,
        "kind": kind,
        "source_locator": locator,
        "source_text": source_text,
        "normalized_text": source_text if normalized_text is None else normalized_text,
        "target_text": source_text if status == "retain_source" else "",
        "status": status,
        "term_refs": [],
        "notes": [],
    }
    if assets:
        row["assets"] = assets
    return row


def add_continuations(rows: list[dict[str, object]]) -> None:
    candidates = [
        row
        for row in rows
        if row["status"] not in {"excluded", "retain_source"}
        and row["kind"] in {"paragraph", "quotation", "endnote"}
        and row.get("source_text")
    ]
    for left, right in zip(candidates, candidates[1:]):
        if left["chapter"] != right["chapter"] or left["kind"] != right["kind"]:
            continue
        left_text = str(left["source_text"]).rstrip()
        right_text = str(right["source_text"]).lstrip()
        left_paragraph = int(left["source_locator"].get("paragraph", -100))
        right_paragraph = int(right["source_locator"].get("paragraph", -100))
        crossed_gap = right_paragraph - left_paragraph > 1
        likely = bool(
            right_text
            and right_text[0].islower()
            and (
                left_text.endswith("-")
                or left_text[-1:] not in ".!?;:’”\"')]}"
                or crossed_gap
            )
        )
        if likely:
            left["continues_in"] = right["id"]
            right["continues_from"] = left["id"]


def extract_part(
    part: Part,
    paragraphs: list[etree._Element],
    relationships: dict[str, str],
    source_name: str,
    tables: list[dict[str, object]],
) -> list[dict[str, object]]:
    rows_with_order: list[tuple[tuple[int, int, int, int], dict[str, object]]] = []
    current_page: str | None = None
    counter = 1
    for index in range(part.start, part.end):
        paragraph = paragraphs[index]
        text = paragraph_text(paragraph)
        normalized_text = paragraph_text_with_superscripts(paragraph)
        images = source_images(paragraph, relationships)
        page = page_from_running_head(text) if text else None
        if page:
            current_page = page
        if not text:
            if index in CONTENT_IMAGE_PARAGRAPHS and images:
                row = make_row(
                    segment_id=f"{part.prefix}-asset-{counter:04d}",
                    chapter=part.chapter,
                    kind="caption",
                    status="retain_source",
                    source_name=source_name,
                    paragraph=index,
                    page=current_page,
                    source_text="[Source figure]",
                    normalized_text="[Source figure]",
                    assets=images,
                )
                rows_with_order.append(((index, 0, 0, 0), row))
                counter += 1
            continue
        features = paragraph_features(paragraph)
        kind, status = classify(part, index, text, features)
        if index == 804:
            content_assets = [f"media/image{number}.png" for number in range(9, 16)]
        else:
            content_assets = images if index in CONTENT_IMAGE_PARAGRAPHS else []
        row = make_row(
            segment_id=f"{part.prefix}-s{counter:04d}",
            chapter=part.chapter,
            kind=kind,
            status=status,
            source_name=source_name,
            paragraph=index,
            page=current_page,
            source_text=text,
            normalized_text=normalized_text,
            assets=content_assets,
        )
        rows_with_order.append(((index, 0, 0, 0), row))
        counter += 1

    for table in tables:
        paragraph_before = int(table["paragraph_before"])
        if not (part.start - 1 <= paragraph_before < part.end):
            continue
        table_number = int(table["table"])
        for row_index, cells in enumerate(table["cells"], start=1):
            for column_index, cell_text in enumerate(cells, start=1):
                status = "untranslated" if str(cell_text).strip() else "excluded"
                row = make_row(
                    segment_id=f"{part.prefix}-t{table_number:02d}-r{row_index:03d}-c{column_index:02d}",
                    chapter=part.chapter,
                    kind="table_cell",
                    status=status,
                    source_name=source_name,
                    paragraph=None,
                    page=None,
                    source_text=str(cell_text),
                    extra_locator={"table": table_number, "row": row_index, "column": column_index},
                )
                rows_with_order.append(((paragraph_before, 1, table_number, row_index * 100 + column_index), row))

    rows = [row for _, row in sorted(rows_with_order, key=lambda item: item[0])]
    add_continuations(rows)
    return rows


def extract_notes(
    paragraphs: list[etree._Element],
    source_name: str,
    approved_chapter_one: list[dict[str, object]],
) -> dict[str, list[dict[str, object]]]:
    result: dict[str, list[dict[str, object]]] = {}
    approved_notes = [row for row in approved_chapter_one if row["kind"] == "endnote"]
    for key, chapter, prefix, marker, end in NOTE_PARTS:
        if chapter == "1":
            result[key] = approved_notes
            continue
        rows: list[dict[str, object]] = []
        current_page: str | None = None
        counter = 1
        for index in range(marker + 1, end):
            text = paragraph_text(paragraphs[index])
            normalized_text = paragraph_text_with_superscripts(paragraphs[index])
            if not text:
                continue
            if text == "This page intentionally left blank":
                continue
            if "Notes to " in text[:120]:
                page_match = re.search(r"\b([0-9IOl]{3})\b", text[:240])
                if page_match:
                    current_page = page_match.group(1).translate(str.maketrans({"I": "1", "O": "0", "l": "1"}))
                    text = text[page_match.end():].lstrip()
                    normalized_text = normalized_text[page_match.end():].lstrip()
                    if not text:
                        continue
            page = page_from_running_head(text)
            if page:
                current_page = page
                continue
            if re.fullmatch(r"[0-9IOl]{1,4}", text):
                continue
            row = make_row(
                segment_id=f"{prefix}-n{counter:04d}",
                chapter=chapter,
                kind="endnote",
                status="untranslated",
                source_name=source_name,
                paragraph=index,
                page=current_page,
                source_text=text,
                normalized_text=normalized_text,
                extra_locator={"section": "Notes"},
            )
            rows.append(row)
            counter += 1
        previous: dict[str, object] | None = None
        for row in rows:
            text = str(row["source_text"]).lstrip()
            if not re.match(r"^\d+\.\s*", text) and previous is not None:
                previous["continues_in"] = row["id"]
                row["continues_from"] = previous["id"]
            previous = row
        result[key] = rows
    return result


def table_inventory(root: etree._Element) -> list[dict[str, object]]:
    body = root.find(".//w:body", namespaces=NS)
    if body is None:
        return []
    tables: list[dict[str, object]] = []
    paragraph_cursor = 0
    for child in body:
        if child.tag == f"{{{W}}}p":
            paragraph_cursor += 1
            continue
        if child.tag != f"{{{W}}}tbl":
            continue
        rows = []
        for table_row in child.xpath("./w:tr", namespaces=NS):
            row = []
            for cell in table_row.xpath("./w:tc", namespaces=NS):
                text = " ".join(
                    paragraph_text(paragraph)
                    for paragraph in cell.xpath("./w:p", namespaces=NS)
                    if paragraph_text(paragraph)
                )
                row.append(text)
            rows.append(row)
        tables.append({"table": len(tables) + 1, "paragraph_before": paragraph_cursor - 1, "cells": rows})
    return tables


def write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def extract_media(archive: ZipFile, output_dir: Path) -> dict[str, dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, dict[str, object]] = {}
    for name in archive.namelist():
        if not name.startswith("word/media/") or name.endswith("/"):
            continue
        data = archive.read(name)
        target = output_dir / Path(name).name
        target.write_bytes(data)
        report[f"media/{target.name}"] = {
            "path": str(target),
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--approved-chapter-one", required=True, type=Path)
    parser.add_argument("--parts-dir", required=True, type=Path)
    parser.add_argument("--combined", required=True, type=Path)
    parser.add_argument("--media-dir", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()

    approved_chapter_one = [
        json.loads(line)
        for line in args.approved_chapter_one.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    with ZipFile(args.source) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
        rel_root = etree.fromstring(archive.read("word/_rels/document.xml.rels"))
        relationships = {
            rel.get("Id"): rel.get("Target")
            for rel in rel_root.findall(f"{{{PKG_REL}}}Relationship")
        }
        media_report = extract_media(archive, args.media_dir)

    paragraphs = root.xpath("//w:body/w:p", namespaces=NS)
    tables = table_inventory(root)
    note_parts = extract_notes(paragraphs, args.source.name, approved_chapter_one)
    all_parts: dict[str, list[dict[str, object]]] = {}
    combined: list[dict[str, object]] = []
    for part in PARTS:
        if part.key == "chapter-1":
            body_rows = [row for row in approved_chapter_one if row["kind"] != "endnote"]
        else:
            body_rows = extract_part(part, paragraphs, relationships, args.source.name, tables)
        if part.key in note_parts:
            body_rows = body_rows + note_parts[part.key]
        all_parts[part.key] = body_rows
        write_jsonl(args.parts_dir / f"{part.key}.jsonl", body_rows)
        combined.extend(body_rows)

    write_jsonl(args.combined, combined)
    report = {
        "source": str(args.source.resolve()),
        "parts": {
            key: {
                "segments": len(rows),
                "kinds": dict(Counter(str(row["kind"]) for row in rows)),
                "statuses": dict(Counter(str(row["status"]) for row in rows)),
            }
            for key, rows in all_parts.items()
        },
        "segments": len(combined),
        "duplicate_ids": sorted(
            segment_id
            for segment_id, count in Counter(str(row["id"]) for row in combined).items()
            if count > 1
        ),
        "tables": len(tables),
        "media": media_report,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
