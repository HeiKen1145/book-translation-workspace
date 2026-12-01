from __future__ import annotations

import argparse
import json
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a normalized publishing-review issue log from exact correction records")
    parser.add_argument("segments", type=Path)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    by_id = {row["id"]: row for row in read_jsonl(args.segments)}
    out: list[dict] = []
    seen: set[str] = set()
    for path in args.logs:
        for item in read_jsonl(path):
            issue_id = item["issue_id"]
            if issue_id in seen:
                raise SystemExit(f"duplicate issue id: {issue_id}")
            seen.add(issue_id)
            row = by_id[item["segment_id"]]
            out.append({
                "issue_id": issue_id,
                "segment_id": item["segment_id"],
                "chapter": row.get("chapter"),
                "kind": row.get("kind"),
                "source_locator": row.get("source_locator", {}),
                "severity": item.get("severity", "medium"),
                "category": item["category"],
                "before": item.get("before", ""),
                "after": item.get("after", ""),
                "evidence": item["evidence"],
                "decision": item.get("decision", "corrected"),
                "status": item.get("status", "closed"),
            })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in out), encoding="utf-8")
    print(json.dumps({"issues": len(out), "output": str(args.output)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
