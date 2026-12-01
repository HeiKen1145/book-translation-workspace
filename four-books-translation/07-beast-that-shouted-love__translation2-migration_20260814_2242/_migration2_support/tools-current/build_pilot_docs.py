from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree

from apply_true_footnotes import apply_true_footnotes
from enforce_footnote_pagination import patch_footnotes
from frozen_layout import (
    BLACK,
    GRAY,
    LIGHT_GRAY,
    BookmarkCounter,
    add_page_number,
    configure_page,
    define_proof_styles,
    define_review_styles,
    set_font,
    set_paragraph_shading,
)


MARKER = re.compile(r"\[\[FN(\d{4})\]\]")
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def display_book_title(title: str) -> str:
    stripped = title.strip()
    if stripped.startswith("《") and stripped.endswith("》"):
        stripped = stripped[1:-1].strip()
    return f"《{stripped}》"


def set_clean_metadata(doc: Document, *, title: str, subject: str) -> None:
    props = doc.core_properties
    props.title = title
    props.subject = subject
    props.author = ""
    props.last_modified_by = ""
    props.comments = ""
    props.keywords = "社会科学；中文译稿；章节审校"
    props.revision = 1
    props.created = datetime(2026, 8, 9)
    props.modified = datetime(2026, 8, 9)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def add_text(paragraph, text: str, *, size: float, review_markers: bool = False) -> list[int]:
    found: list[int] = []
    cursor = 0
    for match in MARKER.finditer(text):
        if match.start() > cursor:
            run = paragraph.add_run(text[cursor:match.start()])
            set_font(run, size=size)
        number = int(match.group(1))
        found.append(number)
        if review_markers:
            run = paragraph.add_run(str(number))
            set_font(run, size=size - 2)
            run.font.superscript = True
        else:
            run = paragraph.add_run(match.group(0))
            set_font(run, size=size - 2)
        cursor = match.end()
    if cursor < len(text):
        run = paragraph.add_run(text[cursor:])
        set_font(run, size=size)
    return found


def add_review_cover(doc: Document, *, title_zh: str, source_title: str, author: str, chapter_rows: list[dict]) -> None:
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(54)
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(title.add_run(display_book_title(title_zh)), size=18, bold=True)
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(7)
    set_font(subtitle.add_run("第一章双语审校稿"), size=14, bold=True)
    note_count = sum(row["kind"] == "endnote" for row in chapter_rows)
    body_count = len(chapter_rows) - note_count
    note_numbers = sorted(int(row["id"].split("-")[-1]) for row in chapter_rows if row["kind"] == "endnote")
    note_range = f"第{note_numbers[0]}—{note_numbers[-1]}注" if note_numbers else "无"
    metadata = [
        f"原书：{source_title}",
        f"作者：{author}",
        f"范围：第一章，共{body_count}个正文结构片段、{note_count}条脚注",
        "状态：忠实性、术语与中文表达首轮审校完成；等待章节门禁审核",
        f"脚注：按全书顺序连续编号，本章为{note_range}",
    ]
    doc.add_paragraph().paragraph_format.space_after = Pt(24)
    for item in metadata:
        paragraph = doc.add_paragraph(style="Review Metadata")
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(paragraph.add_run(item), size=9, color=GRAY)
    doc.add_page_break()


def build_review(
    chapter_rows: list[dict],
    output: Path,
    *,
    title_zh: str,
    source_title: str,
    author: str,
) -> None:
    doc = Document()
    configure_page(doc, review=True)
    define_review_styles(doc)
    add_page_number(doc.sections[0].footer)
    add_review_cover(doc, title_zh=title_zh, source_title=source_title, author=author, chapter_rows=chapter_rows)
    chapter_title = next(row["target_text"] for row in chapter_rows if row["id"] == "1-s0002")
    doc.add_paragraph(f"第一章　{chapter_title}", style="Heading 1")
    body_rows = [row for row in chapter_rows if row["kind"] != "endnote"]
    note_rows = [row for row in chapter_rows if row["kind"] == "endnote"]
    for row in body_rows:
        label = doc.add_paragraph(style="Segment Label")
        set_font(label.add_run(f"{row['id']}  ·  {row['kind']}"), size=8.5, bold=True, color=GRAY)
        source = doc.add_paragraph(style="Source Text")
        add_text(source, str(row["source_text"]), size=9.5, review_markers=True)
        set_paragraph_shading(source, LIGHT_GRAY)
        target = doc.add_paragraph(style="Target Text")
        add_text(target, str(row["target_text"]), size=10, review_markers=True)
    doc.add_page_break()
    doc.add_paragraph("脚注", style="Heading 1")
    for row in note_rows:
        number = int(row["id"].split("-")[-1])
        label = doc.add_paragraph(style="Segment Label")
        set_font(label.add_run(f"脚注{number}  ·  {row['id']}"), size=8.5, bold=True, color=GRAY)
        source = doc.add_paragraph(style="Source Text")
        set_font(source.add_run(str(row["source_text"])), size=9.2)
        set_paragraph_shading(source, LIGHT_GRAY)
        target = doc.add_paragraph(style="Target Text")
        set_font(target.add_run(str(row["target_text"])), size=9.5)
    set_clean_metadata(
        doc,
        title=f"{display_book_title(title_zh)}第一章双语审校稿",
        subject="第一章翻译、术语和脚注审校",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)


def set_footnote_number_start(path: Path, start: int) -> None:
    with zipfile.ZipFile(path) as source:
        files = {name: source.read(name) for name in source.namelist()}
    document = etree.fromstring(files["word/document.xml"])
    section = document.xpath("//w:sectPr", namespaces=NS)[-1]
    footnote_pr = section.find(qn("w:footnotePr"))
    if footnote_pr is None:
        footnote_pr = OxmlElement("w:footnotePr")
        section.insert(0, footnote_pr)
    for child in list(footnote_pr):
        if child.tag == qn("w:numStart"):
            footnote_pr.remove(child)
    num_start = OxmlElement("w:numStart")
    num_start.set(qn("w:val"), str(start))
    footnote_pr.append(num_start)
    files["word/document.xml"] = etree.tostring(document, xml_declaration=True, encoding="UTF-8", standalone="yes")
    fd, temp_name = tempfile.mkstemp(suffix=".docx", dir=path.parent)
    os.close(fd)
    temp = Path(temp_name)
    try:
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as output:
            for name, data in files.items():
                output.writestr(name, data)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def build_proof(chapter_rows: list[dict], output: Path, *, title_zh: str) -> dict:
    doc = Document()
    configure_page(doc, review=False)
    define_proof_styles(doc)
    add_page_number(doc.sections[0].footer)
    chapter_number = next(row["target_text"] for row in chapter_rows if row["id"] == "1-s0001")
    chapter_title = next(row["target_text"] for row in chapter_rows if row["id"] == "1-s0002")
    doc.add_paragraph(chapter_number, style="Chapter Number")
    title = doc.add_paragraph(chapter_title, style="Chapter Title Chinese")
    title.paragraph_format.space_after = Pt(22)
    body_rows = [row for row in chapter_rows if row["kind"] != "endnote" and row["id"] not in {"1-s0001", "1-s0002"}]
    note_rows = [row for row in chapter_rows if row["kind"] == "endnote"]
    references: list[int] = []
    for row in body_rows:
        if row["kind"] == "heading":
            paragraph = doc.add_paragraph(style="Heading 1")
            references.extend(add_text(paragraph, str(row["target_text"]), size=14))
        elif row["kind"] == "quotation":
            paragraph = doc.add_paragraph(style="Quote")
            references.extend(add_text(paragraph, str(row["target_text"]), size=9.5))
        else:
            paragraph = doc.add_paragraph(style="Normal")
            references.extend(add_text(paragraph, str(row["target_text"]), size=10.5))
    note_texts = {int(row["id"].split("-")[-1]): str(row["target_text"]) for row in note_rows}
    set_clean_metadata(
        doc,
        title=f"{display_book_title(title_zh)}第一章中文清样",
        subject="第一章试译清样，章节门禁待审",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    footnote_report = apply_true_footnotes(output, output, note_texts)
    set_footnote_number_start(output, min(note_texts))
    pagination_report = patch_footnotes(output, output)
    return {
        "body_segments": len(body_rows),
        "footnote_references": references,
        "footnote_ids": sorted(note_texts),
        "reference_sequence_matches": references == sorted(note_texts),
        "footnote_start": min(note_texts),
        **footnote_report,
        "pagination": pagination_report,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    parser.add_argument("--proof", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--title-zh", required=True)
    parser.add_argument("--source-title", required=True)
    parser.add_argument("--author", required=True)
    args = parser.parse_args()
    rows = read_jsonl(args.segments)
    chapter_rows = [row for row in rows if str(row.get("chapter")) == "1"]
    unresolved = [row["id"] for row in chapter_rows if row["status"] not in {"reviewed", "approved", "retain_source", "excluded"}]
    if unresolved:
        raise SystemExit(f"unresolved chapter segments: {unresolved}")
    build_review(chapter_rows, args.review, title_zh=args.title_zh, source_title=args.source_title, author=args.author)
    report = build_proof(chapter_rows, args.proof, title_zh=args.title_zh)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
