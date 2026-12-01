from __future__ import annotations

import argparse
import json
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("translations", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--chapter")
    args = parser.parse_args()
    rows = read_jsonl(args.segments)
    translations = [item for path in args.translations for item in read_jsonl(path)]
    by_id = {row["id"]: row for row in rows}
    seen: set[str] = set()
    for item in translations:
        segment_id = item["id"]
        if segment_id in seen:
            raise SystemExit(f"duplicate translation id: {segment_id}")
        if segment_id not in by_id:
            raise SystemExit(f"unknown translation id: {segment_id}")
        seen.add(segment_id)
        by_id[segment_id]["target_text"] = item["target_text"]
        by_id[segment_id]["status"] = item.get("status", "draft")
        if "target_language_original" in item:
            by_id[segment_id]["target_language_original"] = item["target_language_original"]
        if "source_repair" in item:
            by_id[segment_id]["source_repair"] = item["source_repair"]
    if args.chapter:
        missing = [
            row["id"] for row in rows
            if row.get("chapter") == args.chapter
            and row.get("status") not in {"reviewed", "approved", "retain_source", "excluded"}
        ]
        if missing:
            raise SystemExit(f"chapter {args.chapter} incomplete: {missing}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    print(json.dumps({"segments": len(rows), "merged": len(seen), "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
