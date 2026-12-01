from __future__ import annotations

import argparse
import json
from pathlib import Path

from epub_media import build_manifest, summary, write_jsonl


def main() -> None:
    parser = argparse.ArgumentParser(description="Inventory and extract EPUB image assets")
    parser.add_argument("epub", type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--extract-root", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    rows = build_manifest(args.epub, extract_root=args.extract_root)
    write_jsonl(rows, args.manifest)
    report = {"source": str(args.epub), **summary(rows)}
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

