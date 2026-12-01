from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
CHAPTER_WORDS = {
    "1": "ONE",
    "2": "TWO",
    "3": "THREE",
    "4": "FOUR",
    "5": "FIVE",
    "6": "SIX",
    "7": "SEVEN",
    "8": "EIGHT",
    "9": "NINE",
    "10": "TEN",
}


def paragraph_text(paragraph: etree._Element) -> str:
    return " ".join("".join(paragraph.xpath(".//w:t/text()", namespaces=NS)).split())


def compact_letters(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def is_chapter_marker(text: str, chapter: str) -> bool:
    compact = compact_letters(text)
    word = CHAPTER_WORDS.get(chapter, chapter.upper())
    return compact in {word, f"CHAPTER{word}", f"CHAPTER{chapter}"}


def find_chapter_bounds(paragraphs: list[etree._Element], chapter: str) -> tuple[int, int]:
    start = None
    for index, paragraph in enumerate(paragraphs):
        text = paragraph_text(paragraph)
        if is_chapter_marker(text, chapter):
            start = index
            break
    if start is None:
        raise ValueError(f"chapter marker not found: {chapter}")

    chapter_number = int(chapter) if chapter.isdigit() else None
    next_chapter = str(chapter_number + 1) if chapter_number is not None else None
    end = len(paragraphs)
    if next_chapter:
        for index in range(start + 1, len(paragraphs)):
            if is_chapter_marker(paragraph_text(paragraphs[index]), next_chapter):
                end = index
                break
    return start, end


def looks_like_running_head(text: str) -> bool:
    if re.fullmatch(r"\d+\s+Chapter\s+[A-Za-z]+", text, flags=re.I):
        return True
    if re.fullmatch(r"Chapter\s+[A-Za-z]+\s*[0-9IOl]+", text, flags=re.I):
        return True
    if len(text) < 120 and re.search(r"\s[0-9IOl]{1,4}$", text) and (
        "Chapter" in text or "Foreign Policy" in text or "Practice Turn" in text
    ):
        return True
    return False


def format_features(paragraph: etree._Element) -> tuple[int, bool, str | None, int]:
    sizes = [int(value) for value in paragraph.xpath(".//w:rPr/w:sz/@w:val", namespaces=NS) if value.isdigit()]
    max_size = max(sizes) if sizes else 0
    runs = paragraph.xpath(".//w:r[w:t]", namespaces=NS)
    bold = bool(runs) and all(run.xpath("./w:rPr/w:b", namespaces=NS) for run in runs)
    styles = paragraph.xpath("./w:pPr/w:pStyle/@w:val", namespaces=NS)
    before = paragraph.xpath("./w:pPr/w:spacing/@w:before", namespaces=NS)
    before_twips = int(before[0]) if before and before[0].isdigit() else 0
    return max_size, bold, styles[0] if styles else None, before_twips


def classify(text: str, paragraph: etree._Element, chapter: str, relative_index: int) -> tuple[str, str]:
    if is_chapter_marker(text, chapter) or relative_index in {1, 2}:
        max_size, bold, _, _ = format_features(paragraph)
        if is_chapter_marker(text, chapter) or (bold and max_size >= 20 and len(text) < 150):
            return "chapter_title", "untranslated"
    if looks_like_running_head(text):
        return "running_head", "excluded"
    if re.fullmatch(r"[0-9IOl]{1,4}", text):
        return "page_number", "excluded"
    max_size, bold, style, before_twips = format_features(paragraph)
    if style and "heading" in style.lower():
        return "heading", "untranslated"
    if bold and len(text) < 140:
        return "heading", "untranslated"
    if max_size >= 22 and len(text) < 140:
        return "heading", "untranslated"
    if max_size >= 20 and before_twips >= 200 and len(text) < 140:
        return "heading", "untranslated"
    return "paragraph", "untranslated"


def page_from_running_head(text: str) -> str | None:
    if not looks_like_running_head(text):
        return None
    match = re.search(r"([0-9]+)$", text)
    return match.group(1) if match else None


def extract_notes(paragraphs: list[etree._Element], chapter: str, source_name: str, start_id: int) -> list[dict]:
    notes_heading = None
    for index, paragraph in enumerate(paragraphs):
        if paragraph_text(paragraph).strip().lower() == "notes":
            notes_heading = index
            break
    if notes_heading is None:
        return []

    start = None
    end = len(paragraphs)
    for index in range(notes_heading + 1, len(paragraphs)):
        text = paragraph_text(paragraphs[index]).strip()
        if re.fullmatch(rf"Chapter\s+{re.escape(chapter)}", text, flags=re.I):
            start = index + 1
            continue
        if start is not None and re.fullmatch(r"Chapter\s+\d+|Conclusion", text, flags=re.I):
            end = index
            break
    if start is None:
        return []

    segments = []
    counter = start_id
    for index in range(start, end):
        text = paragraph_text(paragraphs[index])
        if not text or looks_like_running_head(text):
            continue
        segments.append(
            {
                "id": f"ch{int(chapter):02d}-n{counter:04d}",
                "chapter": chapter,
                "kind": "endnote",
                "source_locator": {"file": source_name, "paragraph": index, "section": "Notes"},
                "source_text": text,
                "normalized_text": text,
                "target_text": "",
                "status": "untranslated",
                "term_refs": [],
                "notes": [],
            }
        )
        counter += 1
    active_indexes = [
        index
        for index, segment in enumerate(segments)
        if segment["status"] not in {"excluded", "retain_source"}
    ]
    for left_index, right_index in zip(active_indexes, active_indexes[1:]):
        if right_index == left_index + 1:
            continue
        left = segments[left_index]
        right = segments[right_index]
        left_text = left["source_text"].rstrip()
        right_text = right["source_text"].lstrip()
        likely_continuation = bool(
            right_text
            and right_text[0].islower()
            and (
                left_text.endswith("-")
                or (left_text and left_text[-1] not in ".!?;:’”\"")
            )
        )
        if likely_continuation:
            left["notes"].append(f"continues_in:{right['id']}")
            right["notes"].append(f"continues_from:{left['id']}")
    return segments


def extract(source: Path, chapter: str, include_notes: bool) -> tuple[list[dict], dict]:
    with ZipFile(source) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
    paragraphs = root.xpath("//w:body/w:p", namespaces=NS)
    start, end = find_chapter_bounds(paragraphs, chapter)
    segments = []
    current_page = None
    counter = 1
    warning_counts = {"possible_line_hyphenation": 0, "possible_digit_letter_confusion": 0}
    for index in range(start, end):
        paragraph = paragraphs[index]
        text = paragraph_text(paragraph)
        if not text:
            continue
        page = page_from_running_head(text)
        if page:
            current_page = page
        kind, status = classify(text, paragraph, chapter, index - start)
        notes = []
        if re.search(r"[A-Za-z]-\s+[a-z]", text):
            notes.append("possible_line_hyphenation")
            warning_counts["possible_line_hyphenation"] += 1
        if re.search(r"\b(?:I9|20I|I\d{2,3})\b", text):
            notes.append("possible_digit_letter_confusion")
            warning_counts["possible_digit_letter_confusion"] += 1
        segments.append(
            {
                "id": f"ch{int(chapter):02d}-s{counter:04d}",
                "chapter": chapter,
                "kind": kind,
                "source_locator": {"file": source.name, "paragraph": index, "page": current_page},
                "source_text": text,
                "normalized_text": text,
                "target_text": "",
                "status": status,
                "term_refs": [],
                "notes": notes,
            }
        )
        counter += 1
    if include_notes:
        segments.extend(extract_notes(paragraphs, chapter, source.name, 1))
    report = {
        "source": str(source.resolve()),
        "chapter": chapter,
        "paragraph_bounds": {"start": start, "end_exclusive": end},
        "segments": len(segments),
        "translatable": sum(1 for segment in segments if segment["status"] == "untranslated"),
        "excluded": sum(1 for segment in segments if segment["status"] == "excluded"),
        "kinds": {},
        "warning_counts": warning_counts,
    }
    for segment in segments:
        report["kinds"][segment["kind"]] = report["kinds"].get(segment["kind"], 0) + 1
    return segments, report


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract a chapter from a converter-style DOCX into stable JSONL segments.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--chapter", default="1")
    parser.add_argument("--no-notes", action="store_true")
    args = parser.parse_args()
    if not args.source.is_file():
        parser.error(f"source file does not exist: {args.source}")
    segments, report = extract(args.source, args.chapter, not args.no_notes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as stream:
        for segment in segments:
            stream.write(json.dumps(segment, ensure_ascii=False) + "\n")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
