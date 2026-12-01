from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}


def qn(local: str) -> str:
    return f"{{{W}}}{local}"


def patch(input_path: Path, output_path: Path, note_id: int, half_points: int) -> None:
    with zipfile.ZipFile(input_path, "r") as zin:
        data = {name: zin.read(name) for name in zin.namelist()}
    root = etree.fromstring(data["word/footnotes.xml"])
    notes = root.xpath(f"./w:footnote[@w:id='{note_id}']", namespaces=NS)
    if len(notes) != 1:
        raise ValueError(f"footnote id {note_id} not found exactly once")
    for run in notes[0].xpath(".//w:r", namespaces=NS):
        rpr = run.find("w:rPr", NS)
        if rpr is None:
            rpr = etree.Element(qn("rPr"))
            run.insert(0, rpr)
        for name in ("sz", "szCs"):
            el = rpr.find(f"w:{name}", NS)
            if el is None:
                el = etree.SubElement(rpr, qn(name))
            el.set(qn("val"), str(half_points))
    data["word/footnotes.xml"] = etree.tostring(
        root, xml_declaration=True, encoding="UTF-8", standalone="yes"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, content in data.items():
            zout.writestr(name, content)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--note-id", type=int, default=10)
    parser.add_argument("--half-points", type=int, default=15)
    args = parser.parse_args()
    patch(args.input, args.output, args.note_id, args.half_points)


if __name__ == "__main__":
    main()
