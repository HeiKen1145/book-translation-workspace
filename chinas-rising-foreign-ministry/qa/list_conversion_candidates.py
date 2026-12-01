from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


HYPHENATED = re.compile(r"\b([A-Za-z]{2,})-\s+([a-z]{2,})\b")
DIGIT_LETTER = re.compile(r"\b(?:\d+[IOl]\d*|[IOl]\d+)\b")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in args.segments.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report: list[dict[str, object]] = []
    for row in rows:
        text = row.get("normalized_text", row.get("source_text", ""))
        hyphens = [
            {"display": match.group(0), "joined": match.group(1) + match.group(2)}
            for match in HYPHENATED.finditer(text)
        ]
        digit_letters = [match.group(0) for match in DIGIT_LETTER.finditer(text)]
        if hyphens or digit_letters:
            report.append(
                {
                    "id": row.get("id"),
                    "hyphen_candidates": hyphens,
                    "digit_letter_candidates": digit_letters,
                }
            )
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
