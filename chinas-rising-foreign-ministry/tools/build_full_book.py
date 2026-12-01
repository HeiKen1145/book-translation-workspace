from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

from apply_true_footnotes import apply_true_footnotes


ZH_SERIF = "Noto Serif SC"
ZH_SANS = "Noto Sans SC"
LATIN_SERIF = "Times New Roman"
BLACK = RGBColor(0, 0, 0)
GRAY = RGBColor(90, 90, 90)
LIGHT_GRAY = "F3F3F3"
SUPERSCRIPT = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
SUPERSCRIPT_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")

PART_ORDER = [
    "front",
    "introduction",
    "1",
    "2",
    "3",
    "4",
    "5",
    "conclusion",
    "appendix-a",
    "appendix-b",
    "references",
    "index",
]

CHAPTER_META = {
    "introduction": (
        "导论",
        "中国外交部与外交官为何\n至关重要（比我们以为的更重要）",
        {"intro-s0001", "intro-s0002", "intro-s0003"},
    ),
    "1": (
        "第一章",
        "中国外交政策、外交部的角色\n与“实践转向”",
        {"ch01-s0001", "ch01-s0002", "ch01-s0003"},
    ),
    "2": ("第二章", "外交地位的上升", {"ch02-s0001", "ch02-s0002"}),
    "3": ("第三章", "中国的外交场域", {"ch03-s0001", "ch03-s0002"}),
    "4": ("第四章", "制度惯习与外交部的身份效应", {"ch04-s0001", "ch04-s0002"}),
    "5": ("第五章", "中国的推特外交", {"ch05-s0001", "ch05-s0002"}),
    "conclusion": ("结论", "强势性的表现与“战狼”", {"concl-s0001", "concl-s0002"}),
    "appendix-a": (
        "附录A",
        "中国在东南亚的合作行为与\n强势行为实例",
        {"appa-s0001", "appa-s0002", "appa-s0003"},
    ),
    "appendix-b": ("附录B", "受访者概况", {"appb-s0001", "appb-s0002"}),
}

EPIGRAPH_IDS = {
    "1": {"ch01-s0004", "ch01-s0005", "ch01-s0006"},
    "2": {"ch02-s0003", "ch02-s0004", "ch02-s0005"},
}


@dataclass
class SegmentGroup:
    rows: list[dict]

    @property
    def ids(self) -> list[str]:
        return [str(row["id"]) for row in self.rows]

    @property
    def first_id(self) -> str:
        return self.ids[0]

    @property
    def chapter(self) -> str:
        return str(self.rows[0]["chapter"])

    @property
    def kind(self) -> str:
        return str(self.rows[0]["kind"])

    @property
    def source(self) -> str:
        return smart_source_join(
            [str(row.get("normalized_text") or row.get("source_text", "")) for row in self.rows]
        )

    @property
    def target(self) -> str:
        return "".join(str(row.get("target_text", "")) for row in self.rows)

    @property
    def assets(self) -> list[str]:
        result: list[str] = []
        for row in self.rows:
            result.extend(str(item) for item in row.get("assets", []))
        return result

    @property
    def locator(self) -> dict:
        return dict(self.rows[0].get("source_locator", {}))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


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


def make_groups(rows: list[dict]) -> list[SegmentGroup]:
    active = [row for row in rows if row.get("status") != "excluded"]
    by_id = {str(row["id"]): row for row in active}
    carried_by: dict[str, list[dict]] = defaultdict(list)
    for row in active:
        for note in row.get("notes", []):
            if str(note).startswith("translation_carried_by:"):
                carried_by[str(note).split(":", 1)[1]].append(row)
    consumed: set[str] = set()
    groups: list[SegmentGroup] = []
    for row in active:
        row_id = str(row["id"])
        if row_id in consumed:
            continue
        if any(str(note).startswith("translation_carried_by:") for note in row.get("notes", [])):
            continue
        members = [row]
        consumed.add(row_id)
        cursor = row
        while cursor.get("continues_in"):
            next_id = str(cursor["continues_in"])
            if next_id not in by_id or next_id in consumed:
                break
            cursor = by_id[next_id]
            members.append(cursor)
            consumed.add(next_id)
        for carried in carried_by.get(row_id, []):
            carried_id = str(carried["id"])
            if carried_id not in consumed:
                members.append(carried)
                consumed.add(carried_id)
        groups.append(SegmentGroup(members))
    return groups


def set_font(
    run,
    *,
    zh: str = ZH_SERIF,
    latin: str = LATIN_SERIF,
    size: float | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
    color: RGBColor = BLACK,
) -> None:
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


def set_style_font(
    style,
    *,
    zh: str,
    latin: str,
    size: float,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = BLACK,
) -> None:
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


def set_outline_level(style, level: int) -> None:
    ppr = style._element.get_or_add_pPr()
    outline = ppr.find(qn("w:outlineLvl"))
    if outline is None:
        outline = OxmlElement("w:outlineLvl")
        ppr.append(outline)
    outline.set(qn("w:val"), str(level))


def set_keep_rules(style, *, keep_next: bool = False, widow: bool = True) -> None:
    ppr = style._element.get_or_add_pPr()
    if keep_next and ppr.find(qn("w:keepNext")) is None:
        ppr.append(OxmlElement("w:keepNext"))
    if widow and ppr.find(qn("w:widowControl")) is None:
        ppr.append(OxmlElement("w:widowControl"))


def set_paragraph_shading(paragraph, fill: str) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    shd = ppr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        ppr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_update_fields(doc: Document) -> None:
    settings = doc.settings._element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


def configure_section(section, *, front: bool = False, restart_page: bool = False) -> None:
    section.page_width = Mm(170)
    section.page_height = Mm(240)
    section.top_margin = Mm(20)
    section.bottom_margin = Mm(22)
    section.left_margin = Mm(24)
    section.right_margin = Mm(19)
    section.header_distance = Mm(9)
    section.footer_distance = Mm(11)
    section.different_first_page_header_footer = True
    pg_num = section._sectPr.find(qn("w:pgNumType"))
    if pg_num is None:
        pg_num = OxmlElement("w:pgNumType")
        section._sectPr.append(pg_num)
    pg_num.set(qn("w:fmt"), "lowerRoman" if front else "decimal")
    if restart_page:
        pg_num.set(qn("w:start"), "1")
    elif qn("w:start") in pg_num.attrib:
        del pg_num.attrib[qn("w:start")]


def configure_document(doc: Document) -> None:
    configure_section(doc.sections[0], front=True, restart_page=True)
    settings = doc.settings._element
    if settings.find(qn("w:mirrorMargins")) is None:
        settings.append(OxmlElement("w:mirrorMargins"))
    set_update_fields(doc)


def add_page_number(footer, *, size: float = 8.5) -> None:
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    for kind, value in (
        ("fldChar", "begin"),
        ("instrText", " PAGE "),
        ("fldChar", "separate"),
        ("text", "1"),
        ("fldChar", "end"),
    ):
        run = p.add_run()
        if kind == "fldChar":
            node = OxmlElement("w:fldChar")
            node.set(qn("w:fldCharType"), value)
        elif kind == "instrText":
            node = OxmlElement("w:instrText")
            node.set(qn("xml:space"), "preserve")
            node.text = value
        else:
            node = OxmlElement("w:t")
            node.text = value
        run._r.append(node)
        set_font(run, size=size, color=GRAY)


def add_toc_field(doc: Document) -> None:
    p = doc.add_paragraph(style="TOC Body")
    p.paragraph_format.first_line_indent = Pt(0)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\h \\z \\u '
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "目录将在文档打开或导出时自动更新"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, placeholder, end):
        run = p.add_run()
        run._r.append(node)
        set_font(run, size=10)


def add_toc(doc: Document, toc_json: Path | None) -> int:
    if toc_json is None or not toc_json.exists():
        add_toc_field(doc)
        return 0
    # Keep a real Word TOC field even when a static page-number map is supplied.
    # The static entries make the PDF deterministic; the field keeps the DOCX
    # navigable and updateable in Word.
    add_toc_field(doc)
    entries = json.loads(toc_json.read_text(encoding="utf-8"))
    for entry in entries:
        level = int(entry.get("level", 1))
        p = doc.add_paragraph(style="TOC Body")
        p.paragraph_format.left_indent = Pt(12 if level > 1 else 0)
        p.paragraph_format.right_indent = Pt(0)
        tabs = p.paragraph_format.tab_stops
        tabs.add_tab_stop(Mm(119), alignment=2, leader=1)
        run = p.add_run(str(entry["title"]))
        set_font(run, size=9.3 if level > 1 else 10, bold=level == 1)
        p.add_run("\t")
        page_run = p.add_run(str(entry["page"]))
        set_font(page_run, size=9.3 if level > 1 else 10)
    return len(entries)


def define_book_styles(doc: Document) -> None:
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

    title = styles["Title"]
    set_style_font(title, zh=ZH_SERIF, latin=LATIN_SERIF, size=24, bold=True)
    title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(0)
    title.paragraph_format.space_after = Pt(12)

    h1 = styles["Heading 1"]
    set_style_font(h1, zh=ZH_SERIF, latin=LATIN_SERIF, size=18, bold=True)
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1.paragraph_format.first_line_indent = Pt(0)
    h1.paragraph_format.space_before = Pt(0)
    h1.paragraph_format.space_after = Pt(22)
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.keep_together = True
    set_outline_level(h1, 0)
    set_keep_rules(h1, keep_next=True)

    chapter_title = styles.add_style("Chapter Title Chinese", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(chapter_title, zh=ZH_SERIF, latin=LATIN_SERIF, size=18, bold=True)
    chapter_title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    chapter_title.paragraph_format.first_line_indent = Pt(0)
    chapter_title.paragraph_format.space_before = Pt(0)
    chapter_title.paragraph_format.space_after = Pt(22)
    chapter_title.paragraph_format.keep_with_next = True
    chapter_title.paragraph_format.keep_together = True
    set_outline_level(chapter_title, 0)
    set_keep_rules(chapter_title, keep_next=True)

    part_title = styles.add_style("Part Title", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(part_title, zh=ZH_SERIF, latin=LATIN_SERIF, size=18, bold=True)
    part_title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    part_title.paragraph_format.first_line_indent = Pt(0)
    part_title.paragraph_format.space_before = Pt(45)
    part_title.paragraph_format.space_after = Pt(22)
    part_title.paragraph_format.keep_with_next = True
    part_title.paragraph_format.keep_together = True
    set_outline_level(part_title, 0)
    set_keep_rules(part_title, keep_next=True)

    h2 = styles["Heading 2"]
    set_style_font(h2, zh=ZH_SERIF, latin=LATIN_SERIF, size=14, bold=True)
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h2.paragraph_format.first_line_indent = Pt(0)
    h2.paragraph_format.space_before = Pt(18)
    h2.paragraph_format.space_after = Pt(9)
    h2.paragraph_format.keep_with_next = True
    h2.paragraph_format.keep_together = True
    set_outline_level(h2, 1)
    set_keep_rules(h2, keep_next=True)

    chapter_number = styles.add_style("Chapter Number", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(chapter_number, zh=ZH_SERIF, latin=LATIN_SERIF, size=16)
    chapter_number.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    chapter_number.paragraph_format.space_before = Pt(45)
    chapter_number.paragraph_format.space_after = Pt(14)
    chapter_number.paragraph_format.keep_with_next = True

    epigraph = styles.add_style("Epigraph", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(epigraph, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    epigraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    epigraph.paragraph_format.left_indent = Pt(21)
    epigraph.paragraph_format.right_indent = Pt(21)
    epigraph.paragraph_format.first_line_indent = Pt(0)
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

    quote = styles.add_style("Block Quotation", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(quote, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    quote.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    quote.paragraph_format.left_indent = Pt(21)
    quote.paragraph_format.right_indent = Pt(21)
    quote.paragraph_format.first_line_indent = Pt(0)
    quote.paragraph_format.space_before = Pt(5)
    quote.paragraph_format.space_after = Pt(5)
    quote.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    quote.paragraph_format.line_spacing = Pt(15)

    caption = styles.add_style("Book Caption", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(caption, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.first_line_indent = Pt(0)
    caption.paragraph_format.space_before = Pt(5)
    caption.paragraph_format.space_after = Pt(9)
    caption.paragraph_format.keep_with_next = False
    caption.paragraph_format.keep_together = True

    bibliography = styles.add_style("Bibliography", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(bibliography, zh=ZH_SERIF, latin=LATIN_SERIF, size=9)
    bibliography.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    bibliography.paragraph_format.left_indent = Pt(18)
    bibliography.paragraph_format.first_line_indent = Pt(-18)
    bibliography.paragraph_format.space_after = Pt(2)
    bibliography.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    bibliography.paragraph_format.line_spacing = Pt(13)

    front_center = styles.add_style("Front Center", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(front_center, zh=ZH_SERIF, latin=LATIN_SERIF, size=10)
    front_center.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    front_center.paragraph_format.first_line_indent = Pt(0)
    front_center.paragraph_format.space_after = Pt(7)

    front_body = styles.add_style("Front Body", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(front_body, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    front_body.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    front_body.paragraph_format.first_line_indent = Pt(19)
    front_body.paragraph_format.space_after = Pt(3)
    front_body.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    front_body.paragraph_format.line_spacing = Pt(15)

    copyright_style = styles.add_style("Copyright", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(copyright_style, zh=ZH_SERIF, latin=LATIN_SERIF, size=8.5)
    copyright_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    copyright_style.paragraph_format.first_line_indent = Pt(0)
    copyright_style.paragraph_format.space_after = Pt(3)
    copyright_style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    copyright_style.paragraph_format.line_spacing = Pt(12)

    try:
        toc_heading = styles["TOC Heading"]
    except KeyError:
        toc_heading = styles.add_style("TOC Heading", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(toc_heading, zh=ZH_SERIF, latin=LATIN_SERIF, size=18, bold=True)
    toc_heading.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_heading.paragraph_format.space_before = Pt(28)
    toc_heading.paragraph_format.space_after = Pt(18)

    try:
        toc_body = styles["TOC Body"]
    except KeyError:
        toc_body = styles.add_style("TOC Body", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(toc_body, zh=ZH_SERIF, latin=LATIN_SERIF, size=10)
    toc_body.paragraph_format.first_line_indent = Pt(0)
    toc_body.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    toc_body.paragraph_format.line_spacing = Pt(16)

    index_entry = styles.add_style("Index Entry", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(index_entry, zh=ZH_SERIF, latin=LATIN_SERIF, size=8.5)
    index_entry.paragraph_format.left_indent = Pt(10)
    index_entry.paragraph_format.first_line_indent = Pt(-10)
    index_entry.paragraph_format.space_after = Pt(1)
    index_entry.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    index_entry.paragraph_format.line_spacing = Pt(11.5)


def define_review_styles(doc: Document) -> None:
    styles = doc.styles
    normal = styles["Normal"]
    set_style_font(normal, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    normal.paragraph_format.line_spacing = Pt(14.5)
    set_keep_rules(normal)
    for name, size in (("Title", 22), ("Heading 1", 15), ("Heading 2", 12)):
        style = styles[name]
        set_style_font(style, zh=ZH_SANS, latin=LATIN_SERIF, size=size, bold=True)
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(7)
        style.paragraph_format.keep_with_next = True
        set_keep_rules(style, keep_next=True)
    label = styles.add_style("Segment Label", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(label, zh=ZH_SANS, latin=LATIN_SERIF, size=8, bold=True, color=GRAY)
    label.paragraph_format.space_before = Pt(6)
    label.paragraph_format.space_after = Pt(2)
    label.paragraph_format.keep_with_next = True
    source = styles.add_style("Source Text", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(source, zh=ZH_SERIF, latin=LATIN_SERIF, size=8.2, color=RGBColor(50, 50, 50))
    source.paragraph_format.left_indent = Pt(8)
    source.paragraph_format.right_indent = Pt(8)
    source.paragraph_format.space_after = Pt(3)
    source.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    source.paragraph_format.line_spacing = Pt(12)
    target = styles.add_style("Target Text", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(target, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    target.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    target.paragraph_format.first_line_indent = Pt(19)
    target.paragraph_format.space_after = Pt(5)
    target.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    target.paragraph_format.line_spacing = Pt(14.5)


def add_text_with_footnotes(paragraph, text: str, local_to_global: dict[int, int], *, size: float) -> list[int]:
    referenced: list[int] = []
    cursor = 0
    for match in SUPERSCRIPT.finditer(text):
        if match.start() > cursor:
            run = paragraph.add_run(text[cursor : match.start()])
            set_font(run, size=size)
        local_number = int(match.group(0).translate(SUPERSCRIPT_MAP))
        if local_number in local_to_global:
            global_id = local_to_global[local_number]
            run = paragraph.add_run(f"[[FN{global_id:04d}]]")
            set_font(run, size=size - 2)
            referenced.append(global_id)
        else:
            run = paragraph.add_run(str(local_number))
            set_font(run, size=size - 2)
            run.font.superscript = True
        cursor = match.end()
    if cursor < len(text):
        run = paragraph.add_run(text[cursor:])
        set_font(run, size=size)
    return referenced


def parse_note(group: SegmentGroup) -> tuple[int, str]:
    match = re.match(r"^\s*(\d+)[.．]\s*(.*)$", group.target, flags=re.S)
    if match:
        return int(match.group(1)), match.group(2).strip()
    source_match = re.match(r"^\s*(\d+)[.．]\s*", group.source, flags=re.S)
    if source_match:
        return int(source_match.group(1)), group.target.strip()
    raise ValueError(f"endnote missing number: {group.first_id}: {group.target[:100]}")


def prepare_footnotes(groups_by_chapter: dict[str, list[SegmentGroup]]) -> tuple[dict[str, dict[int, int]], dict[int, str]]:
    local_maps: dict[str, dict[int, int]] = {}
    note_texts: dict[int, str] = {}
    next_id = 1
    for chapter in ("introduction", "1", "2", "3", "4", "5", "conclusion"):
        local_map: dict[int, int] = {}
        for group in groups_by_chapter[chapter]:
            if group.kind != "endnote":
                continue
            local_number, text = parse_note(group)
            if local_number in local_map:
                raise ValueError(f"duplicate note number in {chapter}: {local_number}")
            local_map[local_number] = next_id
            note_texts[next_id] = text
            next_id += 1
        local_maps[chapter] = local_map
    return local_maps, note_texts


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def set_cell_margins(cell, *, top: int = 70, start: int = 80, bottom: int = 70, end: int = 80) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_three_line_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge, val, size in (
        ("top", "single", "12"),
        ("left", "nil", "0"),
        ("bottom", "single", "12"),
        ("right", "nil", "0"),
        ("insideH", "single", "4"),
        ("insideV", "nil", "0"),
    ):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), val)
        node.set(qn("w:sz"), size)
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), "000000")
        borders.append(node)


def shade_cell(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def table_matrix(groups: list[SegmentGroup], table_number: int) -> list[list[str]]:
    cells = [
        group
        for group in groups
        if group.kind == "table_cell" and int(group.locator.get("table", -1)) == table_number
    ]
    if not cells:
        return []
    max_row = max(int(group.locator["row"]) for group in cells)
    max_col = max(int(group.locator["column"]) for group in cells)
    matrix = [["" for _ in range(max_col)] for _ in range(max_row)]
    for group in cells:
        matrix[int(group.locator["row"]) - 1][int(group.locator["column"]) - 1] = group.target
    return matrix


def add_book_table(doc: Document, matrix: list[list[str]], *, compact: bool = False) -> None:
    if not matrix:
        return
    table = doc.add_table(rows=len(matrix), cols=len(matrix[0]))
    table.autofit = False
    set_three_line_borders(table)
    widths = [Mm(27), Mm(50), Mm(50)] if len(matrix[0]) == 3 else [Mm(28), Mm(98)]
    for row_index, (row, values) in enumerate(zip(table.rows, matrix)):
        prevent_row_split(row)
        if row_index == 0:
            set_repeat_table_header(row)
        for column_index, (cell, value) in enumerate(zip(row.cells, values)):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            if column_index < len(widths):
                cell.width = widths[column_index]
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            paragraph.paragraph_format.first_line_indent = Pt(0)
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            paragraph.paragraph_format.line_spacing = Pt(11 if compact else 12)
            run = paragraph.add_run(value)
            set_font(run, size=8 if compact else 8.5, bold=row_index == 0)
            if row_index == 0:
                shade_cell(cell, "E7E7E7")


def add_abbreviation_table(doc: Document, groups: list[SegmentGroup]) -> None:
    pairs: list[tuple[str, str]] = []
    for table_number in (1, 2):
        matrix = table_matrix(groups, table_number)
        for row in matrix:
            if len(row) < 2 or not row[0]:
                continue
            pairs.append((row[0], row[1]))
    table = doc.add_table(rows=len(pairs) + 1, cols=2)
    table.autofit = False
    set_three_line_borders(table)
    headings = ("缩略语", "中文名称")
    for index, value in enumerate(headings):
        cell = table.rows[0].cells[index]
        shade_cell(cell, "E7E7E7")
        p = cell.paragraphs[0]
        p.paragraph_format.first_line_indent = Pt(0)
        run = p.add_run(value)
        set_font(run, size=9, bold=True)
    set_repeat_table_header(table.rows[0])
    for row, values in zip(table.rows[1:], pairs):
        prevent_row_split(row)
        for index, value in enumerate(values):
            cell = row.cells[index]
            cell.width = Mm(28 if index == 0 else 98)
            set_cell_margins(cell)
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            p.paragraph_format.line_spacing = Pt(12.5)
            run = p.add_run(value)
            set_font(run, size=9)


def figure_font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont:
    font_name = "msyhbd.ttc" if bold else "msyh.ttc"
    return ImageFont.truetype(str(Path("C:/Windows/Fonts") / font_name), size=size)


def draw_centered_label(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, *, size: int, bold: bool = False) -> None:
    font = figure_font(size, bold=bold)
    bbox = draw.multiline_textbbox((0, 0), text, font=font, spacing=7, align="center")
    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    x, y = xy
    pad_x, pad_y = 18, 10
    draw.rounded_rectangle(
        (x - width / 2 - pad_x, y - height / 2 - pad_y, x + width / 2 + pad_x, y + height / 2 + pad_y),
        radius=16,
        fill=(255, 255, 255, 238),
        outline=(70, 70, 70),
        width=2,
    )
    draw.multiline_text((x - width / 2, y - height / 2), text, font=font, fill=(20, 20, 20), spacing=7, align="center")


def create_figure_two(path: Path) -> None:
    width, height = 1800, 1700
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image, "RGBA")
    center = (900, 800)
    radii = [760, 620, 490, 365, 245, 135]
    fills = [(230, 230, 230, 255), (205, 205, 205, 255), (178, 178, 178, 255), (145, 145, 145, 255), (110, 110, 110, 255), (74, 74, 74, 255)]
    for radius, fill in zip(radii, fills):
        draw.ellipse((center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius), fill=fill, outline=(255, 255, 255), width=5)
    draw_centered_label(draw, center, "中共中央政治局常委会\n中央外事工作委员会", size=32, bold=True)
    draw_centered_label(draw, (900, 560), "外交部", size=42, bold=True)
    draw_centered_label(draw, (590, 655), "中央军委／解放军", size=32)
    draw_centered_label(draw, (1210, 655), "中共中央对外联络部", size=30)
    draw_centered_label(draw, (470, 945), "退休官员", size=34)
    draw_centered_label(draw, (1320, 945), "国有企业", size=34)
    draw_centered_label(draw, (900, 1230), "智库／重点高校／学者", size=34)
    draw_centered_label(draw, (900, 1510), "公众舆论", size=34)
    note_font = figure_font(30)
    note = "越接近核心，对外交的作用和影响越大"
    bbox = draw.textbbox((0, 0), note, font=note_font)
    draw.text(((width - (bbox[2] - bbox[0])) / 2, 55), note, font=note_font, fill=(55, 55, 55))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)


def add_picture(doc: Document, path: Path, *, width_mm: float = 105) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Pt(0)
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    paragraph.paragraph_format.line_spacing = 1
    paragraph.paragraph_format.keep_with_next = True
    paragraph.paragraph_format.keep_together = True
    run = paragraph.add_run()
    run.add_picture(str(path), width=Mm(width_mm))


def add_front_matter(doc: Document, groups: list[SegmentGroup], toc_json: Path | None) -> int:
    target = {group.first_id: group.target for group in groups}
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(70)
    p = doc.add_paragraph(style="Title")
    p.add_run(target["front-s0001"])
    p = doc.add_paragraph(style="Front Center")
    run = p.add_run("China’s Rising Foreign Ministry")
    set_font(run, size=11, italic=True)
    doc.add_page_break()

    p = doc.add_paragraph(style="TOC Heading")
    p.add_run(target["front-s0002"])
    p = doc.add_paragraph(style="Front Center")
    p.add_run(f"{target['front-s0003']}\n{target['front-s0004']}")
    title_author_pairs = [
        (("front-s0005",), "front-s0006"),
        (("front-s0007",), "front-s0008"),
        (("front-s0009", "front-s0010"), "front-s0011"),
        (("front-s0012",), "front-s0013"),
        (("front-s0014",), "front-s0015"),
        (("front-s0016",), "front-s0017"),
        (("front-s0018", "front-s0019"), "front-s0020"),
        (("front-s0021",), "front-s0022"),
        (("front-s0023",), "front-s0024"),
        (("front-s0025",), "front-s0026"),
        (("front-s0027",), "front-s0028"),
        (("front-s0029",), "front-s0030"),
        (("front-s0031",), "front-s0032"),
    ]
    for title_ids, author_id in title_author_pairs:
        p = doc.add_paragraph(style="Front Center")
        p.paragraph_format.space_before = Pt(3)
        run = p.add_run("".join(target[item] for item in title_ids))
        set_font(run, size=9.3, italic=True)
        p = doc.add_paragraph(style="Front Center")
        p.paragraph_format.space_after = Pt(4)
        run = p.add_run(target[author_id])
        set_font(run, size=8.7)
    p = doc.add_paragraph(style="Copyright")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(target["front-s0033"])
    doc.add_page_break()

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(48)
    p = doc.add_paragraph(style="Title")
    p.add_run(target["front-s0034"])
    p = doc.add_paragraph(style="Front Center")
    run = p.add_run(target["front-s0035"])
    set_font(run, size=15, bold=True)
    p.paragraph_format.space_after = Pt(30)
    p = doc.add_paragraph(style="Front Center")
    run = p.add_run(target["front-s0036"])
    set_font(run, size=13)
    p = doc.add_paragraph(style="Front Center")
    p.paragraph_format.space_before = Pt(45)
    p.add_run(target["front-s0037"])
    doc.add_page_break()

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(70)
    for segment_id in [f"front-s{number:04d}" for number in range(38, 52)]:
        p = doc.add_paragraph(style="Copyright")
        p.add_run(target[segment_id])
    p = doc.add_paragraph(style="Copyright")
    p.add_run(target["front-s0052"] + target["front-s0053"])
    doc.add_page_break()

    p = doc.add_paragraph(style="TOC Heading")
    p.add_run(target["front-s0054"])
    toc_entries = add_toc(doc, toc_json)
    doc.add_page_break()

    p = doc.add_paragraph(style="TOC Heading")
    p.add_run(target["front-s0056"])
    for number in range(57, 66):
        p = doc.add_paragraph(style="Front Body")
        p.add_run(target[f"front-s{number:04d}"])
    for number in range(66, 69):
        p = doc.add_paragraph(style="Front Center")
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.add_run(target[f"front-s{number:04d}"])
    doc.add_page_break()

    p = doc.add_paragraph(style="TOC Heading")
    p.add_run("缩略语表")
    add_abbreviation_table(doc, groups)
    return toc_entries


def add_chapter_opening(doc: Document, chapter: str) -> None:
    number, title, _ = CHAPTER_META[chapter]
    doc.add_paragraph(number, style="Chapter Number")
    p = doc.add_paragraph(style="Chapter Title Chinese")
    for index, line in enumerate(title.splitlines()):
        if index:
            p.add_run().add_break()
        p.add_run(line)


def add_index(doc: Document, index_json: Path | None) -> int:
    if index_json is None or not index_json.exists():
        p = doc.add_paragraph(style="Front Body")
        p.paragraph_format.first_line_indent = Pt(0)
        p.add_run("中文索引将在全书首次分页后据成书页码生成。")
        return 0
    # Keep a real INDEX field in the editable master alongside the static
    # index entries used for stable page references in the exported PDF.
    p = doc.add_paragraph(style="Index Entry")
    p.paragraph_format.first_line_indent = Pt(0)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' INDEX \\h \\c "1" '
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "索引字段"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, placeholder, end):
        run = p.add_run()
        run._r.append(node)
        set_font(run, size=8, color=GRAY)
    entries = json.loads(index_json.read_text(encoding="utf-8"))
    for entry in entries:
        p = doc.add_paragraph(style="Index Entry")
        pages = "、".join(str(page) for page in entry.get("pages", []))
        see = entry.get("see")
        text = str(entry["term"])
        if pages:
            text += "，" + pages
        if see:
            text += "（见“" + str(see) + "”）"
        # Add an XE field for the entry while retaining a deterministic static
        # label/page list in the body of the editable document.
        xe_begin = OxmlElement("w:fldChar")
        xe_begin.set(qn("w:fldCharType"), "begin")
        xe_begin.set(qn("w:dirty"), "true")
        xe_instr = OxmlElement("w:instrText")
        xe_instr.set(qn("xml:space"), "preserve")
        xe_instr.text = ' XE "' + str(entry["term"]).replace('"', "'") + '" '
        xe_end = OxmlElement("w:fldChar")
        xe_end.set(qn("w:fldCharType"), "end")
        for node in (xe_begin, xe_instr, xe_end):
            run = p.add_run()
            run._r.append(node)
            set_font(run, size=8, color=GRAY)
        p.add_run(text)
    return len(entries)


def add_chapter_content(
    doc: Document,
    chapter: str,
    groups: list[SegmentGroup],
    local_to_global: dict[int, int],
    media_dir: Path,
    figure_two_path: Path,
) -> list[int]:
    referenced: list[int] = []
    title_ids = CHAPTER_META[chapter][2]
    epigraph_ids = EPIGRAPH_IDS.get(chapter, set())
    processed_tables: set[int] = set()
    epigraph_sequence = [group for group in groups if group.first_id in epigraph_ids]
    for index, group in enumerate(epigraph_sequence):
        style = "Epigraph Attribution" if index == len(epigraph_sequence) - 1 else "Epigraph"
        p = doc.add_paragraph(style=style)
        referenced.extend(add_text_with_footnotes(p, group.target, local_to_global, size=9 if style.endswith("Attribution") else 9.5))

    for group in groups:
        if group.first_id in title_ids or group.first_id in epigraph_ids or group.kind == "endnote":
            continue
        if group.kind == "table_cell":
            table_number = int(group.locator["table"])
            if table_number in processed_tables:
                continue
            add_book_table(doc, table_matrix(groups, table_number), compact=chapter == "appendix-a")
            processed_tables.add(table_number)
            continue
        if group.assets:
            if group.first_id == "ch03-s0052":
                add_picture(doc, figure_two_path, width_mm=112)
            else:
                for asset in group.assets:
                    asset_path = media_dir / Path(asset).name
                    if asset_path.exists():
                        add_picture(doc, asset_path, width_mm=100)
            if group.target == "[Source figure]" or group.first_id == "ch03-s0052":
                continue
        if not group.target:
            continue
        if group.kind == "heading":
            p = doc.add_paragraph(style="Heading 2")
            referenced.extend(add_text_with_footnotes(p, group.target, local_to_global, size=14))
        elif group.kind == "quotation":
            p = doc.add_paragraph(style="Block Quotation")
            referenced.extend(add_text_with_footnotes(p, group.target, local_to_global, size=9.5))
        elif group.kind == "caption":
            p = doc.add_paragraph(style="Book Caption")
            referenced.extend(add_text_with_footnotes(p, group.target, local_to_global, size=9.5))
        elif chapter == "appendix-b":
            p = doc.add_paragraph(style="Normal")
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.left_indent = Pt(0)
            p.paragraph_format.space_after = Pt(4)
            referenced.extend(add_text_with_footnotes(p, group.target, local_to_global, size=10))
        else:
            p = doc.add_paragraph(style="Normal")
            referenced.extend(add_text_with_footnotes(p, group.target, local_to_global, size=10.5))
    return referenced


def add_simple_section(doc: Document, title: str, *, restart_page: bool = False) -> None:
    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_section(section, front=False, restart_page=restart_page)
    section.footer.is_linked_to_previous = True
    section.first_page_footer.is_linked_to_previous = True
    doc.add_paragraph(title, style="Chapter Number")
    p = doc.add_paragraph(style="Heading 1")
    p.add_run(title)


def build_book(
    rows: list[dict],
    output_path: Path,
    report_path: Path,
    media_dir: Path,
    figure_two_path: Path,
    toc_json: Path | None,
    index_json: Path | None,
) -> dict:
    groups = make_groups(rows)
    groups_by_chapter = {chapter: [group for group in groups if group.chapter == chapter] for chapter in PART_ORDER}
    local_maps, note_texts = prepare_footnotes(groups_by_chapter)
    if not figure_two_path.exists():
        create_figure_two(figure_two_path)

    doc = Document()
    configure_document(doc)
    define_book_styles(doc)
    add_page_number(doc.sections[0].footer)
    toc_entries = add_front_matter(doc, groups_by_chapter["front"], toc_json)

    all_references: list[int] = []
    for chapter_index, chapter in enumerate(("introduction", "1", "2", "3", "4", "5", "conclusion", "appendix-a", "appendix-b")):
        section = doc.add_section(WD_SECTION.ODD_PAGE)
        configure_section(section, front=False, restart_page=chapter_index == 0)
        section.footer.is_linked_to_previous = True
        section.first_page_footer.is_linked_to_previous = True
        add_chapter_opening(doc, chapter)
        all_references.extend(
            add_chapter_content(
                doc,
                chapter,
                groups_by_chapter[chapter],
                local_maps.get(chapter, {}),
                media_dir,
                figure_two_path,
            )
        )

    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_section(section, front=False)
    section.footer.is_linked_to_previous = True
    doc.add_paragraph("参考文献", style="Part Title")
    for group in groups_by_chapter["references"]:
        if group.kind == "heading" or not group.target:
            continue
        p = doc.add_paragraph(style="Bibliography")
        p.add_run(group.target)

    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_section(section, front=False)
    section.footer.is_linked_to_previous = True
    doc.add_paragraph("索引", style="Part Title")
    index_entries = add_index(doc, index_json)

    expected = set(note_texts)
    reference_counts = Counter(all_references)
    missing = sorted(expected - set(reference_counts))
    duplicates = sorted(note_id for note_id, count in reference_counts.items() if count != 1)
    extra = sorted(set(reference_counts) - expected)
    if missing or duplicates or extra:
        raise ValueError(f"footnote mismatch: missing={missing}, duplicates={duplicates}, extra={extra}")

    doc.core_properties.title = "《崛起中的中国外交部：强势外交的实践与表征》中文全译本"
    doc.core_properties.subject = "中文社科专著排版母版"
    doc.core_properties.author = "Dylan M. H. Loh（骆明辉）"
    doc.core_properties.last_modified_by = ""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    footnote_report = apply_true_footnotes(output_path, output_path, note_texts)
    report = {
        "style_system": "cn_social_science_frozen_v1",
        "page_mm": [170, 240],
        "margins_mm": {"inner": 24, "outer": 19, "top": 20, "bottom": 22},
        "segments": len(rows),
        "semantic_groups": len(groups),
        "footnotes": len(note_texts),
        "footnote_numbering": "continuous_1_to_171",
        "footnote_pagination": "keepLines on every footnote paragraph",
        "index_entries": index_entries,
        "toc_entries": toc_entries,
        "figure_two": str(figure_two_path),
        **footnote_report,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def build_review(rows: list[dict], output_path: Path) -> dict:
    groups = make_groups(rows)
    doc = Document()
    configure_document(doc)
    configure_section(doc.sections[0], front=False, restart_page=True)
    define_review_styles(doc)
    add_page_number(doc.sections[0].footer)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(55)
    p = doc.add_paragraph(style="Title")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run("《崛起中的中国外交部》")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("全书双语审校稿")
    set_font(run, zh=ZH_SANS, size=16, bold=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("原文与译文逐段对应；章末尾注按原书分组保留")
    set_font(run, zh=ZH_SANS, size=9, color=GRAY)
    doc.add_page_break()

    current_chapter = None
    for group in groups:
        if group.chapter == "index" and group.kind == "index_entry":
            continue
        if group.chapter != current_chapter:
            current_chapter = group.chapter
            p = doc.add_paragraph(style="Heading 1")
            label = CHAPTER_META.get(current_chapter, (current_chapter, "", set()))[0]
            if current_chapter == "front":
                label = "书前部分"
            elif current_chapter == "references":
                label = "参考文献"
            elif current_chapter == "index":
                label = "索引（中文重建）"
            p.add_run(label)
        label = doc.add_paragraph(style="Segment Label")
        label.add_run(f"{' + '.join(group.ids)} · {group.kind} · {group.rows[0].get('status', '')}")
        source = doc.add_paragraph(style="Source Text")
        source.add_run(group.source)
        set_paragraph_shading(source, LIGHT_GRAY)
        target = doc.add_paragraph(style="Target Text")
        target.add_run(group.target or "［排版时不重复／保留原文］")
    doc.core_properties.title = "《崛起中的中国外交部》全书双语审校稿"
    doc.core_properties.subject = "全书逐段翻译审校"
    doc.core_properties.author = "Dylan M. H. Loh（骆明辉）"
    doc.core_properties.last_modified_by = ""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    return {"semantic_groups": len(groups), "output": str(output_path)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", type=Path, required=True)
    parser.add_argument("--book", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--media-dir", type=Path, required=True)
    parser.add_argument("--figure-two", type=Path, required=True)
    parser.add_argument("--toc-json", type=Path)
    parser.add_argument("--index-json", type=Path)
    args = parser.parse_args()

    rows = read_jsonl(args.segments)
    untranslated = [str(row["id"]) for row in rows if row.get("status") == "untranslated"]
    if untranslated:
        raise SystemExit(f"untranslated segments remain: {untranslated}")
    report = build_book(
        rows,
        args.book,
        args.report,
        args.media_dir,
        args.figure_two,
        args.toc_json,
        args.index_json,
    )
    report["review"] = build_review(rows, args.review)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
