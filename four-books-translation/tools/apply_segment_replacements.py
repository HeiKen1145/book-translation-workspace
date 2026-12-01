from __future__ import annotations

import argparse
import json
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply exact, reviewed per-segment target-text replacements")
    parser.add_argument("segments", type=Path)
    parser.add_argument("replacements", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    args = parser.parse_args()
    rows = read_jsonl(args.segments)
    edits = json.loads(args.replacements.read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in rows}
    log: list[dict] = []
    for edit in edits:
        segment_id = edit["id"]
        row = by_id.get(segment_id)
        if row is None:
            raise SystemExit(f"Unknown segment id: {segment_id}")
        before = str(row.get("target_text") or "")
        if "new_full" in edit:
            old = before
            new = str(edit["new_full"])
            row["target_text"] = new
        else:
            old = str(edit["old"])
            new = str(edit["new"])
            matches = before.count(old)
            if matches != 1:
                raise SystemExit(f"Expected one exact match in {segment_id}; found {matches}")
            row["target_text"] = before.replace(old, new, 1)
        row["status"] = str(edit.get("status") or "reviewed")
        if "exclusion_reason" in edit:
            row["exclusion_reason"] = str(edit["exclusion_reason"])
        if "source_repair" in edit:
            row["source_repair"] = edit["source_repair"]
        if "target_language_original" in edit:
            row["target_language_original"] = edit["target_language_original"]
        row.setdefault("notes", []).append(f"publishing-review:{edit['issue_id']}")
        log.append({
            "issue_id": edit["issue_id"],
            "segment_id": segment_id,
            "category": edit["category"],
            "before": old,
            "after": new,
            "evidence": edit["evidence"],
            "status": "corrected",
        })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    args.log.parent.mkdir(parents=True, exist_ok=True)
    args.log.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in log), encoding="utf-8")
    print(json.dumps({"segments": len(rows), "applied": len(log)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

