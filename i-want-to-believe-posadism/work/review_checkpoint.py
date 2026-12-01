"""Apply explicit translation decisions with reversible review logs."""
import argparse
import collections
import json
from pathlib import Path

def load(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]

def main():
    parser = argparse.ArgumentParser()
    for name in ("base", "decisions", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    rows, decisions = load(args.base), load(args.decisions)
    ids, update_ids = [r["id"] for r in rows], [d["id"] for d in decisions]
    if len(ids) != len(set(ids)) or len(update_ids) != len(set(update_ids)):
        raise ValueError("Duplicate segment IDs")
    if set(update_ids) - set(ids):
        raise ValueError("Unknown segment ID")
    if args.output.exists():
        raise FileExistsError(args.output)
    updates, changes = {d["id"]: d for d in decisions}, []
    for row in rows:
        if row["id"] not in updates:
            continue
        before = dict(row)
        for key, value in updates[row["id"]].items():
            if key in ("id", "source_text", "source_locator"):
                continue
            row[key] = list(dict.fromkeys(row.get(key, []) + value)) if key == "notes" else value
        changes.append({"id": row["id"], "source_locator": row["source_locator"], "before": before, "after": dict(row)})
    args.output.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    args.output.with_suffix(".changes.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in changes), encoding="utf-8")
    print(json.dumps({"segments": len(rows), "updates": len(changes), "status": collections.Counter(r["status"] for r in rows), "output": str(args.output)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
