from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import statistics
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable
from urllib.parse import unquote

from lxml import etree, html


BLOCK_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "td", "th", "figcaption"}
SKIP_STEMS = {
    "cover", "title", "titlepage", "halftitle", "copyright", "contents", "toc",
    "endorsements", "series",
}
NOTE_CLASS = re.compile(r"(?:^|\s)(?:fn\d*|footnote|endnote|note)(?:\s|$)", re.I)
SPACE = re.compile(r"\s+")
LEADING_NOTE_NUMBER = re.compile(r"^\s*(?:\[?\d+[\].)]?|[ivxlcdm]+[.)])\s*", re.I)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_text(value: str) -> str:
    value = value.replace("\u00ad", "").replace("\u00a0", " ")
    return SPACE.sub(" ", value).strip()


def decode_xhtml(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "windows-1252"):
        try:
            value = data.decode(encoding)
            return re.sub(r"^\s*<\?xml[^>]*\?>", "", value, count=1)
        except UnicodeDecodeError:
            continue
    value = data.decode("utf-8", errors="replace")
    return re.sub(r"^\s*<\?xml[^>]*\?>", "", value, count=1)


def local_name(element) -> str:
    if not isinstance(element.tag, str):
        return ""
    tag = element.tag
    if tag.startswith("{"):
        return tag.rsplit("}", 1)[-1].lower()
    if ":" in tag:
        return tag.rsplit(":", 1)[-1].lower()
    return tag.lower()


def ancestor_block(element):
    cursor = element
    while cursor is not None and local_name(cursor) not in {"p", "li", "td", "th"}:
        cursor = cursor.getparent()
    return cursor


def has_note_class(element) -> bool:
    cursor = element
    while cursor is not None:
        if NOTE_CLASS.search(cursor.get("class", "")):
            return True
        if local_name(cursor) in {"body", "html"}:
            break
        cursor = cursor.getparent()
    return False


def resolve_href(current_name: str, href: str) -> tuple[str, str] | None:
    if not href or href.startswith(("http://", "https://", "mailto:")):
        return None
    raw_path, _, fragment = href.partition("#")
    raw_path = unquote(raw_path)
    fragment = unquote(fragment)
    if not fragment:
        return None
    if raw_path:
        target_path = posixpath.normpath(posixpath.join(posixpath.dirname(current_name), raw_path))
    else:
        target_path = current_name
    return target_path, fragment


def part_key(name: str, headings: list[str]) -> str:
    stem = PurePosixPath(name).stem.lower()
    joined = " ".join(headings[:3]).lower()
    first = headings[0].strip().lower() if headings else ""
    if first in {"notes", "endnotes"} or re.search(r"(?:^|_)nts(?:_|$)", stem):
        return "notes"
    if first in {"contents", "table of contents"} or re.search(r"(?:^|_)toc(?:_|$)", stem):
        return "contents"
    if re.search(r"(?:^|_)cop(?:_|$)", stem):
        return "copyright"
    if "conclusion" in joined or stem in {"conc", "conclusion"}:
        return "conclusion"
    if "acknowledg" in joined or stem.startswith("ack"):
        return "acknowledgements"
    if "bibliograph" in joined or "bibliograph" in stem or stem == "references":
        return "bibliography"
    if "index" in joined or stem.startswith("index"):
        return "index"
    if "abbreviation" in joined or "abbreviation" in stem:
        return "abbreviations"
    if "illustration" in joined or stem == "fig":
        return "illustrations"
    if stem.startswith("intro") or joined.strip() == "introduction":
        return "introduction"
    if re.search(r"(?:^|_)itr(?:_|$)", stem):
        return "introduction"
    if re.search(r"(?:^|_)prl(?:_|$)", stem):
        return "prologue"
    if re.search(r"(?:^|_)epl(?:_|$)", stem):
        return "epilogue"
    if stem.startswith("preface"):
        return "preface"
    if stem.startswith("part"):
        match = re.search(r"(\d+)", stem)
        return f"part-{match.group(1)}" if match else stem
    chapter_match = re.search(r"chapter0*(\d+)", stem)
    if chapter_match:
        return str(int(chapter_match.group(1)))
    compact_match = re.fullmatch(r"c0*(\d+)", stem)
    if compact_match:
        return str(int(compact_match.group(1)))
    embedded_match = re.search(r"(?:^|_)c0*(\d+)(?:_|$)", stem)
    if embedded_match:
        return str(int(embedded_match.group(1)))
    if re.search(r"(?:^|_)ded(?:_|$)", stem):
        return "front-matter"
    if re.search(r"(?:^|_)ack(?:_|$)", stem):
        return "acknowledgements"
    if stem in {"dedication", "fm01"}:
        return "front-matter"
    return stem


def kind_for(element, part: str) -> str:
    tag = local_name(element)
    cls = element.get("class", "").lower()
    if part == "index":
        return "index_entry"
    if part == "bibliography":
        return "bibliography"
    if part in {"acknowledgements", "preface", "front-matter", "abbreviations", "illustrations"}:
        return "front_matter"
    if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        if tag in {"h1", "h2"} and re.fullmatch(r"\d+", clean_text(element.text_content())):
            return "chapter_title"
        return "heading"
    if tag in {"td", "th"}:
        return "table_cell"
    if tag == "figcaption" or "caption" in cls:
        return "caption"
    if "quote" in cls or cls in {"bq", "bs"}:
        return "quotation"
    return "paragraph"


def semantic_blocks(document) -> Iterable:
    for element in document.xpath("//body//*"):
        tag = local_name(element)
        if tag not in BLOCK_TAGS:
            continue
        if tag == "li" and element.xpath("./p"):
            continue
        if tag in {"td", "th"} and element.xpath(".//p"):
            continue
        text = clean_text(element.text_content())
        if text:
            yield element


@dataclass
class EpubDocument:
    name: str
    root: object
    part: str
    is_note_document: bool


def opf_spine(zf: zipfile.ZipFile) -> tuple[str, list[str]]:
    container = etree.fromstring(zf.read("META-INF/container.xml"))
    rootfile = container.xpath("//*[local-name()='rootfile']/@full-path")[0]
    opf = etree.fromstring(zf.read(rootfile))
    manifest = {
        item.get("id"): item.get("href")
        for item in opf.xpath("//*[local-name()='manifest']/*[local-name()='item']")
    }
    base = posixpath.dirname(rootfile)
    spine = []
    for itemref in opf.xpath("//*[local-name()='spine']/*[local-name()='itemref']"):
        href = manifest.get(itemref.get("idref"))
        if href:
            spine.append(posixpath.normpath(posixpath.join(base, unquote(href))))
    return rootfile, spine


def render_inline(
    element,
    current_name: str,
    note_numbers: dict[tuple[str, str], int],
    marker_numbers: dict[tuple[str, str], int],
) -> str:
    parts: list[str] = []

    def visit(node) -> None:
        node_id = node.get("id") if hasattr(node, "get") else None
        if node is not element and node_id and (current_name, node_id) in marker_numbers:
            parts.append(f"[[FN{marker_numbers[(current_name, node_id)]:04d}]]")
            return
        if node.text:
            parts.append(node.text)
        for child in node:
            if local_name(child) == "a":
                target = resolve_href(current_name, child.get("href", ""))
                if target in note_numbers:
                    parts.append(f"[[FN{note_numbers[target]:04d}]]")
                else:
                    visit(child)
            else:
                visit(child)
            if child.tail:
                parts.append(child.tail)

    visit(element)
    return clean_text("".join(parts))


def extract_epub(source: Path) -> tuple[list[dict], dict]:
    with zipfile.ZipFile(source) as zf:
        _, spine = opf_spine(zf)
        documents: list[EpubDocument] = []
        by_name: dict[str, EpubDocument] = {}
        anchors: dict[tuple[str, str], object] = {}
        for name in spine:
            if not name.lower().endswith((".xhtml", ".html", ".htm")):
                continue
            root = html.fromstring(decode_xhtml(zf.read(name)))
            headings = [clean_text(e.text_content()) for e in root.xpath("//h1|//h2|//h3")]
            part = part_key(name, headings)
            stem = PurePosixPath(name).stem.lower()
            is_note_document = part == "notes" or ("note" in stem and part not in {"front-matter"})
            doc = EpubDocument(name=name, root=root, part=part, is_note_document=is_note_document)
            documents.append(doc)
            by_name[name] = doc
            for element in root.xpath("//*[@id]"):
                anchors[(name, element.get("id"))] = element

        note_targets: dict[tuple[str, str], object] = {}
        for key, element in anchors.items():
            doc = by_name[key[0]]
            if doc.is_note_document or has_note_class(element):
                block = ancestor_block(element)
                if block is not None:
                    note_targets[key] = block

        # Some publisher EPUBs link only from each note back to an empty marker
        # span in the chapter. Build the missing forward relationship explicitly.
        reverse_marker_notes: dict[tuple[str, str], tuple[str, str]] = {}
        for doc in documents:
            if not doc.is_note_document:
                continue
            synthetic = 0
            for backlink in doc.root.xpath("//a[@href]"):
                body_target = resolve_href(doc.name, backlink.get("href", ""))
                if body_target not in anchors or by_name.get(body_target[0], doc).is_note_document:
                    continue
                container = backlink
                while container is not None and local_name(container) != "li":
                    container = container.getparent()
                if container is None:
                    backlink_block = ancestor_block(backlink)
                    container = backlink_block.getprevious() if backlink_block is not None else None
                if container is None:
                    continue
                synthetic += 1
                container_id = container.get("id") or f"reverse-note-{synthetic:04d}"
                note_key = (doc.name, container_id)
                note_targets[note_key] = container
                reverse_marker_notes[body_target] = note_key

        note_numbers: dict[tuple[str, str], int] = {}
        marker_numbers: dict[tuple[str, str], int] = {}
        note_sources: dict[tuple[str, str], tuple[str, str]] = {}
        next_number = 1
        for doc in documents:
            if doc.is_note_document or doc.part in {"contents", "copyright"} or PurePosixPath(doc.name).stem.lower() in SKIP_STEMS:
                continue
            for element in doc.root.xpath("//*"):
                element_id = element.get("id")
                body_key = (doc.name, element_id) if element_id else None
                reverse_target = reverse_marker_notes.get(body_key) if body_key else None
                if reverse_target is not None and reverse_target not in note_numbers:
                    note_numbers[reverse_target] = next_number
                    marker_numbers[body_key] = next_number
                    source_block = ancestor_block(element)
                    source_id = source_block.get("id", "") if source_block is not None else ""
                    note_sources[reverse_target] = (doc.part, source_id)
                    next_number += 1
                if local_name(element) != "a" or not element.get("href"):
                    continue
                target = resolve_href(doc.name, element.get("href", ""))
                if target in note_targets and target not in note_numbers:
                    note_numbers[target] = next_number
                    source_block = ancestor_block(element)
                    source_id = source_block.get("id", "") if source_block is not None else ""
                    note_sources[target] = (doc.part, source_id)
                    next_number += 1

        rows: list[dict] = []
        counters: defaultdict[str, int] = defaultdict(int)
        part_counts: Counter[str] = Counter()
        kind_counts: Counter[str] = Counter()
        image_count = 0
        table_count = 0
        for doc in documents:
            stem = PurePosixPath(doc.name).stem.lower()
            if doc.is_note_document or doc.part in {"contents", "copyright"} or stem in SKIP_STEMS:
                continue
            for element_index, element in enumerate(semantic_blocks(doc.root), start=1):
                if has_note_class(element):
                    continue
                # Do not emit a local notes heading when the following blocks are note containers.
                if local_name(element) in {"h1", "h2", "h3"} and clean_text(element.text_content()).lower() == "notes":
                    continue
                source_text = render_inline(element, doc.name, note_numbers, marker_numbers)
                if not source_text:
                    continue
                counters[doc.part] += 1
                segment_id = f"{doc.part}-s{counters[doc.part]:04d}"
                kind = kind_for(element, doc.part)
                status = "retain_source" if kind == "bibliography" else "untranslated"
                target_text = source_text if status == "retain_source" else ""
                refs = []
                for marker in re.findall(r"\[\[FN(\d{4})\]\]", source_text):
                    refs.append(int(marker))
                assets = [img.get("src") for img in element.xpath(".//img[@src]")]
                image_count += len(assets)
                if local_name(element) in {"td", "th"}:
                    table_count += 1
                row = {
                    "id": segment_id,
                    "chapter": doc.part,
                    "kind": kind,
                    "source_locator": {
                        "file": doc.name,
                        "element": element.get("id"),
                        "block": element_index,
                    },
                    "source_text": source_text,
                    "normalized_text": source_text,
                    "target_text": target_text,
                    "status": status,
                    "term_refs": [],
                    "notes": [],
                }
                if refs:
                    row["note_refs"] = refs
                if assets:
                    row["assets"] = assets
                rows.append(row)
                part_counts[doc.part] += 1
                kind_counts[kind] += 1

        for target, number in sorted(note_numbers.items(), key=lambda item: item[1]):
            block = note_targets[target]
            text = clean_text(block.text_content())
            text = text.replace("GO TO NOTE REFERENCE IN TEXT", "").replace("\u200b", "")
            text = LEADING_NOTE_NUMBER.sub("", text, count=1)
            chapter, source_id = note_sources.get(target, ("notes", ""))
            row = {
                "id": f"fn-{number:04d}",
                "chapter": chapter,
                "kind": "endnote",
                "source_locator": {"file": target[0], "anchor": target[1], "source_element": source_id},
                "source_text": text,
                "normalized_text": text,
                "target_text": "",
                "status": "untranslated",
                "term_refs": [],
                "notes": [f"global_footnote_number:{number}"],
            }
            rows.append(row)
            part_counts[chapter] += 1
            kind_counts["endnote"] += 1

        report = {
            "format": "epub",
            "source": str(source),
            "sha256": sha256(source),
            "spine_documents": len(documents),
            "segments": len(rows),
            "part_counts": dict(part_counts),
            "kind_counts": dict(kind_counts),
            "footnote_markers": len(note_numbers),
            "footnote_targets": len(note_targets),
            "unreferenced_note_targets": len(set(note_targets) - set(note_numbers)),
            "missing_note_targets": 0,
            "images_referenced": image_count,
            "table_cells": table_count,
            "source_word_tokens": sum(len(re.findall(r"[A-Za-z]+(?:['’][A-Za-z]+)?", r["source_text"])) for r in rows),
        }
        return rows, report


def join_lines(lines: list[str]) -> str:
    result = ""
    for line in lines:
        line = clean_text(line)
        if not line:
            continue
        if result.endswith("-") and line[:1].islower():
            result = result[:-1] + line
        elif result:
            result += " " + line
        else:
            result = line
    return result


def pdf_outline_part(title: str) -> str | None:
    """Map major PDF bookmark titles to stable semantic part keys."""
    value = clean_text(title)
    lowered = value.lower()
    part = re.match(r"^part\s+([ivxlcdm]+)\s*[:.\-]", value, re.I)
    if part:
        roman = part.group(1).upper()
        values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
        total = 0
        previous = 0
        for char in reversed(roman):
            current = values[char]
            total += -current if current < previous else current
            previous = max(previous, current)
        return f"part-{total}"
    chapter = re.match(r"^(?:chapter\s+)?(\d+)\s*[.:\-]", value, re.I)
    if chapter:
        return str(int(chapter.group(1)))
    if lowered == "introduction" or lowered.startswith("introduction "):
        return "introduction"
    if lowered == "prologue" or lowered.startswith("prologue "):
        return "prologue"
    if lowered == "conclusion" or lowered.startswith("conclusion "):
        return "conclusion"
    if lowered == "epilogue" or lowered.startswith("epilogue "):
        return "epilogue"
    if lowered in {"notes", "endnotes"}:
        return "notes"
    if lowered in {"references", "bibliography", "further reading"}:
        return "bibliography"
    if "acknowledg" in lowered:
        return "acknowledgements"
    if lowered == "index" or lowered.startswith("index "):
        return "index"
    if lowered in {"contents", "table of contents", "title page", "copyright", "dedication"}:
        return "front-matter"
    if lowered in {"about the author", "about author"}:
        return "about-author"
    return None


def pdf_outline_boundaries(reader) -> dict[int, tuple[str, str]]:
    """Return top-level semantic page boundaries from a PDF outline."""
    candidates: list[tuple[int, str, str, int]] = []

    def walk(items, level: int = 0) -> None:
        for item in items or []:
            if isinstance(item, list):
                walk(item, level + 1)
                continue
            title = clean_text(getattr(item, "title", ""))
            part = pdf_outline_part(title)
            if not part:
                continue
            try:
                page = reader.get_destination_page_number(item) + 1
            except Exception:
                continue
            candidates.append((page, part, title, level))

    walk(reader.outline)
    boundaries: dict[int, tuple[str, str]] = {}
    for page, part, title, level in sorted(candidates, key=lambda item: (item[0], item[3])):
        # Prefer the shallowest recognized bookmark when several share a page.
        if page not in boundaries or level == 0:
            boundaries[page] = (part, title)
    return boundaries


def extract_pdf(source: Path) -> tuple[list[dict], dict]:
    import pdfplumber
    from pypdf import PdfReader

    reader = PdfReader(source)
    outline_boundaries = pdf_outline_boundaries(reader)
    rows: list[dict] = []
    counters: defaultdict[str, int] = defaultdict(int)
    part_counts: Counter[str] = Counter()
    kind_counts: Counter[str] = Counter()
    current_part = "front-matter"
    searchable_pages = 0
    with pdfplumber.open(source) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            if page_number in outline_boundaries:
                current_part = outline_boundaries[page_number][0]
            words = page.extract_words(extra_attrs=["size", "fontname"], keep_blank_chars=False)
            words = [w for w in words if 32 <= float(w["top"]) <= float(page.height) - 32]
            if not words:
                continue
            searchable_pages += 1
            sizes = [float(w.get("size", 0) or 0) for w in words if float(w.get("size", 0) or 0) > 0]
            median_size = statistics.median(sizes) if sizes else 9.5
            line_map: defaultdict[float, list[dict]] = defaultdict(list)
            for word in words:
                line_map[round(float(word["top"]), 1)].append(word)
            lines = []
            for top in sorted(line_map):
                line_words = sorted(line_map[top], key=lambda item: float(item["x0"]))
                text = clean_text(" ".join(str(item["text"]) for item in line_words))
                if (
                    not text
                    or text == "Magical Code of Regulations"
                    or re.fullmatch(r"[ivxlcdm\d]+", text, re.I)
                ):
                    continue
                line_size = max(float(item.get("size", 0) or 0) for item in line_words)
                bold = any("bold" in str(item.get("fontname", "")).lower() for item in line_words)
                lines.append((top, text, line_size, bold))
            groups: list[tuple[str, str, float]] = []
            body_lines: list[str] = []
            last_top = None
            for top, text, size, bold in lines:
                heading = (size >= median_size + 1.2 or bold) and len(text) <= 140
                structural_label = bool(
                    re.match(r"^\((?:\d+|[A-Za-z]|[ivxlcdmIVXLCDM]+)\)\s+", text)
                )
                gap = top - last_top if last_top is not None else 0
                if heading or structural_label or (body_lines and gap > median_size * 2.1):
                    if body_lines:
                        groups.append(("paragraph", join_lines(body_lines), median_size))
                        body_lines = []
                if heading:
                    groups.append(("heading", text, size))
                else:
                    body_lines.append(text)
                last_top = top
            if body_lines:
                groups.append(("paragraph", join_lines(body_lines), median_size))

            for block_index, (kind, text, size) in enumerate(groups, start=1):
                part_match = re.match(r"^Part\s+([IVXLCDM]+)\s*[:.\-]", text, re.I)
                chapter_match = re.fullmatch(r"(?:Chapter\s+)?(\d+)", text, re.I)
                section_match = re.match(r"^§\s*(\d+)\.", text)
                if part_match and kind == "heading" and current_part != "front-matter":
                    mapped_part = pdf_outline_part(text)
                    if mapped_part:
                        current_part = mapped_part
                    kind = "chapter_title"
                elif section_match and kind == "heading" and current_part != "front-matter":
                    # Regulatory section numbers encode the part (101 -> Part I,
                    # 1201 -> Part XII) and therefore override faulty bookmarks.
                    current_part = f"part-{int(section_match.group(1)) // 100}"
                elif text.lower() == "about the author" and kind == "heading":
                    current_part = "about-author"
                    kind = "chapter_title"
                elif chapter_match and kind == "heading":
                    current_part = str(int(chapter_match.group(1)))
                    kind = "chapter_title"
                elif text.lower() == "references" and kind == "heading":
                    kind = "heading"
                counters[current_part] += 1
                segment_id = f"{current_part}-s{counters[current_part]:04d}"
                retain = current_part != "front-matter" and any(
                    prior["chapter"] == current_part and prior["kind"] == "heading"
                    and str(prior["source_text"]).lower() == "references"
                    for prior in rows[-3:]
                )
                if current_part == "notes" and kind == "paragraph":
                    row_kind = "endnote"
                elif current_part == "bibliography" and kind != "heading":
                    row_kind = "bibliography"
                elif current_part == "index" and kind != "heading":
                    row_kind = "index_entry"
                else:
                    row_kind = "bibliography" if retain and kind == "paragraph" else kind
                if row_kind == "bibliography":
                    status = "retain_source"
                elif row_kind == "index_entry":
                    status = "excluded"
                else:
                    status = "untranslated"
                rows.append({
                    "id": segment_id,
                    "chapter": current_part,
                    "kind": row_kind,
                    "source_locator": {"file": source.name, "page": page_number, "block": block_index},
                    "source_text": text,
                    "normalized_text": text,
                    "target_text": text if status == "retain_source" else "",
                    "status": status,
                    "term_refs": [],
                    "notes": [f"source_font_size:{size:.2f}"],
                })
                part_counts[current_part] += 1
                kind_counts[row_kind] += 1

    report = {
        "format": "pdf",
        "source": str(source),
        "sha256": sha256(source),
        "pages": len(reader.pages),
        "searchable_pages": searchable_pages,
        "segments": len(rows),
        "part_counts": dict(part_counts),
        "kind_counts": dict(kind_counts),
        "footnote_markers": 0,
        "outline_boundaries": {
            str(page): {"part": part, "title": title}
            for page, (part, title) in outline_boundaries.items()
        },
        "source_word_tokens": sum(len(re.findall(r"[A-Za-z]+(?:['’][A-Za-z]+)?", r["source_text"])) for r in rows),
    }
    return rows, report


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract an EPUB or text PDF into stable translation segments.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--segments", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    suffix = args.source.suffix.lower()
    if suffix == ".epub":
        rows, report = extract_epub(args.source)
    elif suffix == ".pdf":
        rows, report = extract_pdf(args.source)
    else:
        raise SystemExit(f"unsupported source format: {suffix}")
    args.segments.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.segments.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
