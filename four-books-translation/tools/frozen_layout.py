from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from apply_true_footnotes import apply_true_footnotes
from enforce_footnote_pagination import patch_footnotes


ZH_SERIF = "Noto Serif SC"
ZH_SANS = "Noto Sans SC"
LATIN_SERIF = "Times New Roman"
BLACK = RGBColor(0, 0, 0)
GRAY = RGBColor(90, 90, 90)
LIGHT_GRAY = "F3F3F3"
SUPERSCRIPT = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
SUPERSCRIPT_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


@dataclass
class SegmentGroup:
    ids: list[str]
    kind: str
    source: str
    target: str


class BookmarkCounter:
    def __init__(self) -> None:
        self.value = 1

    def take(self) -> int:
        current = self.value
        self.value += 1
        return current


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def smart_source_join(parts: list[str]) -> str:
    result = ""
    for part in parts:
        if not result:
            result = part
        elif part and part[0] in ",.;:!?)]}，。；：！？）】》”’":
            result += part
        elif result.endswith((" ", "-", "—", "–", "（", "(", "“", "‘")):
            result += part
        else:
            result += " " + part
    return result


def segment_groups(rows: list[dict[str, object]]) -> list[SegmentGroup]:
    active = [row for row in rows if row.get("status") != "excluded"]
    by_id = {str(row["id"]): row for row in active}
    groups: list[SegmentGroup] = []
    for row in active:
        if row.get("continues_from"):
            continue
        ids = [str(row["id"])]
        source_parts = [str(row.get("normalized_text", row.get("source_text", "")))]
        target_parts = [str(row.get("target_text", ""))]
        cursor = row
        while cursor.get("continues_in"):
            next_id = str(cursor["continues_in"])
            cursor = by_id[next_id]
            ids.append(next_id)
            source_parts.append(str(cursor.get("normalized_text", cursor.get("source_text", ""))))
            target_parts.append(str(cursor.get("target_text", "")))
        groups.append(
            SegmentGroup(
                ids=ids,
                kind=str(row["kind"]),
                source=smart_source_join(source_parts),
                target="".join(target_parts),
            )
        )
    return groups


def set_font(run, *, zh: str = ZH_SERIF, latin: str = LATIN_SERIF, size: float | None = None,
             bold: bool | None = None, italic: bool | None = None, color: RGBColor = BLACK) -> None:
    run.font.name = latin
    run.font.color.rgb = color
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    fonts.set(qn("w:ascii"), latin)
    fonts.set(qn("w:hAnsi"), latin)
    fonts.set(qn("w:eastAsia"), zh)
    fonts.set(qn("w:cs"), latin)


def set_style_font(style, *, zh: str, latin: str, size: float, bold: bool = False,
                   italic: bool = False, color: RGBColor = BLACK) -> None:
    style.font.name = latin
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = color
    rpr = style._element.get_or_add_rPr()
    fonts = rpr.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    fonts.set(qn("w:ascii"), latin)
    fonts.set(qn("w:hAnsi"), latin)
    fonts.set(qn("w:eastAsia"), zh)
    fonts.set(qn("w:cs"), latin)


def set_keep_rules(style, *, keep_next: bool = False, widow: bool = True) -> None:
    ppr = style._element.get_or_add_pPr()
    if keep_next:
        ppr.append(OxmlElement("w:keepNext"))
    if widow:
        ppr.append(OxmlElement("w:widowControl"))


def set_paragraph_shading(paragraph, fill: str) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    shd = ppr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        ppr.append(shd)
    shd.set(qn("w:fill"), fill)


def configure_page(doc: Document, *, review: bool = False) -> None:
    section = doc.sections[0]
    section.page_width = Mm(170)
    section.page_height = Mm(240)
    section.top_margin = Mm(20)
    section.bottom_margin = Mm(22)
    section.left_margin = Mm(24)
    section.right_margin = Mm(19)
    section.header_distance = Mm(9)
    section.footer_distance = Mm(11)
    settings = doc.settings._element
    if settings.find(qn("w:mirrorMargins")) is None:
        settings.append(OxmlElement("w:mirrorMargins"))
    section.different_first_page_header_footer = not review


def add_page_number(footer, *, font_size: float = 8.5) -> None:
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    r1 = p.add_run()
    r1._r.append(begin)
    r2 = p.add_run()
    r2._r.append(instr)
    r3 = p.add_run()
    r3._r.append(separate)
    r3._r.append(text)
    r4 = p.add_run()
    r4._r.append(end)
    for run in (r1, r2, r3, r4):
        set_font(run, size=font_size, color=GRAY)


def add_bookmark(paragraph, name: str, counter: BookmarkCounter) -> tuple[OxmlElement, OxmlElement]:
    bookmark_id = str(counter.take())
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), bookmark_id)
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), bookmark_id)
    paragraph._p.append(start)
    return start, end


def add_internal_hyperlink(paragraph, text: str, anchor: str, *, superscript: bool = False,
                           size: float = 8.0) -> OxmlElement:
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("w:anchor"), anchor)
    hyperlink.set(qn("w:history"), "1")
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:ascii"), LATIN_SERIF)
    fonts.set(qn("w:hAnsi"), LATIN_SERIF)
    fonts.set(qn("w:eastAsia"), ZH_SERIF)
    rpr.append(fonts)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "000000")
    rpr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "none")
    rpr.append(underline)
    size_element = OxmlElement("w:sz")
    size_element.set(qn("w:val"), str(int(size * 2)))
    rpr.append(size_element)
    if superscript:
        vert = OxmlElement("w:vertAlign")
        vert.set(qn("w:val"), "superscript")
        rpr.append(vert)
    run.append(rpr)
    text_element = OxmlElement("w:t")
    text_element.text = text
    run.append(text_element)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)
    return hyperlink


def add_text_with_note_links(paragraph, text: str, bookmark_counter: BookmarkCounter,
                             linked_notes: set[int], *, size: float = 10.5,
                             footnote_markers: bool = False) -> list[int]:
    found: list[int] = []
    cursor = 0
    for match in SUPERSCRIPT.finditer(text):
        if match.start() > cursor:
            run = paragraph.add_run(text[cursor:match.start()])
            set_font(run, size=size)
        number = int(match.group(0).translate(SUPERSCRIPT_MAP))
        if number in linked_notes:
            if footnote_markers:
                run = paragraph.add_run(f"[[FN{number:02d}]]")
                set_font(run, size=size - 2)
            else:
                start, end = add_bookmark(paragraph, f"ref_{number:02d}", bookmark_counter)
                paragraph._p.remove(start)
                paragraph._p.append(start)
                add_internal_hyperlink(paragraph, str(number), f"note_{number:02d}", superscript=True, size=size - 2)
                paragraph._p.append(end)
        else:
            run = paragraph.add_run(str(number))
            set_font(run, size=size - 2)
            run.font.superscript = True
        found.append(number)
        cursor = match.end()
    if cursor < len(text):
        run = paragraph.add_run(text[cursor:])
        set_font(run, size=size)
    return found


def define_proof_styles(doc: Document) -> None:
    styles = doc.styles
    normal = styles["Normal"]
    set_style_font(normal, zh=ZH_SERIF, latin=LATIN_SERIF, size=10.5)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.first_line_indent = Pt(21)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    normal.paragraph_format.line_spacing = Pt(17.5)
    set_keep_rules(normal)

    h1 = styles["Heading 1"]
    set_style_font(h1, zh=ZH_SERIF, latin=LATIN_SERIF, size=14, bold=True)
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1.paragraph_format.first_line_indent = Pt(0)
    h1.paragraph_format.space_before = Pt(18)
    h1.paragraph_format.space_after = Pt(9)
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.keep_together = True
    set_keep_rules(h1, keep_next=True)

    chapter_number = styles.add_style("Chapter Number", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(chapter_number, zh=ZH_SERIF, latin=LATIN_SERIF, size=16, bold=False)
    chapter_number.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    chapter_number.paragraph_format.space_before = Pt(45)
    chapter_number.paragraph_format.space_after = Pt(14)
    chapter_number.paragraph_format.keep_with_next = True

    chapter_title = styles.add_style("Chapter Title Chinese", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(chapter_title, zh=ZH_SERIF, latin=LATIN_SERIF, size=18, bold=True)
    chapter_title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    chapter_title.paragraph_format.space_before = Pt(0)
    chapter_title.paragraph_format.space_after = Pt(3)
    chapter_title.paragraph_format.keep_with_next = True

    epigraph = styles.add_style("Epigraph", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(epigraph, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    epigraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    epigraph.paragraph_format.left_indent = Pt(21)
    epigraph.paragraph_format.right_indent = Pt(21)
    epigraph.paragraph_format.first_line_indent = Pt(0)
    epigraph.paragraph_format.space_before = Pt(0)
    epigraph.paragraph_format.space_after = Pt(3)
    epigraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    epigraph.paragraph_format.line_spacing = Pt(15)

    attribution = styles.add_style("Epigraph Attribution", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(attribution, zh=ZH_SERIF, latin=LATIN_SERIF, size=9)
    attribution.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    attribution.paragraph_format.left_indent = Pt(21)
    attribution.paragraph_format.right_indent = Pt(21)
    attribution.paragraph_format.space_before = Pt(3)
    attribution.paragraph_format.space_after = Pt(16)

    endnote = styles.add_style("Endnote Text", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(endnote, zh=ZH_SERIF, latin=LATIN_SERIF, size=9)
    endnote.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    endnote.paragraph_format.left_indent = Pt(18)
    endnote.paragraph_format.first_line_indent = Pt(-18)
    endnote.paragraph_format.space_before = Pt(0)
    endnote.paragraph_format.space_after = Pt(2)
    endnote.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    endnote.paragraph_format.line_spacing = Pt(13.5)
    set_keep_rules(endnote)


def define_review_styles(doc: Document) -> None:
    styles = doc.styles
    normal = styles["Normal"]
    set_style_font(normal, zh=ZH_SERIF, latin=LATIN_SERIF, size=10)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    normal.paragraph_format.line_spacing = Pt(15.5)
    set_keep_rules(normal)

    for name, size in (("Title", 22), ("Heading 1", 15), ("Heading 2", 12)):
        style = styles[name]
        set_style_font(style, zh=ZH_SANS, latin=LATIN_SERIF, size=size, bold=True)
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(7)
        style.paragraph_format.keep_with_next = True
        set_keep_rules(style, keep_next=True)

    metadata = styles.add_style("Review Metadata", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(metadata, zh=ZH_SANS, latin=LATIN_SERIF, size=9, color=GRAY)
    metadata.paragraph_format.space_after = Pt(3)

    label = styles.add_style("Segment Label", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(label, zh=ZH_SANS, latin=LATIN_SERIF, size=8.5, bold=True, color=GRAY)
    label.paragraph_format.space_before = Pt(7)
    label.paragraph_format.space_after = Pt(2)
    label.paragraph_format.keep_with_next = True

    source = styles.add_style("Source Text", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(source, zh=ZH_SERIF, latin=LATIN_SERIF, size=8.5, color=RGBColor(50, 50, 50))
    source.paragraph_format.left_indent = Pt(8)
    source.paragraph_format.right_indent = Pt(8)
    source.paragraph_format.space_before = Pt(0)
    source.paragraph_format.space_after = Pt(3)
    source.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    source.paragraph_format.line_spacing = Pt(12.5)

    target = styles.add_style("Target Text", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(target, zh=ZH_SERIF, latin=LATIN_SERIF, size=10)
    target.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    target.paragraph_format.first_line_indent = Pt(20)
    target.paragraph_format.space_before = Pt(0)
    target.paragraph_format.space_after = Pt(5)
    target.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    target.paragraph_format.line_spacing = Pt(15.5)


def add_review_cover(doc: Document) -> None:
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(55)
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("《中国外交部的崛起》")
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(7)
    run = subtitle.add_run("第一章双语审校稿")
    set_font(run, zh=ZH_SANS, size=16, bold=True)
    status = doc.add_paragraph(style="Review Metadata")
    status.alignment = WD_ALIGN_PARAGRAPH.CENTER
    status.add_run("首轮译稿 · 章级门禁待审")
    doc.add_paragraph().paragraph_format.space_after = Pt(24)
    for text in (
        "书名：China’s Rising Foreign Ministry: Practices and Representations of Assertive Diplomacy",
        "作者：Dylan M. H. Loh（骆明辉）",
        "底本：单一 DOCX 权威源；转换噪声已在规范化层校正，原始文本保留",
        "范围：第一章；142 个抽取片段，其中 130 个可译片段、12 个运行页眉排除",
        "用法：按片段编号核对原文与译文；术语和疑问分别见 terminology.xlsx 与 issues.xlsx",
    ):
        p = doc.add_paragraph(style="Review Metadata")
        p.paragraph_format.left_indent = Pt(17)
        p.paragraph_format.right_indent = Pt(17)
        p.add_run(text)
    doc.add_page_break()


def build_review(groups: list[SegmentGroup], output_path: Path) -> None:
    doc = Document()
    configure_page(doc, review=True)
    define_review_styles(doc)
    add_page_number(doc.sections[0].footer)
    add_review_cover(doc)
    heading = doc.add_paragraph(style="Heading 1")
    heading.add_run("第一章　中国外交政策、外交部的角色与“实践转向”")
    for group in groups:
        if group.ids[0] in {"ch01-s0001", "ch01-s0002", "ch01-s0003"}:
            continue
        if group.ids[0].startswith("ch01-n") and group.ids[0] == "ch01-n0001":
            doc.add_page_break()
            doc.add_paragraph("章末注释", style="Heading 1")
        label = doc.add_paragraph(style="Segment Label")
        label.add_run(f"{' + '.join(group.ids)}  ·  {group.kind}")
        source = doc.add_paragraph(style="Source Text")
        source.add_run(group.source)
        set_paragraph_shading(source, LIGHT_GRAY)
        target = doc.add_paragraph(style="Target Text")
        add_text_with_note_links(target, group.target, BookmarkCounter(), set(), size=10)
    doc.core_properties.title = "《中国外交部的崛起》第一章双语审校稿"
    doc.core_properties.subject = "首章试译与逐段审校"
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)


def parse_note_number(text: str) -> tuple[int, str]:
    match = re.match(r"^(\d+)\.\s*(.*)$", text, flags=re.S)
    if not match:
        raise ValueError(f"endnote missing number: {text[:80]}")
    return int(match.group(1)), match.group(2)


def build_proof(groups: list[SegmentGroup], output_path: Path) -> dict[str, object]:
    doc = Document()
    configure_page(doc, review=False)
    define_proof_styles(doc)
    add_page_number(doc.sections[0].footer)
    note_groups = [group for group in groups if group.ids[0].startswith("ch01-n")]
    note_numbers = {parse_note_number(group.target)[0] for group in note_groups}
    bookmark_counter = BookmarkCounter()
    note_references: list[int] = []

    doc.add_paragraph("第一章", style="Chapter Number")
    doc.add_paragraph("中国外交政策、外交部的角色", style="Chapter Title Chinese")
    final_title = doc.add_paragraph("与“实践转向”", style="Chapter Title Chinese")
    final_title.paragraph_format.space_after = Pt(22)

    group_by_first_id = {group.ids[0]: group for group in groups}
    for segment_id in ("ch01-s0004", "ch01-s0005"):
        p = doc.add_paragraph(style="Epigraph")
        note_references.extend(add_text_with_note_links(
            p, group_by_first_id[segment_id].target, bookmark_counter, note_numbers,
            size=9.5, footnote_markers=True,
        ))
    attribution = doc.add_paragraph(style="Epigraph Attribution")
    note_references.extend(
        add_text_with_note_links(
            attribution,
            group_by_first_id["ch01-s0006"].target,
            bookmark_counter,
            note_numbers,
            size=9,
            footnote_markers=True,
        )
    )

    skip = {"ch01-s0001", "ch01-s0002", "ch01-s0003", "ch01-s0004", "ch01-s0005", "ch01-s0006"}
    for group in groups:
        if group.ids[0] in skip or group.ids[0].startswith("ch01-n"):
            continue
        if group.kind == "heading":
            p = doc.add_paragraph(style="Heading 1")
            note_references.extend(add_text_with_note_links(
                p, group.target, bookmark_counter, note_numbers,
                size=14, footnote_markers=True,
            ))
        else:
            p = doc.add_paragraph(style="Normal")
            note_references.extend(
                add_text_with_note_links(
                    p, group.target, bookmark_counter, note_numbers,
                    size=10.5, footnote_markers=True,
                )
            )
    note_ids: list[int] = []
    note_texts: dict[int, str] = {}
    for group in note_groups:
        number, text = parse_note_number(group.target)
        note_ids.append(number)
        note_texts[number] = text

    doc.core_properties.title = "《中国外交部的崛起》第一章中文清样"
    doc.core_properties.subject = "首章试译清样，章级门禁待审"
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    footnote_report = apply_true_footnotes(output_path, output_path, note_texts)
    pagination_report = patch_footnotes(
        output_path,
        output_path,
        break_before_text="此外，我曾在智库中为一位外交官工作",
    )
    return {
        "note_placement": "true_footnotes",
        "note_references": sorted(set(note_references)),
        "note_ids": note_ids,
        "unmatched_note_references": sorted(set(note_references) - set(note_ids)),
        "unreferenced_notes": sorted(set(note_ids) - set(note_references)),
        **footnote_report,
        "pagination": pagination_report,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    parser.add_argument("--proof", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()

    rows = read_jsonl(args.segments)
    untranslated = [str(row["id"]) for row in rows if row.get("status") == "untranslated"]
    if untranslated:
        raise SystemExit(f"untranslated segments remain: {untranslated}")
    groups = segment_groups(rows)
    build_review(groups, args.review)
    proof_report = build_proof(groups, args.proof)
    report = {
        "style_system": "cn_social_science_pilot",
        "page_mm": [170, 240],
        "margins_mm": {"inner": 24, "outer": 19, "top": 20, "bottom": 22},
        "segments_total": len(rows),
        "semantic_groups": len(groups),
        "body_groups": sum(1 for group in groups if group.ids[0].startswith("ch01-s")),
        "source_endnote_groups": sum(1 for group in groups if group.ids[0].startswith("ch01-n")),
        **proof_report,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
