from __future__ import annotations

import argparse
import json
import posixpath
import zipfile
from pathlib import Path

from lxml import etree


def resolve(base: str, href: str) -> str:
    target = href.split("#", 1)[0]
    return base if not target else posixpath.normpath(posixpath.join(posixpath.dirname(base), target))


def audit(epub: Path) -> dict:
    with zipfile.ZipFile(epub) as book:
        names = set(book.namelist())
        mimetype_ok = (
            "mimetype" in names
            and book.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
            and book.read("mimetype") == b"application/epub+zip"
        )
        xhtml_names = sorted(
            name for name in names if name.lower().endswith((".xhtml", ".html", ".htm"))
        )
        image_names = sorted(name for name in names if name.startswith("OEBPS/images/"))
        missing: list[dict[str, str]] = []
        internal_links = 0
        noteref_links = 0
        image_refs = 0
        parsed = 0
        anchor_errors: list[dict[str, str]] = []
        duplicate_ids: list[dict[str, str]] = []

        for name in xhtml_names:
            try:
                root = etree.fromstring(book.read(name))
                parsed += 1
            except Exception as exc:
                missing.append({"source": name, "target": "(XML parse)", "error": str(exc)})
                continue

            seen_ids: set[str] = set()
            for element in root.xpath("//*[@id]"):
                ident = element.get("id") or ""
                if ident in seen_ids:
                    duplicate_ids.append({"source": name, "id": ident})
                seen_ids.add(ident)

            for element in root.xpath("//*[local-name()='a'][@href]"):
                href = element.get("href") or ""
                if href.startswith(("http:", "https:", "mailto:")):
                    continue
                internal_links += 1
                if element.get("{http://www.idpf.org/2007/ops}type") == "noteref":
                    noteref_links += 1
                target = resolve(name, href)
                if target and target not in names:
                    missing.append({"source": name, "target": target, "kind": "href"})
                    continue
                if "#" in href:
                    fragment = href.split("#", 1)[1]
                    if fragment and target in names:
                        target_root = etree.fromstring(book.read(target))
                        if not target_root.xpath("//*[@id=$fragment]", fragment=fragment):
                            anchor_errors.append({"source": name, "target": href})

            for element in root.xpath("//*[local-name()='img'][@src]"):
                image_refs += 1
                target = resolve(name, element.get("src") or "")
                if target not in names:
                    missing.append({"source": name, "target": target, "kind": "image"})

        notes_count = 0
        for name in xhtml_names:
            root = etree.fromstring(book.read(name))
            notes_count += len(root.xpath("//*[@*[local-name()='type']='endnote']"))

        return {
            "epub": str(epub),
            "size_bytes": epub.stat().st_size,
            "mimetype_stored": mimetype_ok,
            "xhtml_files": len(xhtml_names),
            "parsed_xhtml": parsed,
            "image_files": len(image_names),
            "image_references": image_refs,
            "endnotes": notes_count,
            "internal_links": internal_links,
            "noteref_links": noteref_links,
            "missing_resources": missing,
            "anchor_errors": anchor_errors,
            "duplicate_ids": duplicate_ids,
            "passed": mimetype_ok
            and parsed == len(xhtml_names)
            and not missing
            and not anchor_errors
            and not duplicate_ids,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit a reflowable EPUB package.")
    parser.add_argument("epub", type=Path)
    parser.add_argument("--json", dest="json_path", type=Path)
    args = parser.parse_args()
    report = audit(args.epub.resolve())
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)
    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(rendered + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
