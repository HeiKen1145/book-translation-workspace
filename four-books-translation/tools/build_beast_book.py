from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH

from build_full_book import (
    add_bookmark,
    add_body_text,
    add_contents,
    add_title_page,
    add_update_fields_setting,
    clear_paragraph,
    configure_body_footer,
    configure_section,
    define_book_styles,
    set_font,
)
from frozen_layout import configure_page


CHAPTER_ORDER = ["introduction"] + [f"story_{n:02d}" for n in range(1, 16)]


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def add_dedication_page(doc: Document, title: str, text: str) -> None:
    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_section(section)
    section.different_first_page_header_footer = True
    section.footer.is_linked_to_previous = False
    section.first_page_footer.is_linked_to_previous = False
    clear_paragraph(section.footer.paragraphs[0])
    clear_paragraph(section.first_page_footer.paragraphs[0])
    heading = doc.add_paragraph(title, style="Front Matter Title")
    heading.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph = doc.add_paragraph(style="Book Author")
    paragraph.paragraph_format.left_indent = paragraph.paragraph_format.right_indent = None
    paragraph.paragraph_format.space_before = paragraph.paragraph_format.space_after = None
    paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(paragraph.add_run(text), size=11)


def build(rows: list[dict[str, object]], output: Path) -> dict[str, object]:
    by_chapter: dict[str, list[dict[str, object]]] = {chapter: [] for chapter in CHAPTER_ORDER}
    for row in rows:
        if row.get("status") == "excluded":
            continue
        chapter = str(row.get("chapter", ""))
        if chapter in by_chapter:
            by_chapter[chapter].append(row)

    for chapter in CHAPTER_ORDER:
        if not by_chapter[chapter]:
            raise ValueError(f"missing chapter rows: {chapter}")
        if not by_chapter[chapter][0].get("target_text"):
            raise ValueError(f"missing chapter title: {chapter}")

    doc = Document()
    configure_page(doc, review=False)
    define_book_styles(doc)
    add_update_fields_setting(doc)
    first = doc.sections[0]
    configure_section(first)
    first.different_first_page_header_footer = True
    clear_paragraph(first.footer.paragraphs[0])
    clear_paragraph(first.first_page_footer.paragraphs[0])

    add_title_page(
        doc,
        title="在世界中心呐喊爱的野兽",
        author="哈兰·埃里森",
        source_title="The Beast That Shouted Love at the Heart of the World",
        source_author="Harlan Ellison",
        source_note="据单一语义完整EPUB译出；原书正文插图为0，封面与出版包装不进入正文。",
        apparatus_note="本书为文学作品，不设置脚注和独立索引；保留原作叙事结构、语体和成人内容。",
    )

    dedication = by_chapter.get("front-matter", [])
    if dedication:
        add_dedication_page(
            doc,
            str(dedication[0]["target_text"]),
            "\n\n".join(str(row["target_text"]) for row in dedication[1:] if row.get("target_text")),
        )

    toc_pages = {
        "introduction": 4,
        "story_01": 7,
        "story_02": 15,
        "story_03": 24,
        "story_04": 30,
        "story_05": 45,
        "story_06": 67,
        "story_07": 76,
        "story_08": 79,
        "story_09": 90,
        "story_10": 93,
        "story_11": 130,
        "story_12": 141,
        "story_13": 150,
        "story_14": 170,
        "story_15": 178,
    }
    toc_map = [
        {
            "title": str(by_chapter[chapter][0]["target_text"]),
            "level": 0,
            "chapter": chapter,
            "bookmark": f"toc_{chapter}",
            "page": str(toc_pages[chapter]),
        }
        for chapter in CHAPTER_ORDER
    ]
    add_contents(doc, toc_map)

    bookmark_id = 100
    chapter_bookmarks: list[str] = []
    for index, chapter in enumerate(CHAPTER_ORDER):
        chapter_rows = by_chapter[chapter]
        title_row = chapter_rows[0]
        title = str(title_row["target_text"])
        opening = __import__("build_full_book").add_chapter_opening(
            doc, chapter, title, restart=1 if index == 0 else None
        )
        bookmark_id += 1
        bookmark_name = f"toc_{chapter}"
        add_bookmark(opening, bookmark_name, bookmark_id)
        chapter_bookmarks.append(bookmark_name)
        for row in chapter_rows[1:]:
            text = str(row.get("target_text", ""))
            if not text:
                continue
            if row.get("kind") == "heading":
                paragraph = doc.add_paragraph(style="Heading 1")
                paragraph.paragraph_format.keep_with_next = True
                add_body_text(paragraph, text, size=13)
            else:
                paragraph = doc.add_paragraph(style="Normal")
                add_body_text(paragraph, text, size=10.5)

    doc.core_properties.title = "《在世界中心呐喊爱的野兽》"
    doc.core_properties.subject = "中文文学作品工作译本"
    doc.core_properties.author = "哈兰·埃里森"
    doc.core_properties.keywords = "科幻小说;文学翻译;实验叙事"
    doc.core_properties.created = datetime(2026, 8, 15)
    doc.core_properties.modified = datetime(2026, 8, 15)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    return {
        "chapters": len(CHAPTER_ORDER),
        "body_segments": sum(len(by_chapter[ch]) for ch in CHAPTER_ORDER),
        "chapter_bookmarks": chapter_bookmarks,
        "page_mm": [170, 240],
        "body_media_count": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    report = build(read_jsonl(args.segments), args.output)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
