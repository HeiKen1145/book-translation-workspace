from __future__ import annotations

import argparse
import html
import json
import mimetypes
import re
import shutil
import tempfile
import uuid
import zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

from lxml import etree

from build_full_book import (
    CHAPTER_META,
    EPIGRAPH_IDS,
    PART_ORDER,
    SUPERSCRIPT,
    SUPERSCRIPT_MAP,
    make_groups,
    prepare_footnotes,
    read_jsonl,
    table_matrix,
)


FILE_MAP = {
    "front": "front.xhtml",
    "introduction": "introduction.xhtml",
    "1": "chapter-1.xhtml",
    "2": "chapter-2.xhtml",
    "3": "chapter-3.xhtml",
    "4": "chapter-4.xhtml",
    "5": "chapter-5.xhtml",
    "conclusion": "conclusion.xhtml",
    "appendix-a": "appendix-a.xhtml",
    "appendix-b": "appendix-b.xhtml",
    "references": "references.xhtml",
    "index": "index.xhtml",
}

SECTION_LABELS = {
    "front": "前置部分",
    "references": "参考文献",
    "index": "索引（中文重建）",
}

MEDIA_TYPES = {
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".gif": "image/gif",
}


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def xhtml_document(title: str, body: str) -> str:
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="zh-Hans" lang="zh-Hans">
<head>
  <meta charset="utf-8"/>
  <title>{esc(title)}</title>
  <link rel="stylesheet" type="text/css" href="styles/epub.css"/>
</head>
<body>
{body}
</body>
</html>
'''


def text_with_notes(
    text: str,
    local_to_global: dict[int, int],
    ref_counts: Counter[int],
    referenced: list[int],
) -> str:
    chunks: list[str] = []
    cursor = 0
    for match in SUPERSCRIPT.finditer(text):
        chunks.append(esc(text[cursor : match.start()]))
        local_number = int(match.group(0).translate(SUPERSCRIPT_MAP))
        global_number = local_to_global.get(local_number)
        if global_number is None:
            chunks.append(f"<sup>{local_number}</sup>")
        else:
            ref_counts[global_number] += 1
            ref_id = f"fnref-{global_number}-{ref_counts[global_number]}"
            chunks.append(
                f'<a id="{ref_id}" href="#fn-{global_number}" epub:type="noteref" '
                f'role="doc-noteref">{global_number}</a>'
            )
            referenced.append(global_number)
        cursor = match.end()
    chunks.append(esc(text[cursor:]))
    return "".join(chunks).replace("\n", "<br/>")


def render_table(matrix: list[list[str]], local_map: dict[int, int], refs: Counter[int], referenced: list[int]) -> str:
    if not matrix:
        return ""
    rows: list[str] = ["<table>"]
    for row_index, row in enumerate(matrix):
        cell_tag = "th" if row_index == 0 else "td"
        cells = "".join(
            f"<{cell_tag}>{text_with_notes(value, local_map, refs, referenced)}</{cell_tag}>" for value in row
        )
        rows.append(f"<tr>{cells}</tr>")
    rows.append("</table>")
    return "\n".join(rows)


def render_notes(note_numbers: list[int], note_texts: dict[int, str], ref_counts: Counter[int]) -> str:
    if not note_numbers:
        return ""
    lines = ['<section class="footnotes" epub:type="footnotes" role="doc-endnotes">', "<h2>注释</h2>"]
    for number in note_numbers:
        backlink = f'<a class="footnote-back" href="#fnref-{number}-1" aria-label="返回正文">{number}</a>'
        lines.append(
            f'<aside id="fn-{number}" epub:type="footnote" role="doc-footnote"><p>{backlink}. '
            f'{esc(note_texts[number]).replace(chr(10), "<br/>")}</p></aside>'
        )
    lines.append("</section>")
    return "\n".join(lines)


def render_front(groups, local_map, note_texts) -> tuple[str, list[dict], list[int]]:
    ref_counts: Counter[int] = Counter()
    referenced: list[int] = []
    lines = ['<main epub:type="frontmatter">']
    processed_tables: set[int] = set()
    nav_items: list[dict] = []

    for group in groups:
        if group.kind == "table_cell":
            number = int(group.locator["table"])
            if number in processed_tables:
                continue
            if not processed_tables:
                lines.append('<h1 id="abbreviations">缩略语表</h1>')
                nav_items.append({"title": "缩略语表", "href": "front.xhtml#abbreviations"})
            lines.append(render_table(table_matrix(groups, number), local_map, ref_counts, referenced))
            processed_tables.add(number)
            continue
        if not group.target or group.first_id == "front-s0054":
            continue
        content = text_with_notes(group.target, local_map, ref_counts, referenced)
        segment_id = esc(group.first_id)
        if group.first_id in {"front-s0001", "front-s0034"}:
            lines.append(f'<h1 id="{segment_id}" class="book-title">{content}</h1>')
        elif group.first_id in {"front-s0002", "front-s0056"}:
            lines.append(f'<h2 id="{segment_id}">{content}</h2>')
            nav_items.append({"title": group.target, "href": f"front.xhtml#{group.first_id}"})
        elif group.first_id == "front-s0035":
            lines.append(f'<p id="{segment_id}" class="subtitle">{content}</p>')
        elif group.first_id in {"front-s0036", "front-s0037"}:
            lines.append(f'<p id="{segment_id}" class="center no-indent">{content}</p>')
        elif "front-s0038" <= group.first_id <= "front-s0053":
            lines.append(f'<p id="{segment_id}" class="copyright no-indent">{content}</p>')
        else:
            lines.append(f'<p id="{segment_id}" class="front-text no-indent">{content}</p>')

    lines.append(render_notes(sorted(set(referenced)), note_texts, ref_counts))
    lines.append("</main>")
    return "\n".join(lines), nav_items, referenced


def copy_image(source: Path, oebps: Path, preferred_name: str) -> str:
    suffix = source.suffix.lower()
    target_name = preferred_name if preferred_name.lower().endswith(suffix) else preferred_name + suffix
    target = oebps / "images" / target_name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        shutil.copy2(source, target)
    return f"images/{target_name}"


def render_chapter(
    chapter: str,
    groups,
    local_map: dict[int, int],
    note_texts: dict[int, str],
    media_dir: Path,
    figure_two: Path,
    oebps: Path,
) -> tuple[str, list[dict], list[int], list[str]]:
    number, title, title_ids = CHAPTER_META[chapter]
    ref_counts: Counter[int] = Counter()
    referenced: list[int] = []
    copied_images: list[str] = []
    nav_items: list[dict] = []
    lines = [
        '<main epub:type="bodymatter">',
        f'<section id="chapter-title" epub:type="chapter">',
        f'<p class="chapter-number no-indent">{esc(number)}</p>',
        f'<h1>{esc(title).replace(chr(10), "<br/>")}</h1>',
    ]
    epigraph_ids = EPIGRAPH_IDS.get(chapter, set())
    epigraphs = [group for group in groups if group.first_id in epigraph_ids]
    if epigraphs:
        lines.append('<blockquote class="epigraph">')
        for group in epigraphs:
            css = " attribution" if group is epigraphs[-1] else ""
            content = text_with_notes(group.target, local_map, ref_counts, referenced)
            lines.append(f'<p class="no-indent{css}" id="{esc(group.first_id)}">{content}</p>')
        lines.append("</blockquote>")

    processed_tables: set[int] = set()
    for group in groups:
        if group.first_id in title_ids or group.first_id in epigraph_ids or group.kind == "endnote":
            continue
        if group.kind == "table_cell":
            table_number = int(group.locator["table"])
            if table_number in processed_tables:
                continue
            lines.append(render_table(table_matrix(groups, table_number), local_map, ref_counts, referenced))
            processed_tables.add(table_number)
            continue
        if group.assets:
            if group.first_id == "ch03-s0052":
                href = copy_image(figure_two, oebps, "figure-2-zh.png")
                copied_images.append(href)
                lines.append(f'<figure id="{esc(group.first_id)}"><img src="{href}" alt="中国外交场域示意图"/></figure>')
            else:
                for asset in group.assets:
                    source = media_dir / Path(asset).name
                    if source.exists():
                        href = copy_image(source, oebps, Path(asset).name)
                        copied_images.append(href)
                        lines.append(f'<figure id="{esc(group.first_id)}"><img src="{href}" alt="书中插图"/></figure>')
            if group.target == "[Source figure]" or group.first_id == "ch03-s0052":
                continue
        if not group.target:
            continue
        content = text_with_notes(group.target, local_map, ref_counts, referenced)
        segment_id = esc(group.first_id)
        if group.kind == "heading":
            lines.append(f'<h2 id="{segment_id}">{content}</h2>')
            nav_items.append({"title": group.target, "href": f"{FILE_MAP[chapter]}#{group.first_id}"})
        elif group.kind == "quotation":
            lines.append(f'<blockquote id="{segment_id}"><p class="blockquote">{content}</p></blockquote>')
        elif group.kind == "caption":
            lines.append(f'<p id="{segment_id}" class="caption no-indent">{content}</p>')
        else:
            css = "no-indent" if chapter == "appendix-b" else ""
            lines.append(f'<p id="{segment_id}" class="{css}">{content}</p>')

    chapter_notes = sorted(local_map.values())
    lines.append(render_notes(chapter_notes, note_texts, ref_counts))
    lines.extend(["</section>", "</main>"])
    return "\n".join(lines), nav_items, referenced, copied_images


def render_references(groups) -> str:
    entries = [
        f'<p id="{esc(group.first_id)}" class="bibliography no-indent">{esc(group.target)}</p>'
        for group in groups
        if group.kind != "heading" and group.target
    ]
    return "\n".join(
        ['<main epub:type="backmatter"><section epub:type="bibliography">', '<h1 id="references">参考文献</h1>', *entries, "</section></main>"]
    )


def render_index(index_entries: list[dict]) -> str:
    lines = [
        '<main epub:type="backmatter"><section epub:type="index">',
        '<h1 id="index">索引（中文重建）</h1>',
        '<p class="index-note no-indent">页码对应本项目同时交付的中文 PDF 成书版。</p>',
        '<dl class="index-list">',
    ]
    for entry in index_entries:
        pages = "、".join(str(page) for page in entry.get("pages", []))
        see = f'（见“{esc(entry["see"])}”）' if entry.get("see") else ""
        lines.append(f'<dt>{esc(entry["term"])}</dt><dd>{esc(pages)}{see}</dd>')
    lines.extend(["</dl>", "</section></main>"])
    return "\n".join(lines)


def nav_document(nav_tree: list[dict]) -> str:
    def render_items(items: list[dict]) -> str:
        lines = ["<ol>"]
        for item in items:
            lines.append(f'<li><a href="{esc(item["href"])}">{esc(item["title"])}</a>')
            if item.get("children"):
                lines.append(render_items(item["children"]))
            lines.append("</li>")
        lines.append("</ol>")
        return "\n".join(lines)

    body = (
        '<nav epub:type="toc" id="toc"><h1>目录</h1>'
        + render_items(nav_tree)
        + '</nav><nav epub:type="landmarks" hidden="hidden"><ol>'
        + '<li><a epub:type="bodymatter" href="introduction.xhtml">正文</a></li>'
        + '<li><a epub:type="bibliography" href="references.xhtml">参考文献</a></li>'
        + '<li><a epub:type="index" href="index.xhtml">索引</a></li>'
        + "</ol></nav>"
    )
    return xhtml_document("目录", body)


def build_opf(book_id: str, xhtml_files: list[str], image_hrefs: list[str]) -> str:
    manifest = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="css" href="styles/epub.css" media-type="text/css"/>',
    ]
    spine: list[str] = []
    for index, filename in enumerate(xhtml_files, start=1):
        item_id = f"text-{index}"
        manifest.append(f'<item id="{item_id}" href="{esc(filename)}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="{item_id}"/>')
    for index, href in enumerate(sorted(set(image_hrefs)), start=1):
        media_type = MEDIA_TYPES.get(Path(href).suffix.lower()) or mimetypes.guess_type(href)[0] or "application/octet-stream"
        manifest.append(f'<item id="image-{index}" href="{esc(href)}" media-type="{media_type}"/>')
    return f'''<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="book-id" version="3.0" xml:lang="zh-Hans">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="book-id">urn:uuid:{book_id}</dc:identifier>
    <dc:title>崛起中的中国外交部：强势外交的实践与表征</dc:title>
    <dc:creator>骆明辉</dc:creator>
    <dc:language>zh-Hans</dc:language>
    <dc:publisher>斯坦福大学出版社（原版）</dc:publisher>
    <dc:date>2026-08-07</dc:date>
    <meta property="dcterms:modified">2026-08-07T13:00:00Z</meta>
  </metadata>
  <manifest>
    {''.join(manifest)}
  </manifest>
  <spine>
    {''.join(spine)}
  </spine>
</package>
'''


def write_epub(root: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.name != "mimetype":
                archive.write(path, path.relative_to(root).as_posix())


def validate_epub(path: Path, expected_footnotes: int) -> dict:
    xml_parser = etree.XMLParser(resolve_entities=False, no_network=True)
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        errors: list[str] = []
        if not infos or infos[0].filename != "mimetype":
            errors.append("mimetype is not first")
        elif infos[0].compress_type != zipfile.ZIP_STORED:
            errors.append("mimetype is compressed")
        elif archive.read("mimetype") != b"application/epub+zip":
            errors.append("mimetype value is invalid")
        if len(names) != len(set(names)):
            errors.append("duplicate ZIP entries")

        parsed: dict[str, etree._Element] = {}
        for name in names:
            if name.endswith((".xhtml", ".xml", ".opf")):
                try:
                    parsed[name] = etree.fromstring(archive.read(name), parser=xml_parser)
                except etree.XMLSyntaxError as exc:
                    errors.append(f"invalid XML {name}: {exc}")

        opf = parsed.get("OEBPS/content.opf")
        if opf is None:
            errors.append("missing content.opf")
            manifest_items = []
            spine_refs = []
        else:
            ns = {"opf": "http://www.idpf.org/2007/opf"}
            manifest_items = opf.xpath("//opf:manifest/opf:item", namespaces=ns)
            spine_refs = opf.xpath("//opf:spine/opf:itemref", namespaces=ns)
            manifest_ids = {item.get("id") for item in manifest_items}
            for item in manifest_items:
                target = str(PurePosixPath("OEBPS") / unquote(item.get("href")))
                if target not in names:
                    errors.append(f"manifest target missing: {target}")
            for itemref in spine_refs:
                if itemref.get("idref") not in manifest_ids:
                    errors.append(f"spine idref missing: {itemref.get('idref')}")

        ids_by_file: dict[str, set[str]] = {}
        for name, root in parsed.items():
            if name.endswith(".xhtml"):
                ids_by_file[name] = set(root.xpath("//@id"))
        for name, root in parsed.items():
            if not name.endswith(".xhtml"):
                continue
            for href in root.xpath("//@href"):
                parsed_href = urlparse(href)
                if parsed_href.scheme or href.startswith(("mailto:", "tel:")):
                    continue
                target_file = str((PurePosixPath(name).parent / unquote(parsed_href.path)).as_posix()) if parsed_href.path else name
                if target_file not in names:
                    errors.append(f"broken link target: {name} -> {href}")
                    continue
                if parsed_href.fragment and parsed_href.fragment not in ids_by_file.get(target_file, set()):
                    errors.append(f"broken fragment: {name} -> {href}")

        note_ids: set[str] = set()
        note_refs: list[str] = []
        for name, root in parsed.items():
            if not name.endswith(".xhtml"):
                continue
            note_ids.update(root.xpath('//@id[starts-with(., "fn-")]'))
            note_refs.extend(root.xpath('//@href[starts-with(., "#fn-")]'))
        unique_note_targets = {href[1:] for href in note_refs}
        if len(note_ids) != expected_footnotes:
            errors.append(f"footnote ID count {len(note_ids)} != {expected_footnotes}")
        if unique_note_targets != note_ids:
            errors.append("footnote references and note IDs differ")

    report = {
        "path": str(path.resolve()),
        "file_size_bytes": path.stat().st_size,
        "zip_entries": len(names),
        "xhtml_documents": sum(name.endswith(".xhtml") for name in names),
        "manifest_items": len(manifest_items),
        "spine_items": len(spine_refs),
        "footnotes": len(note_ids),
        "footnote_references": len(note_refs),
        "errors": errors,
        "valid": not errors,
    }
    if errors:
        raise ValueError(json.dumps(report, ensure_ascii=False, indent=2))
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", type=Path, required=True)
    parser.add_argument("--media-dir", type=Path, required=True)
    parser.add_argument("--figure-two", type=Path, required=True)
    parser.add_argument("--index-json", type=Path, required=True)
    parser.add_argument("--css", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    rows = read_jsonl(args.segments)
    groups = make_groups(rows)
    by_chapter = {chapter: [group for group in groups if group.chapter == chapter] for chapter in PART_ORDER}
    local_maps, note_texts = prepare_footnotes(by_chapter)
    index_entries = json.loads(args.index_json.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory(prefix="book-epub-") as temp_name:
        root = Path(temp_name)
        (root / "META-INF").mkdir(parents=True)
        oebps = root / "OEBPS"
        (oebps / "styles").mkdir(parents=True)
        (root / "META-INF" / "container.xml").write_text(
            '''<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
''',
            encoding="utf-8",
        )
        css = args.css.read_text(encoding="utf-8") + '''

.book-title, .subtitle, .center, .chapter-number { text-align: center; text-indent: 0; }
.book-title { margin-top: 25%; }
.subtitle { font-size: 1.3em; font-weight: bold; }
.chapter-number { font-family: sans-serif; letter-spacing: .2em; margin-top: 20%; }
.copyright { font-size: .85em; }
.epigraph { margin-left: 25%; }
.attribution { text-align: right; }
.caption { font-size: .9em; text-align: center; margin: .5em 0 1.2em; }
figure { margin: 1.2em auto .4em; text-align: center; }
.footnotes { border-top: 1px solid currentColor; margin-top: 2em; padding-top: 1em; }
.footnotes aside { break-inside: avoid; }
.footnote-back { text-decoration: none; }
.bibliography { margin-bottom: .6em; }
.index-list dt { font-weight: bold; margin-top: .45em; }
.index-list dd { margin-left: 2em; }
'''
        (oebps / "styles" / "epub.css").write_text(css, encoding="utf-8")

        xhtml_files: list[str] = []
        image_hrefs: list[str] = []
        nav_tree: list[dict] = []
        all_referenced: list[int] = []

        front_body, front_nav, front_refs = render_front(by_chapter["front"], {}, note_texts)
        (oebps / FILE_MAP["front"]).write_text(xhtml_document("前置部分", front_body), encoding="utf-8")
        xhtml_files.append(FILE_MAP["front"])
        nav_tree.append({"title": "前置部分", "href": FILE_MAP["front"], "children": front_nav})
        all_referenced.extend(front_refs)

        for chapter in ("introduction", "1", "2", "3", "4", "5", "conclusion", "appendix-a", "appendix-b"):
            body, children, refs, images = render_chapter(
                chapter,
                by_chapter[chapter],
                local_maps.get(chapter, {}),
                note_texts,
                args.media_dir,
                args.figure_two,
                oebps,
            )
            filename = FILE_MAP[chapter]
            title = "　".join(CHAPTER_META[chapter][:2]).replace("\n", "")
            (oebps / filename).write_text(xhtml_document(title, body), encoding="utf-8")
            xhtml_files.append(filename)
            nav_tree.append({"title": title, "href": filename + "#chapter-title", "children": children})
            all_referenced.extend(refs)
            image_hrefs.extend(images)

        references_name = FILE_MAP["references"]
        (oebps / references_name).write_text(
            xhtml_document("参考文献", render_references(by_chapter["references"])), encoding="utf-8"
        )
        xhtml_files.append(references_name)
        nav_tree.append({"title": "参考文献", "href": references_name + "#references"})

        index_name = FILE_MAP["index"]
        (oebps / index_name).write_text(xhtml_document("索引（中文重建）", render_index(index_entries)), encoding="utf-8")
        xhtml_files.append(index_name)
        nav_tree.append({"title": "索引（中文重建）", "href": index_name + "#index"})

        (oebps / "nav.xhtml").write_text(nav_document(nav_tree), encoding="utf-8")
        book_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, "chinas-rising-foreign-ministry:zh-Hans:2026-08-07"))
        (oebps / "content.opf").write_text(build_opf(book_uuid, xhtml_files, image_hrefs), encoding="utf-8")

        if sorted(set(all_referenced)) != sorted(note_texts):
            missing = sorted(set(note_texts) - set(all_referenced))
            extra = sorted(set(all_referenced) - set(note_texts))
            raise ValueError(f"footnote reference mismatch before packaging: missing={missing}, extra={extra}")
        write_epub(root, args.output)

    report = validate_epub(args.output, len(note_texts))
    report.update(
        {
            "semantic_groups": len(groups),
            "index_entries": len(index_entries),
            "images": len(set(image_hrefs)),
            "footnote_numbering": "continuous_1_to_171",
            "format": "EPUB 3 reflowable",
        }
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
