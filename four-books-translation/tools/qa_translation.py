from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


MARKER = re.compile(r"\[\[FN\d{4}\]\]")
NUMBER = re.compile(r"(?<![A-Za-z])\d+(?:[.,]\d+)*(?![A-Za-z])")
LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z’'\-]{2,}")
MOJIBAKE = re.compile(r"[�锟绗澶姘鍊€]")


def normalized_numbers(text: str) -> Counter[str]:
    return Counter(token.replace(",", "") for token in NUMBER.findall(text))


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only QA for reviewed bilingual book segments")
    parser.add_argument("segments", type=Path)
    parser.add_argument("--chapter")
    args = parser.parse_args()

    all_rows = [
        json.loads(line)
        for line in args.segments.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rows = [row for row in all_rows if args.chapter is None or str(row.get("chapter")) == args.chapter]
    status_counts = Counter(row.get("status") for row in rows)
    kind_counts = Counter(row.get("kind") for row in rows)
    chapter_counts: dict[str, Counter[str]] = defaultdict(Counter)
    mojibake_ids: list[str] = []
    whitespace_ids: list[str] = []
    latin_heavy: list[dict[str, object]] = []
    number_mismatches: list[dict[str, object]] = []
    marker_mismatches: list[str] = []

    for row in rows:
        chapter_counts[str(row.get("chapter"))][str(row.get("status"))] += 1
        target = str(row.get("target_text", ""))
        # Cross-page extraction repairs preserve the immutable source block in
        # ``source_text`` and place the complete semantic unit in
        # ``normalized_text``.  Translation QA must compare against that
        # canonical layer or continuation-only numbers and markers are
        # misreported as translator additions.
        source = str(row.get("normalized_text") or row.get("source_text", ""))
        if MOJIBAKE.search(target):
            mojibake_ids.append(str(row["id"]))
        if re.search(r"[ \t]{2,}|\s+$", target):
            whitespace_ids.append(str(row["id"]))
        if row.get("status") != "excluded" and MARKER.findall(source) != MARKER.findall(target):
            marker_mismatches.append(str(row["id"]))
        if row.get("status") in {"reviewed", "approved"} and row.get("kind") not in {"endnote"}:
            latin_words = LATIN_WORD.findall(MARKER.sub("", target))
            if len(latin_words) >= 10:
                latin_heavy.append({"id": row["id"], "latin_words": len(latin_words), "sample": target[:180]})
            source_numbers = normalized_numbers(source)
            target_numbers = normalized_numbers(target)
            if source_numbers != target_numbers:
                number_mismatches.append(
                    {
                        "id": row["id"],
                        "source_only": dict(source_numbers - target_numbers),
                        "target_only": dict(target_numbers - source_numbers),
                    }
                )

    report = {
        "segments": len(all_rows),
        "scope_segments": len(rows),
        "chapter_filter": args.chapter,
        "status_counts": status_counts,
        "kind_counts": kind_counts,
        "chapter_status_counts": chapter_counts,
        "mojibake_ids": mojibake_ids,
        "whitespace_ids": whitespace_ids,
        "marker_mismatches": marker_mismatches,
        "latin_heavy": latin_heavy,
        "number_mismatches": number_mismatches,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2, default=dict))
    if mojibake_ids or marker_mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
