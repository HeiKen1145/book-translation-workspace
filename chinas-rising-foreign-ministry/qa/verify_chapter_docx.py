from __future__ import annotations

import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

from docx import Document
from lxml import etree


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from build_chapter_review_docs import read_jsonl, segment_groups  # noqa: E402


W_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
SUPERSCRIPT_RE = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+")


def compact(text: str) -> str:
    text = unicodedata.normalize("NFKC", text.translate(SUPERSCRIPTS))
    return re.sub(r"\s+", "", text)


def document_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
        parts = ["".join(root.xpath("//w:t/text()", namespaces=W_NS))]
        if "word/footnotes.xml" in archive.namelist():
            footnotes = etree.fromstring(archive.read("word/footnotes.xml"))
            parts.append("".join(footnotes.xpath("//w:t/text()", namespaces=W_NS)))
    return "".join(parts)


def note_audit(path: Path) -> dict[str, object]:
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
        references = [
            int(item.get(f"{{{W_NS['w']}}}id"))
            for item in document.xpath("//w:footnoteReference", namespaces=W_NS)
        ]
        definitions: list[int] = []
        unsplittable: list[int] = []
        if "word/footnotes.xml" in archive.namelist():
            footnotes = etree.fromstring(archive.read("word/footnotes.xml"))
            for item in footnotes.xpath("//w:footnote", namespaces=W_NS):
                note_id = int(item.get(f"{{{W_NS['w']}}}id"))
                if note_id < 1:
                    continue
                definitions.append(note_id)
                paragraphs = item.xpath("./w:p", namespaces=W_NS)
                keep_lines = all(
                    paragraph.find("w:pPr/w:keepLines", namespaces=W_NS) is not None
                    for paragraph in paragraphs
                )
                keep_chain = all(
                    paragraph.find("w:pPr/w:keepNext", namespaces=W_NS) is not None
                    for paragraph in paragraphs[:-1]
                )
                if paragraphs and keep_lines and keep_chain:
                    unsplittable.append(note_id)
        markers = sum(
            (text or "").count("[[FN")
            for text in document.xpath("//w:t/text()", namespaces=W_NS)
        )
    return {
        "reference_ids": references,
        "definition_ids": definitions,
        "unsplittable_ids": unsplittable,
        "unresolved_markers": markers,
        "matched": references == definitions,
    }


def mm(emu: int) -> float:
    return round(emu / 36000, 2)


def proof_target_text(group) -> str:
    """Return text represented by w:t nodes after true-footnote conversion."""
    text = SUPERSCRIPT_RE.sub("", group.target)
    if group.ids[0].startswith("ch01-n"):
        text = re.sub(r"^\d+\.\s*", "", text, count=1)
    return text


def audit(path: Path, groups, *, review: bool) -> dict[str, object]:
    with zipfile.ZipFile(path) as archive:
        corrupt_member = archive.testzip()
    doc = Document(path)
    xml_text = compact(document_text(path))

    missing_targets = [
        group.ids[0]
        for group in groups
        if compact(group.target if review else proof_target_text(group)) not in xml_text
    ]
    source_scope = groups[3:] if review else []
    missing_sources = [group.ids[0] for group in source_scope if compact(group.source) not in xml_text]

    section = doc.sections[0]
    style_names = {style.name for style in doc.styles}
    style_sizes = {}
    for name in ("Normal", "Heading 1", "Footnote Text", "Footnote Reference", "Source Text", "Target Text"):
        if name in style_names:
            size = doc.styles[name].font.size
            style_sizes[name] = round(size.pt, 2) if size else None

    notes = note_audit(path)
    return {
        "path": str(path),
        "zip_corrupt_member": corrupt_member,
        "paragraphs": len(doc.paragraphs),
        "sections": len(doc.sections),
        "page_mm": [mm(section.page_width), mm(section.page_height)],
        "margins_mm": {
            "left": mm(section.left_margin),
            "right": mm(section.right_margin),
            "top": mm(section.top_margin),
            "bottom": mm(section.bottom_margin),
        },
        "mirror_margins": "mirrorMargins" in doc.settings._element.xml,
        "style_sizes_pt": style_sizes,
        "missing_target_group_ids": missing_targets,
        "source_groups_checked": len(source_scope),
        "missing_source_group_ids": missing_sources,
        "content_complete": not missing_targets and not missing_sources,
        "footnotes": notes,
    }


def main() -> None:
    rows = read_jsonl(ROOT / "work" / "segments.jsonl")
    groups = segment_groups(rows)
    review_path = ROOT / "review" / "\u7b2c\u4e00\u7ae0_\u53cc\u8bed\u5ba1\u6821\u7a3f_\u5f85\u5ba1.docx"
    proof_path = ROOT / "output" / "\u7b2c\u4e00\u7ae0_\u4e2d\u6587\u6e05\u6837_\u5f85\u5ba1.docx"
    report = {
        "semantic_groups": len(groups),
        "review": audit(review_path, groups, review=True),
        "proof": audit(proof_path, groups, review=False),
    }
    report["passed"] = all(
        item["zip_corrupt_member"] is None and item["content_complete"]
        for item in (report["review"], report["proof"])
    ) and report["proof"]["footnotes"]["matched"] \
        and report["proof"]["footnotes"]["reference_ids"] == list(range(1, 21)) \
        and report["proof"]["footnotes"]["unsplittable_ids"] == list(range(1, 21)) \
        and report["proof"]["footnotes"]["unresolved_markers"] == 0
    out = ROOT / "qa" / "chapter-01-docx-qa.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
