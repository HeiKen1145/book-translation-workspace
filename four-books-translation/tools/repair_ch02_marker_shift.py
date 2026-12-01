#!/usr/bin/env python3
"""Repair the single chapter-2 footnote-marker omission in Haunted by Chaos.

The translated text for 2-s0098 omitted FN0357.  Every later marker through
2-s0112 was consequently one number low.  This script applies the narrow,
auditable correction to both the merged segment store and the affected
translation batches, while preserving all prose unchanged.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


MARKER = re.compile(r"\[\[FN(\d{4})\]\]")
SHIFT_IDS = {f"2-s{number:04d}" for number in range(99, 113)}


def repair_target(segment_id: str, text: str) -> tuple[str, bool]:
    if segment_id == "2-s0098":
        if "[[FN0357]]" in text:
            return text, False
        anchor = "中美和解的故事讲得太多，因而既耳熟能详，又常被误解。"
        if anchor not in text:
            raise ValueError(f"expected insertion anchor missing in {segment_id}")
        return text.replace(anchor, anchor + "[[FN0357]]", 1), True

    if segment_id not in SHIFT_IDS:
        return text, False

    def increment(match: re.Match[str]) -> str:
        value = int(match.group(1))
        if 357 <= value <= 385:
            return f"[[FN{value + 1:04d}]]"
        return match.group(0)

    repaired = MARKER.sub(increment, text)
    return repaired, repaired != text


def repair_file(path: Path) -> int:
    rows: list[dict] = []
    changed = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        target = str(row.get("target_text", ""))
        repaired, did_change = repair_target(str(row.get("id", "")), target)
        if did_change:
            row["target_text"] = repaired
            notes = row.setdefault("notes", [])
            if isinstance(notes, list) and "qa-fix:chapter-2-footnote-marker-shift" not in notes:
                notes.append("qa-fix:chapter-2-footnote-marker-shift")
            changed += 1
        rows.append(row)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    return changed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    report = {}
    for path in args.paths:
        report[str(path)] = repair_file(path)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
