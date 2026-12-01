from __future__ import annotations

import argparse
import json
import zipfile
from collections import Counter
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit EPUB media disposition and DOCX embedding")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--docx", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    rows = read_jsonl(args.manifest)
    included = [r for r in rows if str(r.get("disposition", "")).startswith("include:")]
    unresolved = [r["asset_id"] for r in rows if not r.get("disposition")]
    missing_derivatives = [r["asset_id"] for r in included if not r.get("derivative_path")]
    docx_media = []
    if args.docx:
        with zipfile.ZipFile(args.docx) as zf:
            docx_media = [name for name in zf.namelist() if name.startswith("word/media/")]
    report = {
        "passed": not unresolved and not missing_derivatives and (not args.docx or len(docx_media) >= len(included)),
        "assets": len(rows),
        "included": len(included),
        "roles": dict(Counter(r.get("role") for r in rows)),
        "unresolved": unresolved,
        "missing_derivatives": missing_derivatives,
        "docx_media_files": len(docx_media),
        "docx_media_names": docx_media,
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
