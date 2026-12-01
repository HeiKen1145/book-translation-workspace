from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


MARKER = "§ 101.0 官僚的定义"


def patch_document_xml(xml: bytes) -> tuple[bytes, int]:
    needle = f"<w:t>{MARKER}".encode("utf-8")
    replacement = f'<w:br w:type="page"/><w:t>{MARKER}'.encode("utf-8")
    count = xml.count(needle)
    if count != 1:
        raise ValueError(f"expected exactly one {MARKER!r} text node, found {count}")
    # Do not add a duplicate break if this script is ever rerun on the same file.
    start = xml.index(needle)
    prefix = xml[max(0, start - 120):start]
    if b'<w:br w:type="page"/>' in prefix:
        return xml, 0
    return xml.replace(needle, replacement, 1), 1


def patch_docx(source: Path, target: Path) -> None:
    with ZipFile(source, "r") as zin:
        if "word/document.xml" not in zin.namelist():
            raise ValueError("DOCX has no word/document.xml")
        document_xml, changed = patch_document_xml(zin.read("word/document.xml"))
        if changed != 1:
            raise ValueError("document already contains the requested page break")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=target.stem + ".", suffix=".docx", dir=target.parent)
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            with ZipFile(tmp_path, "w", compression=ZIP_DEFLATED) as zout:
                for info in zin.infolist():
                    data = document_xml if info.filename == "word/document.xml" else zin.read(info.filename)
                    zout.writestr(info, data)
            os.replace(tmp_path, target)
        finally:
            if tmp_path.exists():
                tmp_path.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description="Insert a page break before § 101.0 in the localized DOCX.")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    patch_docx(args.input, args.output)
    print(f"patched: {args.output}")


if __name__ == "__main__":
    main()
