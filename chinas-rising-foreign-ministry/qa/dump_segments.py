from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int, default=30)
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in args.segments.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rows = [row for row in rows if row["status"] not in {"excluded", "retain_source"}]
    for index, row in enumerate(rows[args.start : args.start + args.count], start=args.start):
        print(f"@@ {index:03d} {row['id']} [{row['kind']}]")
        print(row["normalized_text"])
        print()


if __name__ == "__main__":
    main()
