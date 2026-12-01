from __future__ import annotations

import argparse
import json
import os
import tempfile
import zipfile
from copy import deepcopy
from pathlib import Path

from lxml import etree


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def insert_page_break_before_text(document: etree._Element, needle: str) -> bool:
    matches = [
        text
        for text in document.xpath("//w:t", namespaces=NS)
        if needle in (text.text or "")
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one page-break anchor, found {len(matches)}: {needle!r}")
    text = matches[0]
    value = text.text or ""
    offset = value.index(needle)
    run = text.getparent()
    parent = run.getparent() if run is not None else None
    if run is None or run.tag != w("r") or parent is None:
        raise ValueError("Page-break anchor is not in a normal Word run")
    previous = run.getprevious()
    if previous is not None and previous.find("w:br[@w:type='page']", NS) is not None:
        return False

    rpr = run.find("w:rPr", NS)

    def text_run(content: str) -> etree._Element:
        new_run = etree.Element(w("r"))
        if rpr is not None:
            new_run.append(deepcopy(rpr))
        new_text = etree.SubElement(new_run, w("t"))
        new_text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        new_text.text = content
        return new_run

    parts: list[etree._Element] = []
    if offset:
        parts.append(text_run(value[:offset]))
    break_run = etree.Element(w("r"))
    if rpr is not None:
        break_run.append(deepcopy(rpr))
    etree.SubElement(break_run, w("br")).set(w("type"), "page")
    parts.append(break_run)
    parts.append(text_run(value[offset:]))

    index = parent.index(run)
    parent.remove(run)
    for part in reversed(parts):
        parent.insert(index, part)
    return True


def patch_footnotes(
    input_path: Path,
    output_path: Path,
    *,
    break_before_text: str | None = None,
) -> dict[str, object]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        prefix="footnote-pagination-",
        suffix=".docx",
        dir=output_path.parent,
        delete=False,
    )
    temp_path = Path(handle.name)
    handle.close()
    changed_ids: list[int] = []
    try:
        with zipfile.ZipFile(input_path, "r") as source:
            if "word/footnotes.xml" not in source.namelist():
                raise ValueError("DOCX has no word/footnotes.xml part")
            root = etree.fromstring(source.read("word/footnotes.xml"))
            document = etree.fromstring(source.read("word/document.xml"))
            note_ids: list[int] = []
            for note in root.findall("w:footnote", NS):
                note_id = int(note.get(w("id"), "-1"))
                if note_id < 1:
                    continue
                note_ids.append(note_id)
                paragraphs = note.findall("w:p", NS)
                text_length = len("".join(note.xpath(".//w:t/text()", namespaces=NS)))
                keep_together = text_length <= 700
                for index, paragraph in enumerate(paragraphs):
                    ppr = paragraph.find("w:pPr", NS)
                    if ppr is None:
                        ppr = etree.Element(w("pPr"))
                        paragraph.insert(0, ppr)
                    changed = False
                    keep_next = ppr.find("w:keepNext", NS)
                    if keep_together and index < len(paragraphs) - 1 and keep_next is None:
                        ppr.append(etree.Element(w("keepNext")))
                        changed = True
                    elif not keep_together and keep_next is not None:
                        ppr.remove(keep_next)
                        changed = True
                    keep_lines = ppr.find("w:keepLines", NS)
                    if keep_together and keep_lines is None:
                        ppr.append(etree.Element(w("keepLines")))
                        changed = True
                    elif not keep_together and keep_lines is not None:
                        ppr.remove(keep_lines)
                        changed = True
                    if changed and note_id not in changed_ids:
                        changed_ids.append(note_id)

            footnotes_replacement = etree.tostring(
                root,
                xml_declaration=True,
                encoding="UTF-8",
                standalone="yes",
            )
            page_break_added = False
            document_replacement = source.read("word/document.xml")
            if break_before_text:
                page_break_added = insert_page_break_before_text(document, break_before_text)
                document_replacement = etree.tostring(
                    document,
                    xml_declaration=True,
                    encoding="UTF-8",
                    standalone="yes",
                )
            with zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as target:
                for item in source.infolist():
                    if item.filename == "word/footnotes.xml":
                        data = footnotes_replacement
                    elif item.filename == "word/document.xml":
                        data = document_replacement
                    else:
                        data = source.read(item.filename)
                    target.writestr(item, data)
        os.replace(temp_path, output_path)
    finally:
        if temp_path.exists():
            temp_path.unlink()
    return {
        "footnote_ids": sorted(note_ids),
        "changed_ids": sorted(changed_ids),
        "rule": "keepLines for notes up to 700 characters; longer notes may flow across pages",
        "page_break_before_text": break_before_text,
        "page_break_added": page_break_added,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Keep each true OOXML footnote together on one page when it fits."
    )
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--break-before-text")
    args = parser.parse_args()
    report = patch_footnotes(
        args.input,
        args.output,
        break_before_text=args.break_before_text,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
