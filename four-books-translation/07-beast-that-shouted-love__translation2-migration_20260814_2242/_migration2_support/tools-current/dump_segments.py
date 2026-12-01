from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--chapter", action="append")
    parser.add_argument("--kind", action="append")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.segments.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.chapter:
        wanted = set(args.chapter)
        rows = [row for row in rows if str(row.get("chapter")) in wanted]
    if args.kind:
        wanted_kinds = set(args.kind)
        rows = [row for row in rows if str(row.get("kind")) in wanted_kinds]
    rows = rows[args.start : None if args.limit is None else args.start + args.limit]
    for row in rows:
        print(json.dumps({key: row.get(key) for key in ("id", "chapter", "kind", "source_locator", "source_text", "normalized_text", "target_text", "status")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
