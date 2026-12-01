from __future__ import annotations

import importlib.metadata as metadata
import json


PACKAGES = ("python-docx", "reportlab", "pdfplumber", "pypdf", "pdf2image", "Pillow")


def main() -> None:
    print(json.dumps({name: metadata.version(name) for name in PACKAGES}, sort_keys=True))


if __name__ == "__main__":
    main()
