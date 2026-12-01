from __future__ import annotations
import argparse, json, re, shutil, zipfile, hashlib
from collections import defaultdict
from pathlib import Path
from datetime import datetime
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Mm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

SUPS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
TITLE = "我想相信：波萨达主义、不明飞行物与末日共产主义"
AUTHOR = "A. M. 吉特利茨"
SOURCE_TITLE = "I Want to Believe: Posadism, UFOs and Apocalypse Communism"
SOURCE_AUTHOR = "A. M. Gittlitz"

CHAPTER_LABELS = {
    "introduction":"导言",
    "ch01":"第一章：波萨达斯同志的童年札记",
    "ch02":"第二章：革命青年还是爱国青年？",
    "ch03":"第三章：资本主义的垂死挣扎",
    "ch04":"第四章：波萨达主义的起源",
    "ch05":"第五章：我们将走向何方？",
    "ch06":"第六章：飞行中的国际",
    "ch07":"第七章：反帝和革命活动家的作用、托洛茨基主义者的作用、纲领，以及原子战争期间和战后的任务",
    "ch08":"第八章：关于格瓦拉所谓死亡的阴森闹剧",
    "ch09":"第九章：飞碟、物质与能量的运动、科学、革命和工人阶级斗争，以及人类的社会主义未来",
    "ch10":"第十章：事故",
    "ch11":"第十一章：小人儿",
    "ch12":"第十二章：归来",
    "ch13":"第十三章：存在之物不可能为真",
    "ch14":"第十四章：霍梅里塔同志来到家中",
    "ch15":"第十五章：历史的真诚",
    "ch16":"第十六章：为什么外星人不公开接触？",
    "ch17":"第十七章：把不明飞行物交给人民",
    "ch18":"第十八章：笑话与反讽在历史中的作用",
    "timeline":"大事年表",
    "index":"索引",
}
ORDER = ["introduction"] + [f"ch{i:02d}" for i in range(1,19)] + ["timeline"]


def load_jsonl(p):
    return [json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines() if x.strip()]


def clean(s):
    if s is None: return ""
    return str(s).replace("\r", "").strip()


def is_layout_only_page_marker(row):
    """Return True only for rows that are genuinely just a printed page marker.

    OCR recovery can reclassify a page-number row after restoring the body text
    that shares the same source page.  Those recovered rows must stay in the
    reading order so native note markers and quotations are not dropped.
    """
    if row.get('kind') != 'page_number':
        return False
    text = clean(row.get('target_text'))
    return bool(text) and bool(re.fullmatch(r'[0-9０-９]+', text))


def set_font(run, size=10.5, bold=False, italic=False, color=None):
    run.font.name = "Noto Serif CJK SC"
    run._element.rPr.rFonts.set(qn('w:eastAsia'), 'Noto Serif CJK SC')
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color: run.font.color.rgb = RGBColor(*color)


def configure_styles(doc):
    styles = doc.styles
    normal = styles['Normal']
    normal.font.name = 'Noto Serif CJK SC'
    normal._element.rPr.rFonts.set(qn('w:eastAsia'), 'Noto Serif CJK SC')
    normal.font.size = Pt(10.5)
    normal.paragraph_format.first_line_indent = Mm(7.5)
    normal.paragraph_format.line_spacing = 1.35
    normal.paragraph_format.space_after = Pt(4)
    def ensure(name, base='Normal', size=10.5, bold=False, align=None, before=0, after=4, keep=False):
        try: st = styles[name]
        except KeyError: st = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = styles[base]
        st.font.name = 'Noto Serif CJK SC'
        st._element.rPr.rFonts.set(qn('w:eastAsia'), 'Noto Serif CJK SC')
        st.font.size = Pt(size); st.font.bold = bold
        st.paragraph_format.space_before = Pt(before); st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = keep
        st.paragraph_format.line_spacing = 1.2 if size >= 14 else 1.35
        if align is not None: st.paragraph_format.alignment = align
        return st
    ensure('BookTitleChinese', size=24, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, before=48, after=10, keep=True)
    ensure('BookSubtitleChinese', size=14, align=WD_ALIGN_PARAGRAPH.CENTER, after=24, keep=True)
    ensure('BookAuthor', size=12, align=WD_ALIGN_PARAGRAPH.CENTER, after=12, keep=True)
    ensure('Metadata', size=9, after=2)
    ensure('PartTitleChinese', size=20, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, before=120, after=20, keep=True)
    ensure('ChapterTitleChinese', size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, before=72, after=20, keep=True)
    ensure('SectionHeadingChinese', size=13, bold=True, before=20, after=8, keep=True)
    ensure('BodyChinese', size=10.5, after=5)
    ensure('QuoteChinese', size=10, after=6)
    ensure('CaptionChinese', size=9, after=10, keep=True)
    ensure('NoteHeadingChinese', size=13, bold=True, before=24, after=8, keep=True)
    ensure('EndnoteChinese', size=9, after=4)
    ensure('IndexChinese', size=9, after=2)
    for _name in ('PartTitleChinese','ChapterTitleChinese'):
        _ppr = styles[_name]._element.get_or_add_pPr()
        _ol = _ppr.find(qn('w:outlineLvl'))
        if _ol is None: _ol = OxmlElement('w:outlineLvl'); _ppr.append(_ol)
        _ol.set(qn('w:val'), '0')


def add_text_para(doc, text, style='BodyChinese', indent=True):
    p = doc.add_paragraph(style=style)
    if indent and style == 'BodyChinese': p.paragraph_format.first_line_indent = Mm(7.5)
    else: p.paragraph_format.first_line_indent = Mm(0)
    # Keep source line breaks as line breaks, not separate paragraphs.
    parts = str(text).split('\n')
    for i, part in enumerate(parts):
        if i: p.add_run().add_break()
        r = p.add_run(part)
        set_font(r, size=10.5 if style in ('BodyChinese','QuoteChinese') else 9)
    return p



def add_bookmark(paragraph, name: str, bookmark_id: int):
    start = OxmlElement("w:bookmarkStart"); start.set(qn("w:id"), str(bookmark_id)); start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd"); end.set(qn("w:id"), str(bookmark_id))
    paragraph._p.insert(0, start); paragraph._p.append(end)

def add_toc_field(doc):
    p = doc.add_paragraph(style="ChapterTitleChinese"); p.paragraph_format.first_line_indent = Mm(0)
    r = p.add_run("目录"); set_font(r, size=16, bold=True)
    field_p = doc.add_paragraph(); field_p.paragraph_format.first_line_indent = Mm(0)
    begin = OxmlElement("w:fldChar"); begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set("{http://www.w3.org/XML/1998/namespace}space", "preserve"); instr.text = r' TOC \o "1-1" \h \z \u '
    sep = OxmlElement("w:fldChar"); sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t"); txt.text = "目录将在Word或LibreOffice中更新"
    end = OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"), "end")
    rr = field_p.add_run(); rr._r.extend([begin, instr, sep, txt, end])

def add_image(doc, path, caption):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    run = p.add_run(); run.add_picture(str(path), width=Mm(118))
    c = doc.add_paragraph(style='CaptionChinese'); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.first_line_indent = Mm(0)
    r = c.add_run(caption); set_font(r, size=9)


def note_section(rows, doc):
    add_text_para(doc, '注释', 'ChapterTitleChinese', indent=False)
    # Preserve source note grouping. A note heading is usually a non-numeric row.
    current = None
    for row in rows:
        text = clean(row.get('target_text'))
        if not text: continue
        if row.get('status') == 'excluded': continue
        if row.get('id','').endswith('-s001') and text.startswith('注释'):
            # e.g. 注释\n导言
            current = text.replace('注释','',1).strip() or '注释'
            p = doc.add_paragraph(style='NoteHeadingChinese'); p.paragraph_format.first_line_indent = Mm(0)
            r = p.add_run(current); set_font(r, size=13, bold=True)
            continue
        if re.match(r'^\d+[\.．、\s]', text):
            p = doc.add_paragraph(style='EndnoteChinese'); p.paragraph_format.first_line_indent = Mm(0)
            r = p.add_run(text); set_font(r, size=9)
        else:
            # Unnumbered note rows such as OCR-cleaned continuation or section labels.
            p = doc.add_paragraph(style='EndnoteChinese'); p.paragraph_format.first_line_indent = Mm(0)
            r = p.add_run(text); set_font(r, size=9)


def make_docx(rows, figures, out, report_path, include_endnotes=True):
    doc = Document()
    configure_styles(doc)
    for section in doc.sections:
        section.page_width = Mm(170); section.page_height = Mm(240)
        section.top_margin = Mm(20); section.bottom_margin = Mm(22)
        section.left_margin = Mm(24); section.right_margin = Mm(19)
        section.header_distance = Mm(9); section.footer_distance = Mm(11)
    # Title page
    p = doc.add_paragraph(style='BookTitleChinese'); p.add_run('《我想相信》')
    p = doc.add_paragraph(style='BookSubtitleChinese'); p.add_run('波萨达主义、不明飞行物与末日共产主义')
    p = doc.add_paragraph(style='BookAuthor'); p.add_run(AUTHOR)
    doc.add_page_break()
    p = doc.add_paragraph(style='Metadata'); p.paragraph_format.first_line_indent = Mm(0)
    for line in [f'原书：{SOURCE_TITLE}', f'作者：{SOURCE_AUTHOR}', '译文依据：单一完整扫描PDF，保留正文插图与源文书目信息。', '版本：中文研究用工作译本；正式出版需由版权方审定。']:
        r = p.add_run(line); set_font(r, size=9); p.add_run().add_break()
    doc.add_page_break()
    add_toc_field(doc)
    doc.add_page_break()
    # front matter
    by_ch = defaultdict(list)
    for row in rows: by_ch[row.get('chapter','')].append(row)
    for row in by_ch.get('front-matter', []):
        text = clean(row.get('target_text'))
        if not text or row.get('status') == 'excluded': continue
        style = 'SectionHeadingChinese' if row.get('kind') in ('heading','chapter_title') else 'BodyChinese'
        add_text_para(doc, text, style, indent=(style=='BodyChinese'))
    # part divider
    if by_ch.get('part2'):
        doc.add_page_break(); p=doc.add_paragraph(style='PartTitleChinese'); p.add_run('第二部'); p=doc.add_paragraph(style='PartTitleChinese'); p.add_run('波萨达主义第四国际')
    # body sections
    fig_by_anchor = {f.get('anchor_after_segment_id'): f for f in figures if f.get('anchor_after_segment_id')}
    caption_rows = {f.get('caption_segment_id'): f for f in figures if f.get('caption_segment_id')}
    inserted_figs = []
    for chapter in ORDER:
        chapter_rows = by_ch.get(chapter, [])
        if not chapter_rows: continue
        doc.add_page_break()
        title = CHAPTER_LABELS.get(chapter, chapter)
        p = doc.add_paragraph(style='ChapterTitleChinese'); p.paragraph_format.first_line_indent = Mm(0); p.add_run(title); add_bookmark(p, f'chap_{chapter}', 1000 + len(inserted_figs))
        for row in chapter_rows:
            if row.get('status') == 'excluded': continue
            if row.get('id') in caption_rows: continue
            if row.get('kind') == 'chapter_title': continue
            if row.get('kind') == 'running_head': continue
            if is_layout_only_page_marker(row): continue
            text = clean(row.get('target_text'))
            if not text: continue
            kind = row.get('kind')
            style = 'BodyChinese'
            indent = True
            if kind in ('heading',): style='SectionHeadingChinese'; indent=False
            elif kind in ('quotation',): style='QuoteChinese'; indent=False
            elif kind == 'caption': style='CaptionChinese'; indent=False
            elif kind == 'index_entry': style='IndexChinese'; indent=False
            add_text_para(doc, text, style, indent=indent)
            rid = row.get('id')
            if rid in fig_by_anchor:
                f=fig_by_anchor[rid]
                caption_text = clean(next((x.get('target_text') for x in chapter_rows if x.get('id') == f.get('caption_segment_id')), '')) or f.get('caption_zh','')
                add_image(doc, f['path'], caption_text)
                inserted_figs.append(f['id'])
    # notes as endnotes (omitted when converting to native OOXML footnotes)
    if include_endnotes:
        doc.add_page_break()
        note_section(by_ch.get('notes', []), doc)
    # index already in ORDER; notes currently before index; add index if any
    idx_rows = [r for r in by_ch.get('index', []) if r.get('status') != 'excluded' and clean(r.get('target_text'))]
    if idx_rows:
        doc.add_page_break(); p=doc.add_paragraph(style='ChapterTitleChinese'); p.paragraph_format.first_line_indent=Mm(0); p.add_run('索引'); add_bookmark(p, 'index', 3000)
        for r in idx_rows:
            add_text_para(doc, clean(r.get('target_text')), 'IndexChinese', indent=False)
    # headers/footers
    for sec in doc.sections:
        hp = sec.header.paragraphs[0]; hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hr = hp.add_run('《我想相信》'); set_font(hr, size=8, color=(100,100,100))
        fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fr = fp.add_run('— '); set_font(fr, size=8, color=(100,100,100))
        fld = OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); fp._p.append(fld)
    doc.core_properties.title = f'《{TITLE}》'; doc.core_properties.author = AUTHOR; doc.core_properties.subject='中文研究用译本'
    out.parent.mkdir(parents=True, exist_ok=True); doc.save(out)
    report = {'output':str(out), 'rows':len(rows), 'chapters':len(ORDER), 'figures_declared':len(figures), 'figures_inserted':len(inserted_figs), 'inserted_figure_ids':inserted_figs, 'notes_rows':len(by_ch.get('notes',[])), 'created_at':datetime.now().isoformat()}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--segments',required=True); ap.add_argument('--figures',required=True); ap.add_argument('--output',required=True); ap.add_argument('--report',required=True); ap.add_argument('--omit-endnotes',action='store_true')
    a=ap.parse_args(); rows=load_jsonl(a.segments); manifest=json.loads(Path(a.figures).read_text(encoding='utf-8'))
    figures=[]
    for f in manifest:
        x=dict(f); x['path']=str(Path(a.figures).parent.parent.parent / Path(f['image'].replace('\\','/')).relative_to('work')) if False else str(Path(a.figures).parent.parent.parent / Path(f['image'].replace('\\','/')).name)
        # manifest image paths are relative to project root; resolve robustly.
        candidate=Path(a.figures).parents[3] / Path(f['image'].replace('\\\\','/'))
        if candidate.exists(): x['path']=str(candidate)
        figures.append(x)
    # Some figure records predate the final anchor map. Derive an anchor
    # from the last body segment on or before the source PDF page.
    for f in figures:
        if f.get('anchor_after_segment_id'): continue
        page=int(f.get('source_pdf_page',0) or 0)
        candidates=[r for r in rows if r.get('chapter') not in ('notes','index','front-matter') and r.get('status')!='excluded' and r.get('kind') != 'running_head' and not is_layout_only_page_marker(r) and int((r.get('source_locator') or {}).get('page',0) or 0) <= page]
        if candidates: f['anchor_after_segment_id']=candidates[-1].get('id')
    make_docx(rows, figures, Path(a.output), Path(a.report), include_endnotes=not a.omit_endnotes)

if __name__=='__main__': main()
