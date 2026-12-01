from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from lxml import etree

from common import sha256_file, write_json

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"w": W, "r": R}


def inspect_docx(path: Path) -> dict:
    result: dict = {"format": "docx", "warnings": []}
    try:
        with ZipFile(path) as archive:
            bad_member = archive.testzip()
            names = set(archive.namelist())
            result["zip_valid"] = bad_member is None
            if bad_member:
                result["warnings"].append(f"corrupt ZIP member: {bad_member}")
            if "word/document.xml" not in names:
                result["warnings"].append("word/document.xml is missing")
                return result

            root = etree.fromstring(archive.read("word/document.xml"))
            paragraphs = root.xpath("//w:body/w:p", namespaces=NS)
            nonempty = []
            style_counts: dict[str, int] = {}
            for paragraph in paragraphs:
                text = "".join(paragraph.xpath(".//w:t/text()", namespaces=NS)).strip()
                if not text:
                    continue
                nonempty.append(text)
                styles = paragraph.xpath("./w:pPr/w:pStyle/@w:val", namespaces=NS)
                style = styles[0] if styles else "<none>"
                style_counts[style] = style_counts.get(style, 0) + 1

            result.update(
                {
                    "paragraphs": len(paragraphs),
                    "nonempty_paragraphs": len(nonempty),
                    "tables": len(root.xpath("//w:body/w:tbl", namespaces=NS)),
                    "drawings": len(root.xpath("//w:drawing|//w:pict", namespaces=NS)),
                    "body_section_properties": len(root.xpath("//w:body/w:sectPr", namespaces=NS)),
                    "paragraph_section_properties": len(root.xpath("//w:pPr/w:sectPr", namespaces=NS)),
                    "footnote_references": len(root.xpath("//w:footnoteReference", namespaces=NS)),
                    "endnote_references": len(root.xpath("//w:endnoteReference", namespaces=NS)),
                    "media_files": len([name for name in names if name.startswith("word/media/")]),
                    "has_footnotes_part": "word/footnotes.xml" in names,
                    "has_endnotes_part": "word/endnotes.xml" in names,
                    "has_comments_part": "word/comments.xml" in names,
                    "style_counts": dict(sorted(style_counts.items(), key=lambda item: (-item[1], item[0]))),
                }
            )

            suspicious = []
            rels_name = "word/_rels/document.xml.rels"
            if rels_name in names:
                rels = etree.fromstring(archive.read(rels_name))
                for rel in rels:
                    target = rel.get("Target", "")
                    mode = rel.get("TargetMode", "")
                    rel_type = rel.get("Type", "").rsplit("/", 1)[-1]
                    if target.startswith("#") and not mode:
                        suspicious.append(
                            {"id": rel.get("Id"), "type": rel_type, "target": target}
                        )
            result["suspicious_relationships"] = suspicious
            if suspicious:
                result["warnings"].append(
                    f"{len(suspicious)} internal bookmark links are stored as invalid package relationships"
                )
            if result["nonempty_paragraphs"] and style_counts.get("<none>", 0) / result["nonempty_paragraphs"] > 0.8:
                result["warnings"].append("more than 80% of non-empty paragraphs have no semantic paragraph style")
            if result["paragraph_section_properties"] > 50:
                result["warnings"].append("page-like paragraph sections suggest PDF-to-DOCX conversion")

        try:
            from docx import Document

            Document(path)
            result["python_docx_open"] = True
        except Exception as exc:  # noqa: BLE001
            result["python_docx_open"] = False
            result["python_docx_error"] = f"{type(exc).__name__}: {exc}"
            result["warnings"].append("high-level DOCX parser cannot open the package")
    except BadZipFile as exc:
        result.update({"zip_valid": False, "error": str(exc)})
        result["warnings"].append("file is not a valid DOCX ZIP package")
    return result


def inspect_pdf(path: Path) -> dict:
    from pypdf import PdfReader

    result: dict = {"format": "pdf", "warnings": []}
    reader = PdfReader(str(path))
    result["encrypted"] = bool(reader.is_encrypted)
    result["pages"] = len(reader.pages)
    sample_indexes = sorted({0, len(reader.pages) // 2, max(0, len(reader.pages) - 1)})
    samples = []
    for index in sample_indexes:
        if index >= len(reader.pages):
            continue
        text = reader.pages[index].extract_text() or ""
        samples.append({"page": index + 1, "characters": len(text.strip())})
    result["text_samples"] = samples
    result["has_probable_text_layer"] = any(sample["characters"] >= 100 for sample in samples)
    if not result["has_probable_text_layer"]:
        result["warnings"].append("representative pages do not have a reliable text layer; OCR may be required")
    return result


def inspect_epub(path: Path) -> dict:
    result: dict = {"format": "epub", "warnings": []}
    with ZipFile(path) as archive:
        names = set(archive.namelist())
        result["zip_valid"] = archive.testzip() is None
        result["mimetype"] = archive.read("mimetype").decode("ascii", "replace") if "mimetype" in names else None
        result["has_container"] = "META-INF/container.xml" in names
        result["xhtml_files"] = len([name for name in names if name.lower().endswith((".xhtml", ".html", ".htm"))])
        result["image_files"] = len([name for name in names if name.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"))])
        if result["mimetype"] != "application/epub+zip":
            result["warnings"].append("EPUB mimetype is missing or invalid")
        if not result["has_container"]:
            result["warnings"].append("META-INF/container.xml is missing")
    return result


def inspect_generic(path: Path) -> dict:
    suffix = path.suffix.lower().lstrip(".") or "unknown"
    return {
        "format": suffix,
        "warnings": [
            "source format requires a format-specific extraction or conversion plan; preserve the original and record the normalized working-copy hash"
        ],
        "ingestion_status": "format-routing-required",
    }


def inspect(path: Path) -> dict:
    suffix = path.suffix.lower()
    base = {
        "path": str(path.resolve()),
        "name": path.name,
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }
    if suffix == ".docx":
        detail = inspect_docx(path)
    elif suffix == ".pdf":
        detail = inspect_pdf(path)
    elif suffix == ".epub":
        detail = inspect_epub(path)
    else:
        detail = inspect_generic(path)
    return {**base, **detail}


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect a monograph source and route its format-specific ingestion.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--json", dest="json_path", type=Path)
    args = parser.parse_args()
    if not args.source.is_file():
        parser.error(f"source file does not exist: {args.source}")
    report = inspect(args.source)
    if args.json_path:
        write_json(args.json_path, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
