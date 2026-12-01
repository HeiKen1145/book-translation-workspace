from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import (
    WD_ALIGN_PARAGRAPH,
    WD_LINE_SPACING,
    WD_TAB_ALIGNMENT,
    WD_TAB_LEADER,
)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from apply_true_footnotes import apply_true_footnotes
from enforce_footnote_pagination import patch_footnotes
from frozen_layout import (
    GRAY,
    LATIN_SERIF,
    ZH_SANS,
    ZH_SERIF,
    add_page_number,
    configure_page,
    define_proof_styles,
    set_font,
    set_style_font,
)


MARKER = re.compile(r"\[\[FN(\d{4})\]\]")
CHAPTER_ORDER = ["introduction", *[str(value) for value in range(1, 12)], "conclusion", "acknowledgements"]
CHINESE_CHAPTER_NUMBERS = {
    "1": "一", "2": "二", "3": "三", "4": "四", "5": "五", "6": "六",
    "7": "七", "8": "八", "9": "九", "10": "十", "11": "十一",
}

CHINESE_DIGITS = "零一二三四五六七八九"


def chinese_integer(value: int) -> str:
    """Render positive chapter numbers without imposing a book-specific limit."""
    if not 0 < value < 100:
        return str(value)
    if value < 10:
        return CHINESE_DIGITS[value]
    tens, ones = divmod(value, 10)
    prefix = "十" if tens == 1 else CHINESE_DIGITS[tens] + "十"
    return prefix if ones == 0 else prefix + CHINESE_DIGITS[ones]


def is_part_chapter(chapter: str, rows: list[dict[str, object]]) -> bool:
    # Converter-derived regulatory PDFs store each part title as a dedicated
    # ``chapter_title`` row followed by ordinary section headings and prose.
    # Treat that shape as a normal chapter opening so the complete part title
    # is not accidentally concatenated with the entire body as a TOC label.
    if rows and rows[0].get("kind") == "chapter_title":
        return False
    if chapter in {"part-1", "part-2", "part-3", "part-4"}:
        return True
    if len(rows) < 2 or any(row.get("kind") != "heading" for row in rows):
        return False
    return bool(re.fullmatch(r"第[一二三四五六七八九十]+部", str(rows[0].get("target_text", ""))))


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def clean_key(text: str) -> str:
    text = (text or "").replace("\u00ad", "")
    return re.sub(r"\s+", " ", text).strip()


def read_media(path: Path | None) -> dict[str, dict[str, object]]:
    if path is None:
        return {}
    rows = read_jsonl(path)
    result: dict[str, dict[str, object]] = {}
    for asset in rows:
        if not str(asset.get("disposition", "")).startswith("include:"):
            continue
        for reference in asset.get("references", []):
            if not isinstance(reference, dict):
                continue
            caption = clean_key(str(reference.get("caption_source", "")))
            if caption:
                if caption in result:
                    raise ValueError(f"Duplicate media caption mapping: {caption}")
                result[caption] = asset
    return result


def read_terms(path: Path | None) -> list[dict[str, object]]:
    if path is None:
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Index terms must be a JSON list")
    ids = [str(item["id"]) for item in data]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate index term ids")
    return data


def read_map(path: Path | None) -> list[dict[str, object]]:
    if path is None:
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Navigation map must be a JSON list: {path}")
    return data


def read_front_images(path: Path | None) -> list[dict[str, object]]:
    if path is None:
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Front-image manifest must be a JSON list: {path}")
    for item in data:
        image_path = Path(str(item.get("path", "")))
        if not image_path.exists():
            raise FileNotFoundError(image_path)
    return data


def clear_paragraph(paragraph) -> None:
    for child in list(paragraph._p):
        paragraph._p.remove(child)


def configure_section(section) -> None:
    section.page_width = Mm(170)
    section.page_height = Mm(240)
    section.top_margin = Mm(20)
    section.bottom_margin = Mm(22)
    section.left_margin = Mm(24)
    section.right_margin = Mm(19)
    section.header_distance = Mm(9)
    section.footer_distance = Mm(11)


def set_page_number_start(section, start: int | None = None) -> None:
    sect_pr = section._sectPr
    pg_num = sect_pr.find(qn("w:pgNumType"))
    if pg_num is None:
        pg_num = OxmlElement("w:pgNumType")
        sect_pr.append(pg_num)
    if start is None:
        pg_num.attrib.pop(qn("w:start"), None)
    else:
        pg_num.set(qn("w:start"), str(start))
    pg_num.set(qn("w:fmt"), "decimal")


def configure_body_footer(section, *, restart: int | None = None) -> None:
    configure_section(section)
    section.different_first_page_header_footer = True
    section.footer.is_linked_to_previous = False
    section.first_page_footer.is_linked_to_previous = False
    clear_paragraph(section.footer.paragraphs[0])
    clear_paragraph(section.first_page_footer.paragraphs[0])
    add_page_number(section.footer)
    set_page_number_start(section, restart)


def set_outline_level(style, level: int) -> None:
    ppr = style._element.get_or_add_pPr()
    outline = ppr.find(qn("w:outlineLvl"))
    if outline is None:
        outline = OxmlElement("w:outlineLvl")
        ppr.append(outline)
    outline.set(qn("w:val"), str(level))


def define_book_styles(doc: Document) -> None:
    define_proof_styles(doc)
    styles = doc.styles
    set_outline_level(styles["Chapter Title Chinese"], 0)
    set_outline_level(styles["Heading 1"], 1)

    # Subsection labels (for example, “（a）一般规则。”) are styled as
    # centered bold text but deliberately kept out of the PDF outline/TOC.
    # The publication TOC should list parts and numbered sections, not every
    # operative clause of the regulatory code.
    subheading = styles.add_style("Subheading Chinese", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(subheading, zh=ZH_SERIF, latin=LATIN_SERIF, size=11.5, bold=True)
    subheading.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subheading.paragraph_format.first_line_indent = Pt(0)
    subheading.paragraph_format.space_before = Pt(9)
    subheading.paragraph_format.space_after = Pt(4)
    subheading.paragraph_format.keep_with_next = True
    subheading.paragraph_format.keep_together = True

    title = styles.add_style("Book Title Chinese", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(title, zh=ZH_SERIF, latin=LATIN_SERIF, size=24, bold=True)
    title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(0)
    title.paragraph_format.space_after = Pt(15)

    subtitle = styles.add_style("Book Subtitle Chinese", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(subtitle, zh=ZH_SERIF, latin=LATIN_SERIF, size=16, bold=False)
    subtitle.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(42)

    author = styles.add_style("Book Author", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(author, zh=ZH_SERIF, latin=LATIN_SERIF, size=13)
    author.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    bibliographic = styles.add_style("Bibliographic Note", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(bibliographic, zh=ZH_SERIF, latin=LATIN_SERIF, size=9, color=GRAY)
    bibliographic.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    bibliographic.paragraph_format.first_line_indent = Pt(0)
    bibliographic.paragraph_format.space_after = Pt(5)
    bibliographic.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    bibliographic.paragraph_format.line_spacing = Pt(14)

    toc_heading = styles.add_style("Contents Heading", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(toc_heading, zh=ZH_SERIF, latin=LATIN_SERIF, size=18, bold=True)
    toc_heading.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_heading.paragraph_format.space_before = Pt(25)
    toc_heading.paragraph_format.space_after = Pt(20)

    toc1 = styles.add_style("TOC Chinese 1", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(toc1, zh=ZH_SERIF, latin=LATIN_SERIF, size=10.2)
    toc1.paragraph_format.first_line_indent = Pt(0)
    toc1.paragraph_format.space_before = Pt(0)
    toc1.paragraph_format.space_after = Pt(3.5)
    toc1.paragraph_format.tab_stops.add_tab_stop(
        Mm(122), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
    )

    toc2 = styles.add_style("TOC Chinese 2", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(toc2, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.2)
    toc2.paragraph_format.left_indent = Mm(7)
    toc2.paragraph_format.first_line_indent = Pt(0)
    toc2.paragraph_format.space_before = Pt(0)
    toc2.paragraph_format.space_after = Pt(2)
    toc2.paragraph_format.tab_stops.add_tab_stop(
        Mm(115), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
    )

    front_title = styles.add_style("Front Matter Title", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(front_title, zh=ZH_SERIF, latin=LATIN_SERIF, size=18, bold=True)
    front_title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    front_title.paragraph_format.space_before = Pt(45)
    front_title.paragraph_format.space_after = Pt(22)
    set_outline_level(front_title, 0)

    index_entry = styles.add_style("Index Entry Chinese", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(index_entry, zh=ZH_SERIF, latin=LATIN_SERIF, size=8.5)
    index_entry.paragraph_format.first_line_indent = Pt(0)
    index_entry.paragraph_format.space_before = Pt(0)
    index_entry.paragraph_format.space_after = Pt(0)
    index_entry.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    index_entry.paragraph_format.line_spacing = Pt(10.5)
    index_entry.paragraph_format.tab_stops.add_tab_stop(
        Mm(55), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
    )

    figure_image = styles.add_style("Figure Image Chinese", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(figure_image, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    figure_image.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    figure_image.paragraph_format.first_line_indent = Pt(0)
    figure_image.paragraph_format.space_before = Pt(7)
    figure_image.paragraph_format.space_after = Pt(4)
    figure_image.paragraph_format.keep_with_next = True
    figure_image.paragraph_format.keep_together = True

    figure_caption = styles.add_style("Figure Caption Chinese", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(figure_caption, zh=ZH_SERIF, latin=LATIN_SERIF, size=9.5)
    figure_caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    figure_caption.paragraph_format.first_line_indent = Pt(0)
    figure_caption.paragraph_format.space_before = Pt(0)
    figure_caption.paragraph_format.space_after = Pt(7)
    figure_caption.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    figure_caption.paragraph_format.line_spacing = Pt(14)
    figure_caption.paragraph_format.keep_together = True
    figure_caption.paragraph_format.keep_with_next = True


def add_figure(doc: Document, asset: dict[str, object], caption: str) -> None:
    candidate = asset.get("derivative_path") or asset.get("extracted_path")
    if not candidate:
        raise ValueError(f"Media asset has no usable path: {asset.get('asset_id')}")
    path = Path(str(candidate))
    if not path.exists():
        raise FileNotFoundError(path)
    width_px = int(asset.get("width_px") or 1)
    height_px = int(asset.get("height_px") or 1)
    max_width_mm = 122.0
    max_height_mm = 130.0
    ratio = width_px / height_px
    width_mm = max_width_mm
    height_mm = width_mm / ratio
    if height_mm > max_height_mm:
        height_mm = max_height_mm
        width_mm = height_mm * ratio
    paragraph = doc.add_paragraph(style="Figure Image Chinese")
    run = paragraph.add_run()
    shape = run.add_picture(str(path), width=Mm(width_mm), height=Mm(height_mm))
    alt = str(asset.get("alt_target") or caption or asset.get("asset_id") or "正文插图")
    shape._inline.docPr.set("descr", alt)
    shape._inline.docPr.set("title", str(asset.get("asset_id") or "正文插图"))


def add_update_fields_setting(doc: Document) -> None:
    settings = doc.settings._element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


def add_complex_field(paragraph, instruction: str, placeholder: str, *, hidden: bool = False) -> None:
    def field_run(kind: str | None = None, text: str | None = None, instruction_text: bool = False):
        run = OxmlElement("w:r")
        rpr = OxmlElement("w:rPr")
        fonts = OxmlElement("w:rFonts")
        fonts.set(qn("w:ascii"), LATIN_SERIF)
        fonts.set(qn("w:hAnsi"), LATIN_SERIF)
        fonts.set(qn("w:eastAsia"), ZH_SERIF)
        rpr.append(fonts)
        if hidden:
            rpr.append(OxmlElement("w:vanish"))
        run.append(rpr)
        if kind:
            element = OxmlElement("w:fldChar")
            element.set(qn("w:fldCharType"), kind)
            if kind == "begin":
                element.set(qn("w:dirty"), "true")
            run.append(element)
        elif instruction_text:
            element = OxmlElement("w:instrText")
            element.set(qn("xml:space"), "preserve")
            element.text = text
            run.append(element)
        else:
            element = OxmlElement("w:t")
            element.set(qn("xml:space"), "preserve")
            element.text = text
            run.append(element)
        return run

    paragraph._p.append(field_run(kind="begin"))
    paragraph._p.append(field_run(text=f" {instruction} ", instruction_text=True))
    paragraph._p.append(field_run(kind="separate"))
    paragraph._p.append(field_run(text=placeholder))
    paragraph._p.append(field_run(kind="end"))


def add_xe_field(paragraph, label: str) -> None:
    safe = label.replace('"', "'")
    add_complex_field(paragraph, f'XE "{safe}"', "", hidden=True)


def add_field_start(paragraph, instruction: str) -> None:
    begin_run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    begin_run._r.append(begin)
    instruction_run = paragraph.add_run()
    instruction_text = OxmlElement("w:instrText")
    instruction_text.set(qn("xml:space"), "preserve")
    instruction_text.text = f" {instruction} "
    instruction_run._r.append(instruction_text)
    separator_run = paragraph.add_run()
    separator = OxmlElement("w:fldChar")
    separator.set(qn("w:fldCharType"), "separate")
    separator_run._r.append(separator)


def add_field_end(paragraph) -> None:
    end_run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)


def add_linked_text(paragraph, text: str, anchor: str, *, size: float, bold: bool = False) -> None:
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
    if bold:
        rpr.append(OxmlElement("w:b"))
    run.append(rpr)
    value = OxmlElement("w:t")
    value.text = text
    run.append(value)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_toc_entry(paragraph, entry: dict[str, object]) -> None:
    level = int(entry["level"])
    size = 10.2 if level == 0 else 9.2
    add_linked_text(
        paragraph,
        str(entry["title"]),
        str(entry["bookmark"]),
        size=size,
        bold=level == 0,
    )
    tab_run = paragraph.add_run()
    tab_run._r.append(OxmlElement("w:tab"))
    add_linked_text(
        paragraph,
        str(entry["page"]),
        str(entry["bookmark"]),
        size=size,
    )


def add_index_entry(paragraph, entry: dict[str, object]) -> None:
    set_font(paragraph.add_run(str(entry["label"])), size=8.5)
    set_font(paragraph.add_run("　"), size=8.5)
    tab_run = paragraph.add_run()
    tab_run._r.append(OxmlElement("w:tab"))
    pages = list(entry.get("pages", []))
    for index, page in enumerate(pages):
        if index:
            set_font(paragraph.add_run("、"), size=8.5)
        add_linked_text(
            paragraph,
            str(page["page"]),
            str(page["bookmark"]),
            size=8.5,
        )


def add_bookmark(paragraph, name: str, bookmark_id: int) -> None:
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bookmark_id))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bookmark_id))
    paragraph._p.insert(0, end)
    paragraph._p.insert(0, start)


def term_hits(text: str, terms: list[dict[str, object]]) -> list[dict[str, object]]:
    clean = MARKER.sub("", text)
    hits = []
    for term in terms:
        aliases = [str(alias) for alias in term.get("aliases", [])]
        excludes = [str(alias) for alias in term.get("exclude_aliases", [])]
        candidate = clean
        for excluded in excludes:
            candidate = candidate.replace(excluded, "")
        if any(alias and alias in candidate for alias in aliases):
            hits.append(term)
    return hits


def add_index_markers(
    paragraph,
    *,
    text: str,
    chapter: str,
    segment_id: str,
    terms: list[dict[str, object]],
    chapter_counts: dict[tuple[str, str], int],
    total_counts: dict[str, int],
    bookmark_state: dict[str, int],
    occurrences: list[dict[str, object]],
) -> None:
    for term in term_hits(text, terms):
        term_id = str(term["id"])
        max_per_chapter = int(term.get("max_per_chapter", 1))
        if chapter_counts[(chapter, term_id)] >= max_per_chapter:
            continue
        max_total = int(term.get("max_total", 24))
        if total_counts[term_id] >= max_total:
            continue
        chapter_counts[(chapter, term_id)] += 1
        total_counts[term_id] += 1
        occurrence_no = total_counts[term_id]
        bookmark_name = f"idx_{term_id}_{occurrence_no:02d}"
        bookmark_state["value"] += 1
        add_bookmark(paragraph, bookmark_name, bookmark_state["value"])
        add_xe_field(paragraph, str(term["label"]))
        occurrences.append(
            {
                "term_id": term_id,
                "label": term["label"],
                "chapter": chapter,
                "segment_id": segment_id,
                "bookmark": bookmark_name,
                "snippet": MARKER.sub("", text)[:90],
            }
        )


def add_body_text(paragraph, text: str, *, size: float = 10.5) -> list[int]:
    references = [int(value) for value in MARKER.findall(text)]
    run = paragraph.add_run(text)
    set_font(run, size=size)
    return references


def add_title_page(
    doc: Document,
    *,
    title: str,
    author: str,
    source_title: str,
    source_author: str,
    source_note: str,
    apparatus_note: str,
) -> None:
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(62)
    if "：" in title:
        main_title, subtitle = title.split("：", 1)
    else:
        main_title, subtitle = title, ""
    doc.add_paragraph(main_title, style="Book Title Chinese")
    if subtitle:
        doc.add_paragraph(subtitle, style="Book Subtitle Chinese")
    doc.add_paragraph(author, style="Book Author")
    doc.add_page_break()

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(80)
    rows = [
        f"中文书名：{title}",
        f"原书书名：{source_title}",
        f"原著作者：{source_author}（{author}）",
        f"底本说明：{source_note}",
        f"学术装置：{apparatus_note}",
        "使用说明：本文件为个人研究用中文工作译本，不代替经版权方授权的正式出版物。",
    ]
    for value in rows:
        paragraph = doc.add_paragraph(style="Bibliographic Note")
        paragraph.paragraph_format.left_indent = Mm(18)
        paragraph.paragraph_format.right_indent = Mm(18)
        set_font(paragraph.add_run(value), size=9, color=GRAY)


def add_dedication(doc: Document, text: str) -> None:
    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_section(section)
    section.different_first_page_header_footer = True
    section.footer.is_linked_to_previous = False
    section.first_page_footer.is_linked_to_previous = False
    clear_paragraph(section.footer.paragraphs[0])
    clear_paragraph(section.first_page_footer.paragraphs[0])
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(78)
    paragraph = doc.add_paragraph(style="Book Author")
    paragraph.paragraph_format.left_indent = Mm(18)
    paragraph.paragraph_format.right_indent = Mm(18)
    set_font(paragraph.add_run(text), size=12)


def add_front_images(doc: Document, items: list[dict[str, object]]) -> list[str]:
    """Insert source-faithful front-matter plates, preserving spread order.

    A manifest item may set ``start_on_even`` for the left half of a two-page
    spread.  Chinese captions and translated legend notes stay searchable while
    the source raster remains unaltered for cartographic fidelity.
    """
    embedded: list[str] = []
    for index, item in enumerate(items):
        section_type = (
            WD_SECTION.EVEN_PAGE
            if bool(item.get("start_on_even"))
            else WD_SECTION.NEW_PAGE
        )
        section = doc.add_section(section_type)
        configure_section(section)
        section.different_first_page_header_footer = True
        section.footer.is_linked_to_previous = False
        section.first_page_footer.is_linked_to_previous = False
        clear_paragraph(section.footer.paragraphs[0])
        clear_paragraph(section.first_page_footer.paragraphs[0])

        caption = str(item.get("caption", "")).strip()
        if caption:
            paragraph = doc.add_paragraph(style="Figure Caption Chinese")
            paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_font(paragraph.add_run(caption), size=9.5)

        path = Path(str(item["path"]))
        paragraph = doc.add_paragraph(style="Figure Image Chinese")
        paragraph.paragraph_format.space_before = Pt(0)
        run = paragraph.add_run()
        width_mm = float(item.get("width_mm", 126.0))
        height_mm = float(item.get("height_mm", 189.0))
        shape = run.add_picture(str(path), width=Mm(width_mm), height=Mm(height_mm))
        alt = str(item.get("alt", caption or path.stem))
        shape._inline.docPr.set("descr", alt)
        shape._inline.docPr.set("title", str(item.get("id", path.stem)))

        note = str(item.get("note", "")).strip()
        if note:
            paragraph = doc.add_paragraph(style="Figure Caption Chinese")
            paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_font(paragraph.add_run(note), size=8.5, color=GRAY)
        embedded.append(str(item.get("id", path.stem)))
    return embedded


def add_part_opening(
    doc: Document,
    part_label: str,
    part_title: str,
    *,
    restart: int | None = None,
):
    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_body_footer(section, restart=restart)
    doc.add_paragraph(part_label, style="Chapter Number")
    return doc.add_paragraph(part_title, style="Chapter Title Chinese")


def add_contents(doc: Document, toc_map: list[dict[str, object]]) -> None:
    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_section(section)
    section.different_first_page_header_footer = True
    section.footer.is_linked_to_previous = False
    section.first_page_footer.is_linked_to_previous = False
    clear_paragraph(section.footer.paragraphs[0])
    clear_paragraph(section.first_page_footer.paragraphs[0])
    doc.add_paragraph("目录", style="Contents Heading")
    if not toc_map:
        toc = doc.add_paragraph()
        add_complex_field(toc, 'TOC \\o "1-2" \\h \\z \\u', "")
        return
    paragraphs = []
    for entry in toc_map:
        paragraph = doc.add_paragraph(
            style="TOC Chinese 1" if int(entry["level"]) == 0 else "TOC Chinese 2"
        )
        add_toc_entry(paragraph, entry)
        paragraphs.append(paragraph)
    add_field_start(paragraphs[0], 'TOC \\o "1-2" \\h \\z \\u')
    first = paragraphs[0]._p
    for _ in range(3):
        first.insert(0, first[-1])
    add_field_end(paragraphs[-1])


def add_chapter_opening(doc: Document, chapter: str, title: str, *, restart: int | None = None):
    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_body_footer(section, restart=restart)
    if chapter.isdigit():
        doc.add_paragraph(f"第{chinese_integer(int(chapter))}章", style="Chapter Number")
        return doc.add_paragraph(title, style="Chapter Title Chinese")
    return doc.add_paragraph(title, style="Chapter Title Chinese")


def add_index_section(
    doc: Document,
    index_map: list[dict[str, object]],
    bookmark_state: dict[str, int],
) -> None:
    section = doc.add_section(WD_SECTION.ODD_PAGE)
    configure_body_footer(section)
    heading = doc.add_paragraph("索引", style="Front Matter Title")
    bookmark_state["value"] += 1
    add_bookmark(heading, "toc_index", bookmark_state["value"])
    if not index_map:
        paragraph = doc.add_paragraph(style="Index Entry Chinese")
        add_complex_field(paragraph, 'INDEX \\c "2" \\h "A"', "")
        return

    columns = doc.add_section(WD_SECTION.CONTINUOUS)
    configure_section(columns)
    columns.footer.is_linked_to_previous = True
    columns.first_page_footer.is_linked_to_previous = True
    cols = columns._sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        columns._sectPr.append(cols)
    cols.set(qn("w:num"), "2")
    cols.set(qn("w:space"), "360")

    paragraphs = []
    for entry in index_map:
        paragraph = doc.add_paragraph(style="Index Entry Chinese")
        add_index_entry(paragraph, entry)
        paragraphs.append(paragraph)
    add_field_start(paragraphs[0], 'INDEX \\c "2" \\h "A"')
    first = paragraphs[0]._p
    for _ in range(3):
        first.insert(0, first[-1])
    add_field_end(paragraphs[-1])


def build_book(
    rows: list[dict[str, object]],
    terms: list[dict[str, object]],
    toc_map: list[dict[str, object]],
    index_map: list[dict[str, object]],
    media: dict[str, dict[str, object]],
    front_images: list[dict[str, object]],
    output: Path,
    *,
    title: str,
    author: str,
    source_title: str,
    source_author: str,
    chapter_order: list[str] | None = None,
    footnote_count: int = 196,
    keywords: str = "",
    source_note: str = "据单一语义完整EPUB译出。",
    apparatus_note: str = "原书章末注改为全书连续编号的逐页脚注。",
    skip_dedication: bool = False,
    include_index: bool = True,
) -> dict[str, object]:
    unresolved = [str(row["id"]) for row in rows if row.get("status") not in {"reviewed", "approved", "retain_source", "excluded"}]
    if unresolved:
        raise SystemExit(f"Unresolved segments remain: {unresolved[:20]}")

    body_rows = [row for row in rows if row.get("kind") != "endnote" and row.get("status") != "excluded"]
    note_rows = [
        row
        for row in rows
        if row.get("kind") == "endnote" and row.get("status") != "excluded"
    ]
    note_texts = {int(str(row["id"]).split("-")[-1]): str(row["target_text"]) for row in note_rows}
    expected_note_ids = list(range(1, footnote_count + 1))
    if sorted(note_texts) != expected_note_ids:
        raise SystemExit(
            f"Footnote ids are not the expected continuous range 1-{footnote_count}"
        )

    book_title = title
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
        title=title,
        author=author,
        source_title=source_title,
        source_author=source_author,
        source_note=source_note,
        apparatus_note=apparatus_note,
    )
    dedication_rows = [row for row in body_rows if str(row.get("chapter")) == "front-matter"]
    if dedication_rows and not skip_dedication:
        add_dedication(
            doc,
            "\n".join(str(row["target_text"]) for row in dedication_rows if row.get("target_text")),
        )
    embedded_front_images = add_front_images(doc, front_images)
    add_contents(doc, toc_map)

    by_chapter: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in body_rows:
        by_chapter[str(row["chapter"])].append(row)

    references: list[int] = []
    chapter_counts: dict[tuple[str, str], int] = defaultdict(int)
    total_counts: dict[str, int] = defaultdict(int)
    bookmark_state = {"value": 20}
    occurrences: list[dict[str, object]] = []
    toc_entries: list[dict[str, object]] = []
    embedded_figures: list[str] = []

    ordered_chapters = chapter_order or CHAPTER_ORDER
    for chapter_index, chapter in enumerate(ordered_chapters):
        chapter_rows = by_chapter.get(chapter, [])
        if not chapter_rows:
            raise SystemExit(f"Missing chapter rows: {chapter}")

        if is_part_chapter(chapter, chapter_rows):
            part_label = str(chapter_rows[0]["target_text"])
            part_title = "　".join(
                str(row["target_text"]) for row in chapter_rows[1:] if row.get("target_text")
            )
            chapter_title = part_title or part_label
            chapter_paragraph = add_part_opening(
                doc,
                part_label,
                part_title,
                restart=1 if chapter_index == 0 else None,
            )
            chapter_bookmark = f"toc_{chapter.replace('-', '_')}"
            bookmark_state["value"] += 1
            add_bookmark(chapter_paragraph, chapter_bookmark, bookmark_state["value"])
            toc_entries.append(
                {
                    "title": chapter_title,
                    "level": 0,
                    "chapter": chapter,
                    "bookmark": chapter_bookmark,
                }
            )
            continue
        if chapter.endswith("_epi_r1"):
            title_row = chapter_rows[0]
            chapter_title = "题辞"
            content = chapter_rows
        elif chapter == "introduction":
            title_row = chapter_rows[0]
            chapter_title = str(title_row["target_text"])
            content = chapter_rows[1:]
        elif chapter.isdigit():
            title_candidates = [row for row in chapter_rows if row.get("kind") == "heading"]
            if not title_candidates:
                raise SystemExit(f"Chapter {chapter} has no title heading")
            leading_headings = []
            for row in chapter_rows:
                if row.get("kind") != "heading":
                    break
                leading_headings.append(row)
            title_row = leading_headings[-1] if leading_headings else title_candidates[0]
            chapter_title = str(title_row["target_text"])
            content = [
                row
                for row in chapter_rows
                if row not in leading_headings and row.get("kind") != "chapter_title"
            ]
        else:
            title_row = chapter_rows[0]
            chapter_title = str(title_row["target_text"])
            content = chapter_rows[1:]

        chapter_paragraph = add_chapter_opening(
            doc, chapter, chapter_title, restart=1 if chapter_index == 0 else None
        )
        chapter_bookmark = f"toc_{'ch' + chapter if chapter.isdigit() else chapter}"
        bookmark_state["value"] += 1
        add_bookmark(chapter_paragraph, chapter_bookmark, bookmark_state["value"])
        toc_entries.append(
            {
                "title": chapter_title,
                "level": 0,
                "chapter": chapter,
                "bookmark": chapter_bookmark,
            }
        )
        heading_number = 0

        if chapter == "abbreviations":
            for offset in range(0, len(content), 2):
                pair = content[offset:offset + 2]
                paragraph = doc.add_paragraph(style="Normal")
                paragraph.paragraph_format.first_line_indent = Pt(0)
                if pair:
                    set_font(paragraph.add_run(str(pair[0]["target_text"])), size=10.5, bold=True)
                if len(pair) == 2:
                    set_font(paragraph.add_run("　" + str(pair[1]["target_text"])), size=10.5)
            continue

        if chapter == "illustrations":
            content_index = 0
            while content_index < len(content):
                row = content[content_index]
                text = str(row["target_text"])
                if text in {"插图目录", "图目录"}:
                    paragraph = doc.add_paragraph(style="Heading 1")
                    set_font(paragraph.add_run(text), size=14)
                    heading_number += 1
                    heading_bookmark = f"toc_{chapter}_h{heading_number:02d}"
                    bookmark_state["value"] += 1
                    add_bookmark(paragraph, heading_bookmark, bookmark_state["value"])
                    toc_entries.append(
                        {
                            "title": text,
                            "level": 1,
                            "chapter": chapter,
                            "bookmark": heading_bookmark,
                        }
                    )
                    content_index += 1
                    continue
                paragraph = doc.add_paragraph(style="Normal")
                paragraph.paragraph_format.first_line_indent = Pt(0)
                if re.fullmatch(r"\d+(?:\.\d+)+", text) and content_index + 1 < len(content):
                    set_font(paragraph.add_run(text + "　"), size=9.5, bold=True)
                    set_font(paragraph.add_run(str(content[content_index + 1]["target_text"])), size=9.5)
                    content_index += 2
                else:
                    set_font(paragraph.add_run(text), size=9.5)
                    content_index += 1
            continue

        if chapter == "bibliography":
            for row in content:
                text = str(row["target_text"])
                if not text:
                    continue
                paragraph = doc.add_paragraph(style="Bibliographic Note")
                paragraph.paragraph_format.left_indent = Mm(5)
                paragraph.paragraph_format.first_line_indent = Mm(-5)
                set_font(paragraph.add_run(text), size=9)
            continue

        for row in content:
            source_repair = row.get("source_repair") or {}
            if not isinstance(source_repair, dict):
                source_repair = {}
            if source_repair.get("belongs_to"):
                # Some EPUBs split a single footnote around a block-level table,
                # equation, quotation, or page-citation paragraph.  The repaired
                # target text is retained on the fragment for auditability, while
                # the complete text is reconstructed on the referenced note row.
                # Do not emit the fragment again in body order.
                continue
            text = str(row["target_text"])
            if not text:
                continue
            asset = media.get(clean_key(str(row.get("source_text", ""))))
            if asset is not None:
                add_figure(doc, asset, text)
                embedded_figures.append(str(asset.get("asset_id")))
            preface_subheading = chapter == "preface" and str(row.get("id")) in {
                "preface-s0010", "preface-s0085", "preface-s0086"
            }
            biography_heading = (
                chapter == "preface"
                and len(text) <= 45
                and bool(re.search(r"（(?:公元前)?\d{3,4}—", text))
            )
            if row.get("kind") == "bibliography":
                paragraph = doc.add_paragraph(style="Bibliographic Note")
                paragraph.paragraph_format.left_indent = Mm(5)
                paragraph.paragraph_format.first_line_indent = Mm(-5)
                size = 9
            elif row.get("kind") == "caption" and asset is not None:
                paragraph = doc.add_paragraph(style="Figure Caption Chinese")
                size = 9.5
            elif row.get("kind") == "heading" or preface_subheading:
                # Numbered section headings (the “§ …” rows) are the
                # publication-level entries.  Lettered/roman clause labels
                # remain visually distinct but are intentionally omitted from
                # the TOC and PDF outline to keep navigation usable.
                is_numbered_section = bool(re.match(r"^\s*§\s*\d", text))
                paragraph = doc.add_paragraph(
                    style="Heading 1" if is_numbered_section else "Subheading Chinese"
                )
                size = 14 if is_numbered_section else 11.5
                if is_numbered_section:
                    heading_number += 1
                    heading_bookmark = f"toc_{'ch' + chapter if chapter.isdigit() else chapter}_h{heading_number:02d}"
                    bookmark_state["value"] += 1
                    add_bookmark(paragraph, heading_bookmark, bookmark_state["value"])
                    toc_entries.append(
                        {
                            "title": MARKER.sub("", text),
                            "level": 1,
                            "chapter": chapter,
                            "bookmark": heading_bookmark,
                        }
                    )
            elif biography_heading:
                paragraph = doc.add_paragraph(style="Normal")
                paragraph.paragraph_format.first_line_indent = Pt(0)
                paragraph.paragraph_format.keep_with_next = True
                size = 10.5
            else:
                paragraph = doc.add_paragraph(style="Normal")
                size = 10.5
            references.extend(add_body_text(paragraph, text, size=size))
            if biography_heading:
                for run in paragraph.runs:
                    run.bold = True
            if (
                include_index
                and row.get("kind") not in {"heading", "bibliography"}
                and (
                    chapter.isdigit()
                    or chapter in {"prologue", "introduction", "conclusion", "epilogue"}
                )
            ):
                add_index_markers(
                    paragraph,
                    text=text,
                    chapter=chapter,
                    segment_id=str(row["id"]),
                    terms=terms,
                    chapter_counts=chapter_counts,
                    total_counts=total_counts,
                    bookmark_state=bookmark_state,
                    occurrences=occurrences,
                )

    if include_index:
        toc_entries.append(
            {"title": "索引", "level": 0, "chapter": "index", "bookmark": "toc_index"}
        )
        add_index_section(doc, index_map, bookmark_state)
    doc.core_properties.title = f"《{book_title}》"
    doc.core_properties.subject = "中文社会科学专著工作译本"
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    doc.core_properties.comments = ""
    doc.core_properties.keywords = keywords
    doc.core_properties.created = datetime(2026, 8, 9)
    doc.core_properties.modified = datetime(2026, 8, 9)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    footnote_report = apply_true_footnotes(output, output, note_texts)
    pagination_report = patch_footnotes(output, output)
    return {
        "page_mm": [170, 240],
        "body_rows": len(body_rows),
        "footnotes": len(note_texts),
        "reference_count": len(references),
        "reference_sequence_matches": sorted(references) == expected_note_ids,
        "footnote_report": footnote_report,
        "pagination": pagination_report,
        "index_terms": len(terms),
        "index_terms_with_occurrences": sum(1 for term in terms if total_counts[str(term["id"])]),
        "index_occurrences": occurrences,
        "missing_index_terms": [term["label"] for term in terms if not total_counts[str(term["id"])]],
        "toc_entries": toc_entries,
        "static_toc_entries": len(toc_map),
        "static_index_entries": len(index_map),
        "includes_index": include_index,
        "embedded_figures": embedded_figures,
        "embedded_figure_count": len(embedded_figures),
        "embedded_front_images": embedded_front_images,
        "embedded_front_image_count": len(embedded_front_images),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the frozen-layout full-book DOCX master")
    parser.add_argument("--segments", required=True, type=Path)
    parser.add_argument("--index-terms", type=Path)
    parser.add_argument("--toc-map", type=Path)
    parser.add_argument("--index-map", type=Path)
    parser.add_argument("--media-manifest", type=Path)
    parser.add_argument("--front-images", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--title", required=True)
    parser.add_argument("--author", required=True)
    parser.add_argument("--source-title", required=True)
    parser.add_argument("--source-author", required=True)
    parser.add_argument(
        "--chapter-order",
        default=",".join(CHAPTER_ORDER),
        help="Comma-separated output chapter order",
    )
    parser.add_argument("--footnote-count", type=int, default=196)
    parser.add_argument("--keywords", default="")
    parser.add_argument("--source-note", default="据单一语义完整EPUB译出。")
    parser.add_argument("--apparatus-note", default="原书章末注改为全书连续编号的逐页脚注。")
    parser.add_argument("--skip-dedication", action="store_true")
    parser.add_argument("--no-index", action="store_true")
    args = parser.parse_args()

    report = build_book(
        read_jsonl(args.segments),
        read_terms(args.index_terms),
        read_map(args.toc_map),
        read_map(args.index_map),
        read_media(args.media_manifest),
        read_front_images(args.front_images),
        args.output,
        title=args.title,
        author=args.author,
        source_title=args.source_title,
        source_author=args.source_author,
        chapter_order=[item.strip() for item in args.chapter_order.split(",") if item.strip()],
        footnote_count=args.footnote_count,
        keywords=args.keywords,
        source_note=args.source_note,
        apparatus_note=args.apparatus_note,
        skip_dedication=args.skip_dedication,
        include_index=not args.no_index,
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                key: value
                for key, value in report.items()
                if key not in {"index_occurrences", "toc_entries"}
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
