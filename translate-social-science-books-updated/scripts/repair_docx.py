from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"w": W, "r": R}
RID = f"{{{R}}}id"
ANCHOR = f"{{{W}}}anchor"
HISTORY = f"{{{W}}}history"


def repair(source: Path, output: Path) -> dict:
    if source.resolve() == output.resolve():
        raise ValueError("refusing to repair a DOCX in place")
    if output.exists():
        raise FileExistsError(f"output already exists: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(output.suffix + ".tmp")
    repaired = []
    with ZipFile(source) as src:
        names = set(src.namelist())
        document_name = "word/document.xml"
        rels_name = "word/_rels/document.xml.rels"
        if document_name not in names or rels_name not in names:
            raise ValueError("DOCX is missing document.xml or document.xml.rels")

        document = etree.fromstring(src.read(document_name))
        rels = etree.fromstring(src.read(rels_name))
        for rel in list(rels):
            target = rel.get("Target", "")
            rel_type = rel.get("Type", "")
            mode = rel.get("TargetMode", "")
            if not (target.startswith("#") and rel_type.endswith("/hyperlink") and not mode):
                continue
            rel_id = rel.get("Id")
            anchor = target[1:]
            links = document.xpath(f"//w:hyperlink[@r:id='{rel_id}']", namespaces=NS)
            for link in links:
                link.attrib.pop(RID, None)
                link.set(ANCHOR, anchor)
                link.set(HISTORY, "1")
            rels.remove(rel)
            repaired.append({"relationship_id": rel_id, "anchor": anchor, "links": len(links)})

        with ZipFile(temp, "w", compression=ZIP_DEFLATED) as dst:
            for info in src.infolist():
                if info.filename == document_name:
                    data = etree.tostring(document, xml_declaration=True, encoding="UTF-8", standalone=True)
                elif info.filename == rels_name:
                    data = etree.tostring(rels, xml_declaration=True, encoding="UTF-8", standalone=True)
                else:
                    data = src.read(info.filename)
                dst.writestr(info, data)

    with ZipFile(temp) as check:
        bad_member = check.testzip()
        if bad_member:
            temp.unlink(missing_ok=True)
            raise ValueError(f"repaired DOCX contains corrupt member: {bad_member}")

    try:
        from docx import Document

        doc = Document(temp)
        paragraph_count = len(doc.paragraphs)
    except Exception:
        temp.unlink(missing_ok=True)
        raise

    os.replace(temp, output)
    return {
        "source": str(source.resolve()),
        "output": str(output.resolve()),
        "repaired_relationships": repaired,
        "python_docx_open": True,
        "paragraphs": paragraph_count,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Repair invalid internal DOCX bookmark relationships in a copy.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not args.source.is_file():
        parser.error(f"source file does not exist: {args.source}")
    report = repair(args.source, args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
