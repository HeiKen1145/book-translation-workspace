from __future__ import annotations

import os
import re
import tempfile
import zipfile
from copy import deepcopy
from pathlib import Path

from lxml import etree


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PKGREL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_NS = "http://www.w3.org/XML/1998/namespace"
NS = {"w": W_NS, "rel": PKGREL_NS, "ct": CT_NS}
REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes"
CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"
MARKER = re.compile(r"\[\[FN(\d{2,6})\]\]")


def w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def xml_bytes(root: etree._Element) -> bytes:
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone="yes")


def ensure_relationship(root: etree._Element) -> None:
    relationships = root.findall(f"{{{PKGREL_NS}}}Relationship")
    if any(item.get("Type") == REL_TYPE for item in relationships):
        return
    used = []
    for item in relationships:
        match = re.fullmatch(r"rId(\d+)", item.get("Id", ""))
        if match:
            used.append(int(match.group(1)))
    rel = etree.SubElement(root, f"{{{PKGREL_NS}}}Relationship")
    rel.set("Id", f"rId{max(used, default=0) + 1}")
    rel.set("Type", REL_TYPE)
    rel.set("Target", "footnotes.xml")


def ensure_content_type(root: etree._Element) -> None:
    for override in root.findall(f"{{{CT_NS}}}Override"):
        if override.get("PartName") == "/word/footnotes.xml":
            override.set("ContentType", CONTENT_TYPE)
            return
    override = etree.SubElement(root, f"{{{CT_NS}}}Override")
    override.set("PartName", "/word/footnotes.xml")
    override.set("ContentType", CONTENT_TYPE)


def ensure_styles(root: etree._Element) -> None:
    style_ids = {style.get(w("styleId")) for style in root.findall("w:style", NS)}
    if "FootnoteText" not in style_ids:
        style = etree.SubElement(root, w("style"))
        style.set(w("type"), "paragraph")
        style.set(w("customStyle"), "1")
        style.set(w("styleId"), "FootnoteText")
        etree.SubElement(style, w("name")).set(w("val"), "Footnote Text")
        etree.SubElement(style, w("basedOn")).set(w("val"), "Normal")
        ppr = etree.SubElement(style, w("pPr"))
        spacing = etree.SubElement(ppr, w("spacing"))
        spacing.set(w("before"), "0")
        spacing.set(w("after"), "0")
        spacing.set(w("line"), "240")
        spacing.set(w("lineRule"), "auto")
        indent = etree.SubElement(ppr, w("ind"))
        indent.set(w("left"), "288")
        indent.set(w("hanging"), "288")
        rpr = etree.SubElement(style, w("rPr"))
        fonts = etree.SubElement(rpr, w("rFonts"))
        fonts.set(w("ascii"), "Times New Roman")
        fonts.set(w("hAnsi"), "Times New Roman")
        fonts.set(w("eastAsia"), "Noto Serif SC")
        fonts.set(w("cs"), "Times New Roman")
        etree.SubElement(rpr, w("sz")).set(w("val"), "16")
        etree.SubElement(rpr, w("szCs")).set(w("val"), "16")
    if "FootnoteReference" not in style_ids:
        style = etree.SubElement(root, w("style"))
        style.set(w("type"), "character")
        style.set(w("customStyle"), "1")
        style.set(w("styleId"), "FootnoteReference")
        etree.SubElement(style, w("name")).set(w("val"), "Footnote Reference")
        rpr = etree.SubElement(style, w("rPr"))
        etree.SubElement(rpr, w("vertAlign")).set(w("val"), "superscript")
        etree.SubElement(rpr, w("sz")).set(w("val"), "14")
        etree.SubElement(rpr, w("szCs")).set(w("val"), "14")


def ensure_settings(root: etree._Element) -> None:
    footnote_pr = root.find("w:footnotePr", NS)
    if footnote_pr is None:
        footnote_pr = etree.SubElement(root, w("footnotePr"))
    ids = {item.get(w("id")) for item in footnote_pr.findall("w:footnote", NS)}
    for note_id in ("-1", "0"):
        if note_id not in ids:
            etree.SubElement(footnote_pr, w("footnote")).set(w("id"), note_id)


def ensure_continuous_numbering(document: etree._Element) -> None:
    """Remove section-level restart properties unsupported by LibreOffice.

    Footnote ids are already unique and sequential across the book.  Leaving the
    numbering continuous makes Word and LibreOffice render the same visible
    numbers instead of LibreOffice displaying zero after the first section.
    """
    for sect_pr in document.xpath("//w:sectPr", namespaces=NS):
        footnote_pr = sect_pr.find("w:footnotePr", NS)
        if footnote_pr is None:
            continue
        for child_name in ("numRestart", "numStart"):
            child = footnote_pr.find(f"w:{child_name}", NS)
            if child is not None:
                footnote_pr.remove(child)
        if len(footnote_pr) == 0:
            sect_pr.remove(footnote_pr)


def reference_run(note_id: int) -> etree._Element:
    run = etree.Element(w("r"))
    rpr = etree.SubElement(run, w("rPr"))
    etree.SubElement(rpr, w("rStyle")).set(w("val"), "FootnoteReference")
    etree.SubElement(run, w("footnoteReference")).set(w("id"), str(note_id))
    return run


def replace_markers(
    document: etree._Element,
    notes: dict[int, str],
) -> tuple[list[int], dict[int, str]]:
    expected = set(notes)
    found: list[int] = []
    for text in list(document.xpath(".//w:t", namespaces=NS)):
        value = text.text or ""
        matches = list(MARKER.finditer(value))
        if not matches:
            continue
        run = text.getparent()
        if run is None or run.tag != w("r"):
            raise ValueError("Footnote marker is not inside a Word run")
        parent = run.getparent()
        if parent is None:
            raise ValueError("Footnote marker run has no parent")
        rpr = run.find("w:rPr", NS)
        parts: list[etree._Element] = []
        cursor = 0
        for match in matches:
            if match.start() > cursor:
                plain = etree.Element(w("r"))
                if rpr is not None:
                    plain.append(deepcopy(rpr))
                plain_text = etree.SubElement(plain, w("t"))
                plain_text.text = value[cursor:match.start()]
                parts.append(plain)
            note_id = int(match.group(1))
            found.append(note_id)
            parts.append(reference_run(len(found)))
            cursor = match.end()
        if cursor < len(value):
            plain = etree.Element(w("r"))
            if rpr is not None:
                plain.append(deepcopy(rpr))
            plain_text = etree.SubElement(plain, w("t"))
            plain_text.text = value[cursor:]
            parts.append(plain)
        index = parent.index(run)
        parent.remove(run)
        for offset, part in enumerate(parts):
            parent.insert(index + offset, part)
    if set(found) != expected or len(found) != len(expected):
        raise ValueError(f"Footnote marker mismatch: found={found}, expected={sorted(expected)}")
    renumbered_notes = {
        display_id: notes[source_id]
        for display_id, source_id in enumerate(found, 1)
    }
    return found, renumbered_notes


def make_separator(root: etree._Element, note_id: int, note_type: str, child: str) -> None:
    note = etree.SubElement(root, w("footnote"))
    note.set(w("type"), note_type)
    note.set(w("id"), str(note_id))
    paragraph = etree.SubElement(note, w("p"))
    run = etree.SubElement(paragraph, w("r"))
    etree.SubElement(run, w(child))


def make_footnotes(notes: dict[int, str]) -> etree._Element:
    root = etree.Element(w("footnotes"), nsmap={"w": W_NS})
    make_separator(root, -1, "separator", "separator")
    make_separator(root, 0, "continuationSeparator", "continuationSeparator")
    for note_id, note_text in sorted(notes.items()):
        note = etree.SubElement(root, w("footnote"))
        note.set(w("id"), str(note_id))
        paragraph = etree.SubElement(note, w("p"))
        ppr = etree.SubElement(paragraph, w("pPr"))
        etree.SubElement(ppr, w("pStyle")).set(w("val"), "FootnoteText")
        etree.SubElement(ppr, w("keepLines"))
        ref_run = etree.SubElement(paragraph, w("r"))
        ref_rpr = etree.SubElement(ref_run, w("rPr"))
        etree.SubElement(ref_rpr, w("rStyle")).set(w("val"), "FootnoteReference")
        etree.SubElement(ref_run, w("footnoteRef"))
        text_run = etree.SubElement(paragraph, w("r"))
        text = etree.SubElement(text_run, w("t"))
        text.set(f"{{{XML_NS}}}space", "preserve")
        text.text = " " + note_text
    return root


def apply_true_footnotes(input_path: Path, output_path: Path, notes: dict[int, str]) -> dict[str, object]:
    expected = set(notes)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(prefix="footnotes-", suffix=".docx", dir=output_path.parent, delete=False)
    temp_path = Path(handle.name)
    handle.close()
    try:
        with zipfile.ZipFile(input_path, "r") as source:
            document = etree.fromstring(source.read("word/document.xml"))
            styles = etree.fromstring(source.read("word/styles.xml"))
            settings = etree.fromstring(source.read("word/settings.xml"))
            relationships = etree.fromstring(source.read("word/_rels/document.xml.rels"))
            content_types = etree.fromstring(source.read("[Content_Types].xml"))
            found, renumbered_notes = replace_markers(document, notes)
            ensure_continuous_numbering(document)
            ensure_styles(styles)
            ensure_settings(settings)
            ensure_relationship(relationships)
            ensure_content_type(content_types)
            replacements = {
                "word/document.xml": xml_bytes(document),
                "word/styles.xml": xml_bytes(styles),
                "word/settings.xml": xml_bytes(settings),
                "word/_rels/document.xml.rels": xml_bytes(relationships),
                "[Content_Types].xml": xml_bytes(content_types),
                "word/footnotes.xml": xml_bytes(make_footnotes(renumbered_notes)),
            }
            with zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as target:
                existing = set()
                for item in source.infolist():
                    existing.add(item.filename)
                    target.writestr(item, replacements.get(item.filename, source.read(item.filename)))
                for name, data in replacements.items():
                    if name not in existing:
                        target.writestr(name, data)
        os.replace(temp_path, output_path)
    finally:
        if temp_path.exists():
            temp_path.unlink()
    return {
        "footnote_source_references": found,
        "footnote_references": list(range(1, len(found) + 1)),
        "footnote_ids": list(range(1, len(found) + 1)),
    }
