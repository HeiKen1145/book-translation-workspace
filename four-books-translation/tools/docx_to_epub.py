from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import mimetypes
import re
import shutil
import uuid
import zipfile
from pathlib import Path, PurePosixPath

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
DRAW = "http://schemas.openxmlformats.org/drawingml/2006/main"
OPF = "http://www.idpf.org/2007/opf"
DC = "http://purl.org/dc/elements/1.1/"
DCTERMS = "http://purl.org/dc/terms/"
EPUB = "http://www.idpf.org/2007/ops"
NS = {"w": W, "r": R}


def qn(local: str) -> str:
    return f"{{{W}}}{local}"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def safe_id(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-.")
    return value or "bookmark"


def text_content(node: etree._Element) -> str:
    return "".join(node.itertext()).strip()


def style_of(node: etree._Element) -> str:
    ppr = node.find("w:pPr", NS)
    style = ppr.find("w:pStyle", NS) if ppr is not None else None
    return style.get(qn("val"), "") if style is not None else ""


def read_relationships(root: etree._Element, base: str) -> dict[str, tuple[str, bool]]:
    result: dict[str, tuple[str, bool]] = {}
    for rel in root:
        target = rel.get("Target", "")
        external = rel.get("TargetMode") == "External"
        if external:
            result[rel.get("Id", "")] = (target, True)
        elif target.startswith("/"):
            result[rel.get("Id", "")] = (target.lstrip("/"), False)
        else:
            result[rel.get("Id", "")] = (str(PurePosixPath(base) / target), False)
    return result


def run_markup(run: etree._Element) -> str:
    parts: list[str] = []
    rpr = run.find("w:rPr", NS)
    italic = rpr is not None and rpr.find("w:i", NS) is not None
    bold = rpr is not None and rpr.find("w:b", NS) is not None
    for child in run:
        if child.tag == qn("t"):
            parts.append(esc(child.text or ""))
        elif child.tag == qn("tab"):
            parts.append("&#9;")
        elif child.tag in (qn("br"), qn("cr")):
            parts.append("<br/>")
    value = "".join(parts)
    if italic:
        value = f"<i>{value}</i>"
    if bold:
        value = f"<strong>{value}</strong>"
    return value


def convert_docx(source: Path, output: Path) -> dict[str, int | str]:
    with zipfile.ZipFile(source) as docx:
        document = etree.fromstring(docx.read("word/document.xml"))
        relroot = etree.fromstring(docx.read("word/_rels/document.xml.rels"))
        rels = read_relationships(relroot, "word")
        footnotes: dict[str, etree._Element] = {}
        if "word/footnotes.xml" in docx.namelist():
            foot_root = etree.fromstring(docx.read("word/footnotes.xml"))
            footnotes = {
                note.get(qn("id")): note
                for note in foot_root.findall("w:footnote", NS)
                if note.get(qn("type")) is None
            }
        bookmark_ids: dict[str, str] = {}
        for bookmark in document.findall(".//w:bookmarkStart", NS):
            name = bookmark.get(qn("name"), "")
            if name and name not in bookmark_ids:
                bookmark_ids[name] = safe_id(name)

        body = document.find("w:body", NS)
        blocks: list[etree._Element] = [child for child in body if child.tag in (qn("p"), qn("tbl"))]
        first_major = next((i for i, b in enumerate(blocks) if b.tag == qn("p") and style_of(b) == "ChapterTitleChinese"), len(blocks))
        front_blocks = blocks[:first_major]
        sections: list[dict[str, object]] = []
        current: dict[str, object] | None = None
        for block in blocks[first_major:]:
            if block.tag == qn("p") and style_of(block) == "ChapterTitleChinese":
                if current is not None and current.get("part_title_consumed") is False:
                    has_part_number = any(
                        item.tag == qn("p")
                        and style_of(item) == "ChapterNumber"
                        and "部分" in text_content(item)
                        for item in current["blocks"]
                    )
                    if has_part_number and current["blocks"][-1].tag == qn("p") and style_of(current["blocks"][-1]) == "ChapterNumber":
                        current["blocks"].append(block)
                        current["part_title_consumed"] = True
                        continue
                opening: list[etree._Element] = []
                if current is not None and current["blocks"]:
                    previous = current["blocks"][-1]
                    if previous.tag == qn("p") and style_of(previous) == "ChapterNumber":
                        opening.append(current["blocks"].pop())
                current = {"title": text_content(block), "blocks": opening + [block], "part_title_consumed": True}
                if opening and "部分" in text_content(opening[0]):
                    current["part_title_consumed"] = False
                sections.append(current)
            elif current is not None:
                current["blocks"].append(block)

        title_value = next((text_content(b) for b in front_blocks if b.tag == qn("p") and style_of(b) == "BookTitleChinese"), "")
        subtitle_value = next((text_content(b) for b in front_blocks if b.tag == qn("p") and style_of(b) == "BookSubtitleChinese"), "")
        author_value = next((text_content(b) for b in front_blocks if b.tag == qn("p") and style_of(b) == "BookAuthor"), "")
        title = f"{title_value}：{subtitle_value}" if subtitle_value else title_value
        author = author_value

        output.parent.mkdir(parents=True, exist_ok=True)
        package = output.parent / (output.stem + "_epub_src")
        if package.exists():
            shutil.rmtree(package)
        meta_inf = package / "META-INF"
        oebps = package / "OEBPS"
        images_dir = oebps / "images"
        meta_inf.mkdir(parents=True)
        images_dir.mkdir(parents=True)
        (package / "mimetype").write_text("application/epub+zip", encoding="ascii")
        (meta_inf / "container.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?><container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
            encoding="utf-8",
        )

        images: dict[str, str] = {}
        for rid, (target, external) in rels.items():
            if external or not target.startswith("word/media/") or target not in docx.namelist():
                continue
            name = Path(target).name
            (images_dir / name).write_bytes(docx.read(target))
            images[rid] = f"images/{name}"

        note_backlinks: dict[str, str] = {}
        note_ref_counts: dict[str, int] = {}
        note_files: dict[str, str] = {}
        nav_sections: list[tuple[str, str, list[tuple[str, str]]]] = []
        section_files: list[tuple[str, str]] = []
        bookmark_files: dict[str, str] = {}
        emitted_bookmarks: set[str] = set()
        for block in front_blocks:
            for bookmark in block.findall(".//w:bookmarkStart", NS):
                name = bookmark.get(qn("name"), "")
                if name:
                    bookmark_files[name] = "front.xhtml"
        for index, section in enumerate(sections, start=1):
            file_name = f"section-{index:02d}.xhtml"
            for block in section["blocks"]:
                for bookmark in block.findall(".//w:bookmarkStart", NS):
                    name = bookmark.get(qn("name"), "")
                    if name:
                        bookmark_files[name] = file_name

        def inline(node: etree._Element, file_name: str, allow_notes: bool = True) -> str:
            parts: list[str] = []
            for child in node:
                if child.tag == qn("r"):
                    parts.append(run_markup(child))
                    if allow_notes:
                        for ref in child.findall(".//w:footnoteReference", NS):
                            fid = ref.get(qn("id"), "")
                            count = note_ref_counts.get(fid, 0) + 1
                            note_ref_counts[fid] = count
                            note_files.setdefault(fid, file_name)
                            ref_id = f"ref-{safe_id(fid)}-{count}"
                            note_backlinks.setdefault(fid, f"{file_name}#{ref_id}")
                            parts.append(f'<a epub:type="noteref" class="noteref" id="{ref_id}" href="notes.xhtml#fn-{safe_id(fid)}">{esc(fid)}</a>')
                    for drawing in child.findall(f".//{{{DRAW}}}blip"):
                        rid = drawing.get(f"{{{R}}}embed", "")
                        if rid in images:
                            parts.append(f'<img src="{esc(images[rid])}" alt="figure"/>')
                elif child.tag == qn("hyperlink"):
                    anchor = child.get(qn("anchor"))
                    rid = child.get(f"{{{R}}}id")
                    if anchor:
                        anchor_id = bookmark_ids.get(anchor, safe_id(anchor))
                        target_file = bookmark_files.get(anchor, file_name)
                        href = f"{target_file}#{anchor_id}"
                    else:
                        href = ""
                    if rid and rid in rels:
                        target, external = rels[rid]
                        href = target if external else target
                    inner = inline(child, file_name, allow_notes)
                    parts.append(f'<a href="{esc(href)}">{inner}</a>' if href else inner)
                elif child.tag == qn("bookmarkStart"):
                    name = child.get(qn("name"), "")
                    # Word may repeat a bookmark around a field result. EPUB
                    # IDs must be unique; retain the first target only.
                    if name and name not in emitted_bookmarks:
                        emitted_bookmarks.add(name)
                        parts.append(f'<span id="{esc(bookmark_ids.get(name, safe_id(name)))}"></span>')
                elif child.tag in (qn("smartTag"), qn("sdt")):
                    parts.append(inline(child, file_name, allow_notes))
            return "".join(parts)

        def table_markup(table: etree._Element, file_name: str) -> str:
            rows: list[str] = []
            for row in table.findall("w:tr", NS):
                cells: list[str] = []
                for cell in row.findall("w:tc", NS):
                    content = "".join(paragraph_markup(p, file_name) for p in cell.findall("w:p", NS))
                    cells.append(f"<td>{content}</td>")
                rows.append(f"<tr>{''.join(cells)}</tr>")
            return f'<table><tbody>{"".join(rows)}</tbody></table>'

        def paragraph_markup(paragraph: etree._Element, file_name: str, heading_id: str = "", footnote_mode: bool = False) -> str:
            style = style_of(paragraph)
            plain = text_content(paragraph)
            value = inline(paragraph, file_name, allow_notes=not footnote_mode)
            ident = f' id="{esc(heading_id)}"' if heading_id else ""
            if not plain and not value:
                return ""
            if style == "BookTitleChinese":
                return f'<h1 class="book-title"{ident}>{value}</h1>'
            if style == "BookSubtitleChinese":
                return f'<p class="subtitle"{ident}>{value}</p>'
            if style == "BookAuthor":
                return f'<p class="author"{ident}>{value}</p>'
            if style in ("TOCChinese1", "TOCChinese2", "ContentsHeading"):
                return ""
            if style == "ChapterNumber":
                part_class = " part-number" if "部分" in plain else ""
                return f'<p class="chapter-number{part_class}"{ident}>{value}</p>'
            if style == "FigureCaptionChinese":
                return f'<p class="caption"{ident}>{value}</p>'
            if style == "Caption":
                return f'<p class="caption"{ident}>{value}</p>'
            if style == "FigureImageChinese":
                return f'<figure class="figure"{ident}>{value}</figure>'
            if style == "IndexEntryChinese":
                return f'<p class="index-entry"{ident}>{value}</p>'
            if style == "BibliographicNote":
                return f'<p class="small-note"{ident}>{value}</p>'
            if style == "Heading1":
                return f'<h2 class="section-heading"{ident}>{value}</h2>'
            if style in {"Heading2", "Heading3", "Heading4", "Heading5", "Heading6", "Heading7", "Heading8", "Heading9", "FrontMatterTitle"}:
                return f'<h3 class="minor-heading"{ident}>{value}</h3>'
            if style in {"Epigraph", "Quote", "IntenseQuote"}:
                return f'<blockquote class="epigraph"{ident}>{value}</blockquote>'
            if style == "EpigraphAttribution":
                return f'<p class="epigraph-attribution"{ident}>{value}</p>'
            if footnote_mode:
                return f'<p class="note-text"{ident}>{value}</p>'
            return f'<p{ident}>{value}</p>'

        def render_block(
            block: etree._Element,
            file_name: str,
            section_no: int,
            heading_no: list[int],
            chapter_title_no: list[int],
            front: bool = False,
        ) -> str:
            if block.tag == qn("tbl"):
                return table_markup(block, file_name)
            style = style_of(block)
            if style == "ChapterTitleChinese":
                chapter_title_no[0] += 1
                heading_id = f"chapter-{section_no}" if chapter_title_no[0] == 1 else f"chapter-{section_no}-{chapter_title_no[0]}"
                return f'<h1 class="chapter-title" id="{heading_id}">{inline(block, file_name)}</h1>'
            if style == "Heading1":
                heading_no[0] += 1
                heading_id = f"section-{section_no}-{heading_no[0]}"
                return paragraph_markup(block, file_name, heading_id)
            return paragraph_markup(block, file_name)

        def xhtml_document(doc_title: str, body_html: str, body_class: str = "") -> str:
            return f'''<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="{EPUB}" lang="zh-CN"><head><meta charset="utf-8"/><title>{esc(doc_title)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head><body class="{esc(body_class)}"><main>{body_html}</main></body></html>'''

        front_html = []
        front_file = "front.xhtml"
        for block in front_blocks:
            front_html.append(render_block(block, front_file, 0, [0], [0], front=True))
        (oebps / front_file).write_text(xhtml_document(title, "".join(front_html), "front"), encoding="utf-8")

        for index, section in enumerate(sections, start=1):
            file_name = f"section-{index:02d}.xhtml"
            section_files.append((file_name, str(section["title"])))
            heading_no = [0]
            chapter_title_no = [0]
            rendered: list[str] = []
            child_nav: list[tuple[str, str]] = []
            for block in section["blocks"]:
                rendered.append(render_block(block, file_name, index, heading_no, chapter_title_no))
                if block.tag == qn("p") and style_of(block) == "Heading1":
                    child_nav.append((text_content(block), f"section-{index}-{heading_no[0]}"))
            nav_sections.append((str(section["title"]), file_name, child_nav))
            (oebps / file_name).write_text(xhtml_document(str(section["title"]), "".join(rendered), "chapter"), encoding="utf-8")

        note_sections = ['<section class="endnotes" epub:type="endnotes" role="doc-endnotes"><h1 class="notes-title">尾注</h1>']
        for file_name, section_title in section_files:
            note_ids = [fid for fid in footnotes if note_files.get(fid) == file_name]
            if not note_ids:
                continue
            note_ids.sort(key=lambda value: int(value) if value.lstrip("-").isdigit() else value)
            note_sections.append(f'<section class="endnote-chapter"><h2>{esc(section_title)}</h2><ol>')
            for fid in note_ids:
                note_body = "".join(
                    paragraph_markup(p, "notes.xhtml", footnote_mode=True)
                    for p in footnotes[fid].findall("w:p", NS)
                )
                backlink = note_backlinks.get(fid, "front.xhtml")
                note_sections.append(
                    f'<li epub:type="endnote" id="fn-{safe_id(fid)}">'
                    f'<span class="note-number">{esc(fid)}.</span>{note_body}'
                    f'<a class="backlink" href="{esc(backlink)}">返回正文</a></li>'
                )
            note_sections.append("</ol></section>")
        note_sections.append("</section>")
        (oebps / "notes.xhtml").write_text(
            xhtml_document(f"{title} 尾注", "".join(note_sections), "notes"), encoding="utf-8"
        )

        nav_items = ['<li><a href="front.xhtml">书名页与前置材料</a></li>']
        for section_title, file_name, children in nav_sections:
            child_html = "".join(f'<li class="toc-level-2"><a href="{file_name}#{safe_id(anchor)}">{esc(label)}</a></li>' for label, anchor in children)
            nav_items.append(f'<li><a href="{file_name}#chapter-{section_files.index((file_name, section_title)) + 1}">{esc(section_title)}</a>' + (f'<ol>{child_html}</ol>' if child_html else "") + "</li>")
        nav_items.append('<li><a href="notes.xhtml">尾注</a></li>')
        nav_html = xhtml_document("目录", f'<nav epub:type="toc" id="toc"><h1>目录</h1><ol>{"".join(nav_items)}</ol></nav>', "navigation")
        (oebps / "nav.xhtml").write_text(nav_html, encoding="utf-8")

        css = """
        :root { color-scheme: light dark; }
        html { writing-mode: horizontal-tb; }
        body { max-width: 42em; margin: 0 auto; padding: 0 1em; color: inherit; font-family: "Noto Serif CJK SC", "Noto Serif SC", "Source Han Serif SC", "Songti SC", SimSun, serif; font-size: 1em; line-height: 1.75; text-align: justify; }
        main { margin: 0; }
        p { margin: 0; text-indent: 2em; line-height: 1.75; text-align: justify; orphans: 2; widows: 2; }
        .front p { text-indent: 0; }
        h1, h2, h3 { font-family: "Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC", "Microsoft YaHei", sans-serif; line-height: 1.45; text-indent: 0; break-after: avoid; page-break-after: avoid; }
        .book-title { font-family: "Noto Serif CJK SC", "Noto Serif SC", "Source Han Serif SC", "Songti SC", SimSun, serif; font-size: 1.8em; font-weight: 700; line-height: 1.4; margin: 18vh 0 1em; text-align: center; }
        .subtitle { font-size: 1.2em; line-height: 1.5; margin: 0 0 3em; text-align: center; }
        .author { font-size: 1.05em; margin: 0; text-align: center; }
        .small-note { font-size: .88em; line-height: 1.65; text-align: left; text-indent: 0; margin: 0 0 .45em; }
        .caption { font-size: .92em; line-height: 1.6; text-align: left; text-indent: 0; margin: .4em 0 .8em; }
        .figure { max-width: 100%; break-inside: avoid; page-break-inside: avoid; text-align: center; margin: 1.25em auto .75em; }
        .figure img { display: block; max-width: 100%; max-height: 80vh; width: auto; height: auto; margin: 0 auto; }
        .chapter-title { font-size: 1.65em; font-weight: 700; line-height: 1.45; text-align: center; text-indent: 0; margin: 0 0 1.15em; break-before: page; page-break-before: always; }
        .chapter-number { font-family: "Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC", "Microsoft YaHei", sans-serif; font-size: 1.32em; font-weight: 700; line-height: 1.45; text-align: center; text-indent: 0; margin: 12vh 0 1.2em; break-before: page; page-break-before: always; }
        .chapter-number + .chapter-title { break-before: avoid; page-break-before: avoid; margin-top: 0; }
        .part-number { font-size: 1.45em; font-weight: 700; line-height: 1.45; text-align: center; margin-top: 14vh; }
        .section-heading { font-size: 1.18em; font-weight: 700; line-height: 1.5; text-align: center; text-indent: 0; margin: 1.8em 0 .9em; break-after: avoid; page-break-after: avoid; }
        .minor-heading { font-size: 1.05em; font-weight: 700; line-height: 1.5; text-align: left; text-indent: 0; margin: 1.35em 0 .65em; break-after: avoid; page-break-after: avoid; }
        blockquote.epigraph { margin: 1.4em 2em; text-indent: 0; font-size: .95em; line-height: 1.7; }
        .epigraph-attribution { margin: -.9em 2em 1.3em; text-indent: 0; text-align: right; font-size: .9em; }
        .noteref { font-size: .72em; line-height: 0; vertical-align: super; text-decoration: none; margin-left: .08em; }
        .index-entry { font-size: .9em; line-height: 1.55; text-indent: 0; text-align: left; margin: 0; }
        .notes { break-before: page; page-break-before: always; }
        .notes-title { font-size: 1.55em; font-weight: 700; text-align: center; margin: 14vh 0 2em; }
        .endnote-chapter { margin: 0 0 2.2em; }
        .endnote-chapter h2 { font-size: 1.1em; font-weight: 700; margin: 1.5em 0 .7em; text-align: left; }
        .endnote-chapter ol { margin: 0; padding-left: 2.4em; }
        .endnote-chapter li { font-size: .9em; line-height: 1.6; margin: 0 0 .7em; padding-left: .25em; }
        .note-text { font-size: 1em; line-height: 1.6; margin: 0; text-indent: 0; text-align: justify; }
        .note-number { margin-right: .3em; }
        .backlink { display: inline-block; font-size: .82em; margin-left: .6em; text-indent: 0; }
        .navigation main { max-width: 42em; }
        .navigation h1 { font-size: 1.55em; font-weight: 700; text-align: center; margin: 12vh 0 1.5em; }
        .navigation ol { font-size: 1em; line-height: 1.8; padding-left: 1.5em; }
        .toc-level-2 { margin-left: 1.3em; }
        blockquote { margin: 1em 2em; }
        table { display: block; max-width: 100%; overflow-x: auto; border-collapse: collapse; margin: 1.2em auto; }
        th, td { border: 1px solid currentColor; padding: .35em .5em; vertical-align: top; }
        img { height: auto; max-width: 100%; }
        """
        (oebps / "style.css").write_text(css, encoding="utf-8")

        package_root = etree.Element(
            f"{{{OPF}}}package",
            nsmap={None: OPF, "dc": DC, "dcterms": DCTERMS, "epub": EPUB},
            version="3.0",
        )
        package_root.set("unique-identifier", "bookid")
        metadata = etree.SubElement(package_root, f"{{{OPF}}}metadata")
        book_uuid = uuid.uuid5(uuid.NAMESPACE_URL, source.resolve().as_uri())
        etree.SubElement(metadata, f"{{{DC}}}identifier", id="bookid").text = f"urn:uuid:{book_uuid}"
        etree.SubElement(metadata, f"{{{DC}}}title").text = title
        etree.SubElement(metadata, f"{{{DC}}}creator").text = author
        etree.SubElement(metadata, f"{{{DC}}}language").text = "zh-CN"
        modified = etree.SubElement(metadata, f"{{{OPF}}}meta", property="dcterms:modified")
        modified.text = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        manifest = etree.SubElement(package_root, f"{{{OPF}}}manifest")
        def manifest_item(item_id: str, href: str, media_type: str, properties: str | None = None) -> None:
            attrs = {"id": item_id, "href": href, "media-type": media_type}
            if properties:
                attrs["properties"] = properties
            etree.SubElement(manifest, f"{{{OPF}}}item", **attrs)
        manifest_item("nav", "nav.xhtml", "application/xhtml+xml", "nav")
        manifest_item("front", "front.xhtml", "application/xhtml+xml")
        for i, (file_name, _) in enumerate(section_files, start=1):
            manifest_item(f"section-{i:02d}", file_name, "application/xhtml+xml")
        manifest_item("notes", "notes.xhtml", "application/xhtml+xml")
        manifest_item("css", "style.css", "text/css")
        for image_name in sorted(p.name for p in images_dir.iterdir() if p.is_file()):
            media_type = mimetypes.guess_type(image_name)[0] or "application/octet-stream"
            manifest_item(f"img-{safe_id(Path(image_name).stem)}", f"images/{image_name}", media_type)
        spine = etree.SubElement(package_root, f"{{{OPF}}}spine")
        etree.SubElement(spine, f"{{{OPF}}}itemref", idref="front")
        for i, _ in enumerate(section_files, start=1):
            etree.SubElement(spine, f"{{{OPF}}}itemref", idref=f"section-{i:02d}")
        etree.SubElement(spine, f"{{{OPF}}}itemref", idref="notes")
        etree.ElementTree(package_root).write(str(oebps / "content.opf"), xml_declaration=True, encoding="UTF-8", standalone=True)

    with zipfile.ZipFile(output, "w") as epub_file:
        epub_file.write(package / "mimetype", "mimetype", compress_type=zipfile.ZIP_STORED)
        for path in package.rglob("*"):
            if path.is_file() and path.name != "mimetype":
                epub_file.write(path, path.relative_to(package).as_posix(), compress_type=zipfile.ZIP_DEFLATED)
    shutil.rmtree(package)
    return {"output": str(output), "sections": len(sections), "footnotes": len(footnotes), "images": len(images), "xhtml_files": len(section_files) + 3}


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert a DOCX book into a structured EPUB 3.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(convert_docx(args.source, args.output))


if __name__ == "__main__":
    main()

