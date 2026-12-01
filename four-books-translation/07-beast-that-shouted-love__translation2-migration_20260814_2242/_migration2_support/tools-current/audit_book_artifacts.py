from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

from lxml import etree
from pypdf import PdfReader


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}
PLACEHOLDERS = (
    "目录将在渲染时自动更新",
    "索引将在渲染时自动更新",
    "Error! Reference source not found",
    "[[FN",
    "�",
)


def dereference(value):
    return value.get_object() if hasattr(value, "get_object") else value


def audit_docx(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        xml_parts = [name for name in archive.namelist() if name.endswith(".xml")]
        parse_failures: list[str] = []
        for name in xml_parts:
            try:
                etree.fromstring(archive.read(name))
            except Exception as exc:  # pragma: no cover - diagnostic path
                parse_failures.append(f"{name}: {exc}")

        document = etree.fromstring(archive.read("word/document.xml"))
        has_footnotes_part = "word/footnotes.xml" in archive.namelist()
        footnotes = (
            etree.fromstring(archive.read("word/footnotes.xml"))
            if has_footnotes_part
            else etree.Element(f"{{{W_NS}}}footnotes", nsmap={"w": W_NS})
        )
        reference_ids = [
            int(node.get(f"{{{W_NS}}}id"))
            for node in document.xpath("//w:footnoteReference", namespaces=NS)
        ]
        notes = [
            node
            for node in footnotes.xpath("//w:footnote", namespaces=NS)
            if int(node.get(f"{{{W_NS}}}id")) > 0
        ]
        note_ids = [int(node.get(f"{{{W_NS}}}id")) for node in notes]
        paragraph_counts = [len(note.xpath("./w:p", namespaces=NS)) for note in notes]
        keep_lines_missing: list[int] = []
        note_lengths: dict[int, int] = {}
        for note in notes:
            note_id = int(note.get(f"{{{W_NS}}}id"))
            paragraphs = note.xpath("./w:p", namespaces=NS)
            note_length = len("".join(note.itertext()))
            note_lengths[note_id] = note_length
            if note_length <= 700 and any(
                paragraph.find("w:pPr/w:keepLines", namespaces=NS) is None
                for paragraph in paragraphs
            ):
                keep_lines_missing.append(note_id)

        field_instructions = " ".join(document.xpath("//w:instrText/text()", namespaces=NS))
        core = etree.fromstring(archive.read("docProps/core.xml"))
        core_text = " ".join(text for text in core.itertext() if text)

    expected_reference_ids = (
        list(range(reference_ids[0], reference_ids[0] + len(reference_ids)))
        if reference_ids
        else []
    )
    expected_note_ids = list(range(note_ids[0], note_ids[0] + len(note_ids))) if note_ids else []

    return {
        "xml_parts": len(xml_parts),
        "xml_parse_failures": parse_failures,
        "has_footnotes_part": has_footnotes_part,
        "footnote_references": len(reference_ids),
        "footnote_definitions": len(note_ids),
        "reference_ids_continuous": reference_ids == list(range(1, len(reference_ids) + 1)),
        "definition_ids_continuous": note_ids == list(range(1, len(note_ids) + 1)),
        "reference_ids_contiguous": reference_ids == expected_reference_ids,
        "definition_ids_contiguous": note_ids == expected_note_ids,
        "footnote_start": reference_ids[0] if reference_ids else None,
        "reference_definition_ids_equal": reference_ids == note_ids,
        "footnote_paragraphs_max": max(paragraph_counts, default=0),
        "keep_lines_missing_ids": keep_lines_missing,
        "longest_footnote_chars": max(note_lengths.values(), default=0),
        "longest_footnote_id": max(note_lengths, key=note_lengths.get) if note_lengths else None,
        "has_toc_field": bool(re.search(r"\bTOC\b", field_instructions)),
        "has_index_field": bool(re.search(r"\bINDEX\b", field_instructions)),
        "has_xe_fields": bool(re.search(r"\bXE\b", field_instructions)),
        "core_metadata_text": core_text,
    }


def audit_pdf(path: Path) -> dict:
    reader = PdfReader(path)
    texts = [page.extract_text() or "" for page in reader.pages]
    full_text = "\n".join(texts)
    broken_links: list[dict[str, int | str]] = []
    link_count = 0
    for page_number, page in enumerate(reader.pages, 1):
        for annotation in page.get("/Annots", []) or []:
            item = dereference(annotation)
            if str(item.get("/Subtype")) == "/Link":
                link_count += 1
                if item.get("/Dest") is None and item.get("/A") is None:
                    broken_links.append({"page": page_number, "object": str(annotation)})
    return {
        "pages": len(reader.pages),
        "page_sizes_pt": sorted(
            {
                (round(float(page.mediabox.width), 3), round(float(page.mediabox.height), 3))
                for page in reader.pages
            }
        ),
        "searchable_pages": sum(bool(text.strip()) for text in texts),
        "total_text_chars": len(full_text),
        "placeholder_hits": [item for item in PLACEHOLDERS if item in full_text],
        "link_annotations": link_count,
        "broken_link_annotations": broken_links,
        "outline_top_level": len(reader.outline),
        "encrypted": reader.is_encrypted,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit final scholarly-book DOCX and PDF artifacts.")
    parser.add_argument("docx", type=Path)
    parser.add_argument("pdf", type=Path)
    parser.add_argument(
        "--skip-navigation",
        action="store_true",
        help="Do not require TOC, INDEX, and XE fields (for chapter pilot documents).",
    )
    args = parser.parse_args()

    report = {"docx": audit_docx(args.docx), "pdf": audit_pdf(args.pdf)}
    failures = []
    docx = report["docx"]
    pdf = report["pdf"]
    if docx["xml_parse_failures"]:
        failures.append("DOCX contains malformed XML")
    footnote_ids_valid = (
        docx["reference_ids_contiguous"] and docx["definition_ids_contiguous"]
        if args.skip_navigation
        else docx["reference_ids_continuous"] and docx["definition_ids_continuous"]
    )
    if not footnote_ids_valid:
        failures.append("Footnote IDs are not continuous")
    if not docx["reference_definition_ids_equal"]:
        failures.append("Footnote references and definitions differ")
    if docx["keep_lines_missing_ids"]:
        failures.append("Short footnote paragraphs missing keepLines")
    if not args.skip_navigation and not (
        docx["has_toc_field"] and docx["has_index_field"] and docx["has_xe_fields"]
    ):
        failures.append("Required navigation fields are missing")
    if pdf["searchable_pages"] != pdf["pages"]:
        failures.append("Some PDF pages are not searchable")
    if pdf["placeholder_hits"]:
        failures.append("PDF contains placeholders or replacement characters")
    if pdf["broken_link_annotations"]:
        failures.append("PDF contains broken link annotations")
    if pdf["encrypted"]:
        failures.append("PDF is unexpectedly encrypted")

    report["passed"] = not failures
    report["failures"] = failures
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
