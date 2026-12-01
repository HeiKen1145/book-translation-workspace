from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

from lxml import etree
from pypdf import PdfReader


W_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def deref(value):
    return value.get_object() if hasattr(value, "get_object") else value


def font_descriptor(font):
    font = deref(font)
    if str(font.get("/Subtype")) == "/Type0":
        descendants = deref(font.get("/DescendantFonts", []))
        if descendants:
            return deref(deref(descendants[0]).get("/FontDescriptor"))
    return deref(font.get("/FontDescriptor"))


def audit_pdf(pdf_path: Path) -> dict:
    reader = PdfReader(str(pdf_path))
    font_records: dict[str, dict] = {}
    searchable_pages = 0
    text_chars = 0
    annotation_count = 0
    page_sizes: set[tuple[float, float]] = set()

    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            searchable_pages += 1
        text_chars += len(text)
        annotation_count += len(deref(page.get("/Annots", [])))
        page_sizes.add((round(float(page.mediabox.width), 3), round(float(page.mediabox.height), 3)))

        resources = deref(page.get("/Resources", {}))
        fonts = deref(resources.get("/Font", {}))
        for resource_name, font_ref in fonts.items():
            font = deref(font_ref)
            descriptor = font_descriptor(font)
            subtype = str(font.get("/Subtype", ""))
            base_font = str(font.get("/BaseFont", resource_name))
            embedded_streams: list[str] = []
            if descriptor:
                for key in ("/FontFile", "/FontFile2", "/FontFile3"):
                    if descriptor.get(key) is not None:
                        embedded_streams.append(key)
            is_type3 = subtype == "/Type3"
            embedded = bool(embedded_streams) or is_type3
            key = f"{base_font}|{subtype}"
            record = font_records.setdefault(
                key,
                {
                    "base_font": base_font,
                    "subtype": subtype,
                    "embedded": embedded,
                    "embedding_streams": embedded_streams or (["/CharProcs"] if is_type3 else []),
                    "page_uses": 0,
                },
            )
            record["page_uses"] += 1

    fonts = sorted(font_records.values(), key=lambda item: (item["base_font"], item["subtype"]))
    return {
        "path": str(pdf_path.resolve()),
        "file_size_bytes": pdf_path.stat().st_size,
        "pages": len(reader.pages),
        "page_sizes_points": [list(size) for size in sorted(page_sizes)],
        "searchable_pages": searchable_pages,
        "total_text_characters": text_chars,
        "annotations": annotation_count,
        "encrypted": reader.is_encrypted,
        "has_acroform": bool(deref(reader.trailer["/Root"]).get("/AcroForm")),
        "has_javascript_names": bool(deref(deref(reader.trailer["/Root"]).get("/Names", {})).get("/JavaScript")),
        "fonts": fonts,
        "all_fonts_embedded": all(item["embedded"] for item in fonts),
    }


def audit_docx_footnotes(docx_path: Path) -> dict:
    with zipfile.ZipFile(docx_path) as archive:
        root = etree.fromstring(archive.read("word/footnotes.xml"))
    notes = root.xpath("//w:footnote[number(@w:id) > 0]", namespaces=W_NS)
    paragraph_counts = [len(note.findall("w:p", W_NS)) for note in notes]
    return {
        "docx_path": str(docx_path.resolve()),
        "footnotes": len(notes),
        "all_single_paragraph": all(count == 1 for count in paragraph_counts),
        "all_keep_lines": all(note.find(".//w:pPr/w:keepLines", W_NS) is not None for note in notes),
        "max_paragraphs_per_note": max(paragraph_counts, default=0),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--docx", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    report = {
        "pdf": audit_pdf(args.pdf),
        "footnotes": audit_docx_footnotes(args.docx),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
