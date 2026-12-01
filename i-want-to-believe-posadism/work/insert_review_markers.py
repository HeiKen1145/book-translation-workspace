"""Insert citation anchors at unique, page-verified translation phrases."""
import argparse
import json
from pathlib import Path


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("decisions", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)

    rows = read_jsonl(args.base)
    decisions = read_jsonl(args.decisions)
    by_id = {row["id"]: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate segment IDs")

    changes = []
    for decision in decisions:
        row = by_id.get(decision["id"])
        if row is None:
            raise ValueError(f"Unknown segment ID: {decision['id']}")
        target = row.get("target_text", "")
        anchor = decision["after"]
        marker = decision["marker"]
        if target.count(anchor) != 1:
            raise ValueError(f"Anchor must occur exactly once: {decision['id']} {anchor!r}")
        if marker in target:
            raise ValueError(f"Marker already exists: {decision['id']} {marker}")
        before = target
        row["target_text"] = target.replace(anchor, anchor + marker, 1)
        row.setdefault("notes", []).append(decision["rationale"])
        changes.append({"id": row["id"], "source_locator": row["source_locator"],
                        "before_target_text": before, "after_target_text": row["target_text"],
                        "marker": marker, "anchor": anchor})

    args.output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    args.output.with_suffix(".changes.jsonl").write_text(
        "".join(json.dumps(change, ensure_ascii=False) + "\n" for change in changes), encoding="utf-8")
    print(json.dumps({"segments": len(rows), "markers_inserted": len(changes), "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
