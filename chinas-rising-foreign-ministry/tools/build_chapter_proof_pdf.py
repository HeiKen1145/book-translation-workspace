from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import portrait
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph, Spacer

from build_chapter_review_docs import parse_note_number, read_jsonl, segment_groups


SUPERSCRIPT = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
SUPERSCRIPT_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
PAGE = (170 * mm, 240 * mm)
INNER = 24 * mm
OUTER = 19 * mm
TOP = 20 * mm
BOTTOM = 22 * mm
CONTENT_WIDTH = PAGE[0] - INNER - OUTER
CONTENT_HEIGHT = PAGE[1] - TOP - BOTTOM


def register_fonts() -> tuple[str, str]:
    serif_path = r"C:\Windows\Fonts\NotoSerifSC-VF.ttf"
    sans_path = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"
    pdfmetrics.registerFont(TTFont("NotoSerifSC", serif_path))
    pdfmetrics.registerFont(TTFont("NotoSansSC", sans_path))
    return "NotoSerifSC", "NotoSansSC"


def typeset_spacing(text: str) -> str:
    text = re.sub(r"(?<=[\u3400-\u9fff，。；：！？）】》”’]) +(?=[A-Za-z0-9])", "", text)
    text = re.sub(r"(?<=[A-Za-z0-9]) +(?=[\u3400-\u9fff，。；：！？（【《“‘])", "", text)
    return text


def body_markup(text: str, note_numbers: set[int]) -> tuple[str, list[int]]:
    text = typeset_spacing(text)
    output: list[str] = []
    anchors: list[str] = []
    found: list[int] = []
    cursor = 0
    for match in SUPERSCRIPT.finditer(text):
        preceding = text[cursor:match.start()]
        sticky = preceding[-3:] if preceding else ""
        output.append(html.escape(preceding[:-3] if sticky else preceding))
        number = int(match.group(0).translate(SUPERSCRIPT_MAP))
        found.append(number)
        if number in note_numbers:
            anchors.append(f'<a name="ref_{number:02d}"/>')
            output.append(f'<nobr>{html.escape(sticky)}<super>{number}</super></nobr>')
        else:
            output.append(f'<nobr>{html.escape(sticky)}<super>{number}</super></nobr>')
        cursor = match.end()
    output.append(html.escape(text[cursor:]))
    return "".join(anchors + output), found


def footer(canvas, document) -> None:
    page_number = canvas.getPageNumber()
    if page_number == 1:
        return
    canvas.saveState()
    canvas.setFont("NotoSerifSC", 8.5)
    canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawCentredString(PAGE[0] / 2, 10.5 * mm, str(page_number))
    canvas.restoreState()


def build_pdf(segments_path: Path, output_path: Path, report_path: Path) -> None:
    serif, sans = register_fonts()
    rows = read_jsonl(segments_path)
    groups = segment_groups(rows)
    by_id = {group.ids[0]: group for group in groups}
    note_groups = [group for group in groups if group.ids[0].startswith("ch01-n")]
    note_numbers = {parse_note_number(group.target)[0] for group in note_groups}

    styles = getSampleStyleSheet()
    chapter_number = ParagraphStyle(
        "ChapterNumber",
        parent=styles["Normal"],
        fontName=serif,
        fontSize=16,
        leading=21,
        alignment=TA_CENTER,
        spaceAfter=14,
        textColor=colors.black,
    )
    chapter_title = ParagraphStyle(
        "ChapterTitle",
        parent=styles["Normal"],
        fontName=sans,
        fontSize=18,
        leading=24,
        alignment=TA_CENTER,
        spaceAfter=3,
        textColor=colors.black,
    )
    epigraph = ParagraphStyle(
        "Epigraph",
        parent=styles["Normal"],
        fontName=serif,
        fontSize=9.5,
        leading=15,
        alignment=TA_JUSTIFY,
        leftIndent=21,
        rightIndent=21,
        spaceAfter=3,
        wordWrap="CJK",
        textColor=colors.black,
    )
    attribution = ParagraphStyle(
        "Attribution",
        parent=epigraph,
        fontSize=9,
        leading=14,
        alignment=TA_RIGHT,
        spaceBefore=3,
        spaceAfter=16,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName=serif,
        fontSize=10.5,
        leading=17.5,
        alignment=TA_JUSTIFY,
        firstLineIndent=21,
        spaceBefore=0,
        spaceAfter=0,
        wordWrap="CJK",
        allowWidows=0,
        allowOrphans=0,
        textColor=colors.black,
    )
    heading = ParagraphStyle(
        "Heading",
        parent=body,
        fontName=sans,
        fontSize=14,
        leading=19,
        alignment=TA_CENTER,
        firstLineIndent=0,
        spaceBefore=18,
        spaceAfter=9,
        keepWithNext=True,
    )
    note = ParagraphStyle(
        "Endnote",
        parent=body,
        fontSize=9,
        leading=13.5,
        leftIndent=18,
        firstLineIndent=-18,
        spaceAfter=2,
    )

    odd = PageTemplate(
        id="Odd",
        pagesize=portrait(PAGE),
        frames=[Frame(INNER, BOTTOM, CONTENT_WIDTH, CONTENT_HEIGHT, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)],
        onPage=footer,
        autoNextPageTemplate="Even",
    )
    even = PageTemplate(
        id="Even",
        pagesize=portrait(PAGE),
        frames=[Frame(OUTER, BOTTOM, CONTENT_WIDTH, CONTENT_HEIGHT, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)],
        onPage=footer,
        autoNextPageTemplate="Odd",
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    document = BaseDocTemplate(
        str(output_path),
        pagesize=portrait(PAGE),
        leftMargin=INNER,
        rightMargin=OUTER,
        topMargin=TOP,
        bottomMargin=BOTTOM,
        title="《中国外交部的崛起》第一章中文清样",
        author="",
        subject="首章试译清样，章级门禁待审",
        pageTemplates=[odd, even],
    )

    story: list[object] = [Spacer(1, 45)]
    story.append(Paragraph("第一章", chapter_number))
    story.append(Paragraph("中国外交政策、外交部的角色", chapter_title))
    final_title = ParagraphStyle("ChapterTitleLast", parent=chapter_title, spaceAfter=22)
    story.append(Paragraph("与“实践转向”", final_title))
    for segment_id in ("ch01-s0004", "ch01-s0005"):
        markup, _ = body_markup(by_id[segment_id].target, note_numbers)
        story.append(Paragraph(markup, epigraph))
    attribution_markup, references = body_markup(by_id["ch01-s0006"].target, note_numbers)
    note_references = list(references)
    story.append(Paragraph(attribution_markup, attribution))

    skip = {"ch01-s0001", "ch01-s0002", "ch01-s0003", "ch01-s0004", "ch01-s0005", "ch01-s0006"}
    for group in groups:
        if group.ids[0] in skip or group.ids[0].startswith("ch01-n"):
            continue
        markup, references = body_markup(group.target, note_numbers)
        note_references.extend(references)
        if group.ids[0] == "ch01-s0106":
            markup = markup.replace("本研究大体", "<br/>　　本研究大体")
        if group.kind == "heading":
            paragraph_style = heading
        else:
            paragraph_style = body
        story.append(Paragraph(markup, paragraph_style))

    story.append(PageBreak())
    story.append(Paragraph("注释", heading))
    note_ids: list[int] = []
    for group in note_groups:
        number, text = parse_note_number(group.target)
        note_ids.append(number)
        markup = (
            f'<a name="note_{number:02d}"/><link href="#ref_{number:02d}" color="#000000">{number}</link>. '
            + html.escape(typeset_spacing(text))
        )
        story.append(Paragraph(markup, note))

    document.build(story)
    report = {
        "pdf": str(output_path),
        "page_mm": [170, 240],
        "font_serif": serif,
        "font_sans": sans,
        "note_references": sorted(set(note_references)),
        "note_ids": note_ids,
        "unmatched_note_references": sorted(set(note_references) - set(note_ids)),
        "unreferenced_notes": sorted(set(note_ids) - set(note_references)),
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    build_pdf(args.segments, args.output, args.report)


if __name__ == "__main__":
    main()
