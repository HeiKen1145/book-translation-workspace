from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


TRANSLATABLE = {
    "front_matter",
    "chapter_title",
    "heading",
    "paragraph",
    "quotation",
    "caption",
    "table_cell",
    "endnote",
}


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def join_text(left: str, right: str) -> str:
    left = left.rstrip()
    right = right.lstrip()
    if left and right and left[-1].isalnum() and right[0] in "?!,.;:":
        return left + right
    if left.endswith("–") and right and right[0].isdigit():
        return left + right
    return left + " " + right


def groups(rows: list[dict]) -> list[dict]:
    by_id = {row["id"]: row for row in rows}
    consumed: set[str] = set()
    result: list[dict] = []
    for row in rows:
        if row["id"] in consumed:
            continue
        if row.get("status") not in {"untranslated", "draft", "reviewed"}:
            continue
        if row.get("kind") not in TRANSLATABLE:
            continue
        if row.get("continues_from"):
            continue
        ids = [row["id"]]
        text = row.get("normalized_text") or row.get("source_text", "")
        cursor = row
        while cursor.get("continues_in"):
            next_id = cursor["continues_in"]
            nxt = by_id[next_id]
            consumed.add(next_id)
            text = join_text(text, nxt.get("normalized_text") or nxt.get("source_text", ""))
            ids.append(next_id)
            cursor = nxt
        consumed.add(row["id"])
        result.append(
            {
                "ids": ids,
                "kind": row["kind"],
                "chapter": row.get("chapter", ""),
                "source": text,
                "word_count": len(text.split()),
            }
        )
    return result


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int, default=12)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    items = groups(load(args.path))
    selected = items[args.start : args.start + args.count]
    if args.json:
        print(json.dumps({"total": len(items), "selected": selected}, ensure_ascii=False, indent=2))
        return
    print(f"TOTAL_GROUPS={len(items)} SELECTED={args.start}:{args.start + len(selected)}")
    for index, item in enumerate(selected, args.start):
        print(f"\n@@GROUP {index} | {','.join(item['ids'])} | {item['kind']} | {item['word_count']} words")
        print(item["source"])


if __name__ == "__main__":
    main()
