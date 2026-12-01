from __future__ import annotations

import argparse
import json
import posixpath
import zipfile
from pathlib import Path

import pdfplumber
from lxml import etree


def compare(pdf: Path, epub: Path) -> dict:
    with pdfplumber.open(pdf) as document:
        pdf_pages = len(document.pages)
        first_page = document.pages[0]
        pdf_size_pt = [round(float(first_page.width), 2), round(float(first_page.height), 2)]
        pdf_image_items = 0
        pdf_image_pages: list[int] = []
        for page_no, page in enumerate(document.pages, start=1):
            count = len(page.images)
            pdf_image_items += count
            if count:
                pdf_image_pages.append(page_no)

    with zipfile.ZipFile(epub) as book:
        names = set(book.namelist())
        xhtml_names = sorted(name for name in names if name.lower().endswith((".xhtml", ".html", ".htm")))
        epub_images = sorted(name for name in names if name.startswith("OEBPS/images/") and not name.endswith("/"))
        heading_count = 0
        heading_text: list[str] = []
        image_refs = 0
        notes = 0
        for name in xhtml_names:
            root = etree.fromstring(book.read(name))
            for element in root.xpath("//*[local-name()='h1' or local-name()='h2' or local-name()='h3']"):
                text = "".join(element.itertext()).strip()
                if text:
                    heading_count += 1
                    if len(heading_text) < 40:
                        heading_text.append(text)
            image_refs += len(root.xpath("//*[local-name()='img'][@src]"))
            notes += len(root.xpath("//*[@*[local-name()='type']='endnote']"))

        return {
            "pdf": str(pdf),
            "epub": str(epub),
            "pdf_pages": pdf_pages,
            "pdf_page_size_pt": pdf_size_pt,
            "pdf_image_items": pdf_image_items,
            "pdf_image_pages": pdf_image_pages,
            "epub_xhtml_files": len(xhtml_names),
            "epub_image_files": len(epub_images),
            "epub_image_references": image_refs,
            "epub_endnotes": notes,
            "epub_heading_count": heading_count,
            "epub_heading_sample": heading_text,
            "image_count_match": pdf_image_items == len(epub_images) == image_refs,
            "status": "pass" if pdf_image_items == len(epub_images) == image_refs else "review",
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare structural/layout signals between a PDF and an EPUB.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("epub", type=Path)
    parser.add_argument("--json", dest="json_path", type=Path)
    args = parser.parse_args()
    report = compare(args.pdf.resolve(), args.epub.resolve())
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)
    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(rendered + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
