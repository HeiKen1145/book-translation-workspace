from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ContentStream


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from build_chapter_review_docs import read_jsonl, segment_groups  # noqa: E402
from build_chapter_proof_pdf import typeset_spacing  # noqa: E402


SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
SUPERSCRIPT_RE = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+")


def compact(text: str) -> str:
    text = unicodedata.normalize("NFKC", text.translate(SUPERSCRIPTS))
    return re.sub(r"\s+", "", text)


def proof_target_text(group) -> str:
    text = SUPERSCRIPT_RE.sub("", group.target)
    if group.ids[0].startswith("ch01-n"):
        text = re.sub(r"^\d+\.\s*", "", text, count=1)
    return text


def is_subsequence(needle: str, haystack: str) -> bool:
    if not needle:
        return True
    cursor = iter(haystack)
    return all(any(character == candidate for candidate in cursor) for character in needle)


def font_info(reader: PdfReader) -> list[dict[str, object]]:
    seen: dict[tuple[str, str], dict[str, bool]] = {}
    for page in reader.pages:
        resources = page.get("/Resources")
        resources = resources.get_object() if resources else {}
        fonts = resources.get("/Font", {})
        fonts = fonts.get_object() if hasattr(fonts, "get_object") else fonts
        used_resource_names: set[str] = set()
        current_font = ""
        for operands, operator in ContentStream(page.get_contents(), reader).operations:
            if operator == b"Tf":
                current_font = str(operands[0])
            elif operator in {b"Tj", b"TJ", b"'", b'"'} and current_font:
                used_resource_names.add(current_font)
        for resource_name, font_ref in fonts.items():
            font = font_ref.get_object()
            base = str(font.get("/BaseFont", ""))
            subtype = str(font.get("/Subtype", ""))
            descriptors = []
            descriptor = font.get("/FontDescriptor")
            if descriptor:
                descriptors.append(descriptor.get_object())
            descendants = font.get("/DescendantFonts", [])
            descendants = descendants.get_object() if hasattr(descendants, "get_object") else descendants
            for descendant_ref in descendants:
                descendant = descendant_ref.get_object()
                descriptor = descendant.get("/FontDescriptor")
                if descriptor:
                    descriptors.append(descriptor.get_object())
            embedded = any(
                any(key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3"))
                for descriptor in descriptors
            )
            # Type 3 fonts are self-contained when their glyph programs are
            # present in CharProcs; they do not use FontFile descriptors.
            if subtype == "/Type3" and font.get("/CharProcs"):
                embedded = True
            key = (base, subtype)
            prior = seen.setdefault(key, {"embedded": False, "renders_text": False})
            prior["embedded"] = prior["embedded"] or embedded
            prior["renders_text"] = prior["renders_text"] or str(resource_name) in used_resource_names
    return [
        {
            "base_font": base,
            "subtype": subtype,
            "embedded": values["embedded"],
            "renders_text": values["renders_text"],
        }
        for (base, subtype), values in sorted(seen.items())
    ]


def link_info(reader: PdfReader) -> dict[str, object]:
    links = 0
    valid_targets = 0
    same_page_targets = 0
    cross_page_links: list[list[int]] = []
    page_ids = {
        page.indirect_reference.idnum: index
        for index, page in enumerate(reader.pages)
        if page.indirect_reference is not None
    }
    for source_index, page in enumerate(reader.pages):
        for annotation_ref in page.get("/Annots", []):
            annotation = annotation_ref.get_object()
            if str(annotation.get("/Subtype", "")) != "/Link":
                continue
            links += 1
            target = annotation.get("/Dest")
            action = annotation.get("/A")
            if action:
                action = action.get_object() if hasattr(action, "get_object") else action
                target = target or action.get("/D")
            if target is not None:
                valid_targets += 1
                destination_index = None
                if isinstance(target, (list, tuple)) and target:
                    destination = target[0]
                    if hasattr(destination, "idnum"):
                        destination_index = page_ids.get(destination.idnum)
                    elif isinstance(destination, int):
                        destination_index = destination
                if destination_index == source_index:
                    same_page_targets += 1
                elif destination_index is not None:
                    cross_page_links.append([source_index + 1, destination_index + 1])
    return {
        "count": links,
        "valid_targets": valid_targets,
        "same_page_targets": same_page_targets,
        "cross_page_links": cross_page_links,
    }


def main() -> None:
    pdf_path = ROOT / "output" / "\u7b2c\u4e00\u7ae0_\u4e2d\u6587\u6e05\u6837_\u5f85\u5ba1.pdf"
    reader = PdfReader(pdf_path)
    raw_page_texts = [(page.extract_text() or "") for page in reader.pages]
    page_texts = [
        "\n".join(
            line for line in text.splitlines()
            if not re.fullmatch(r"\s*\d+\s*", line)
        )
        for text in raw_page_texts
    ]
    compact_page_texts = [compact(text) for text in page_texts]
    extracted = compact("\n".join(page_texts))
    groups = segment_groups(read_jsonl(ROOT / "work" / "segments.jsonl"))
    expected_groups = {
        group.ids[0]: compact(typeset_spacing(proof_target_text(group)))
        for group in groups
    }
    missing = [
        group_id
        for group_id, expected in expected_groups.items()
        if not is_subsequence(expected, extracted)
    ]
    subsequence_only = [
        group_id
        for group_id, expected in expected_groups.items()
        if expected not in extracted and is_subsequence(expected, extracted)
    ]
    body_sequence = "".join(
        expected_groups[group.ids[0]]
        for group in groups
        if not group.ids[0].startswith("ch01-n")
    )
    note_sequence = "".join(
        expected_groups[group.ids[0]]
        for group in groups
        if group.ids[0].startswith("ch01-n")
    )
    footnote_page_map: dict[str, list[int]] = {}
    for group in groups:
        if not group.ids[0].startswith("ch01-n"):
            continue
        expected = expected_groups[group.ids[0]]
        footnote_page_map[group.ids[0]] = [
            page_number
            for page_number, page_text in enumerate(compact_page_texts, start=1)
            if expected in page_text
        ]
    split_or_missing_footnotes = [
        group_id
        for group_id, pages in footnote_page_map.items()
        if len(pages) != 1
    ]
    fonts = font_info(reader)
    links = link_info(reader)
    page_sizes = sorted({
        (round(float(page.mediabox.width), 3), round(float(page.mediabox.height), 3))
        for page in reader.pages
    })
    report = {
        "path": str(pdf_path),
        "pages": len(reader.pages),
        "page_sizes_points": page_sizes,
        "encrypted": reader.is_encrypted,
        "extracted_characters": sum(len(text) for text in raw_page_texts),
        "semantic_groups": len(groups),
        "missing_target_group_ids": missing,
        "subsequence_only_group_ids": subsequence_only,
        "body_sequence_complete": is_subsequence(body_sequence, extracted),
        "footnote_sequence_complete": is_subsequence(note_sequence, extracted),
        "footnote_page_map": footnote_page_map,
        "split_or_missing_footnote_ids": split_or_missing_footnotes,
        "fonts": fonts,
        "all_rendering_fonts_embedded": bool(fonts) and all(
            item["embedded"] for item in fonts if item["renders_text"]
        ),
        "link_annotations": links,
    }
    report["passed"] = (
        report["pages"] == 27
        and not report["encrypted"]
        and report["extracted_characters"] > 10000
        and not missing
        and report["body_sequence_complete"]
        and report["footnote_sequence_complete"]
        and not report["split_or_missing_footnote_ids"]
        and report["all_rendering_fonts_embedded"]
        and report["link_annotations"]["count"] == 40
        and report["link_annotations"]["valid_targets"] == 40
        and report["link_annotations"]["same_page_targets"] == 40
        and not report["link_annotations"]["cross_page_links"]
    )
    out = ROOT / "qa" / "chapter-01-pdf-qa.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
