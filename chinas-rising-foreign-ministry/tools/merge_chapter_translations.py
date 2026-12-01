from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


EXCLUDED_STATUSES = {"excluded", "retain_source"}
SUPERSCRIPT_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def number_counts(text: str) -> Counter[str]:
    return Counter(NUMBER.findall(text.translate(SUPERSCRIPT_MAP)))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", required=True, type=Path)
    parser.add_argument("--translations", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()

    segments = read_jsonl(args.segments)
    translations = read_jsonl(args.translations)
    expected_ids = [
        str(row["id"])
        for row in segments
        if str(row.get("status", "")) not in EXCLUDED_STATUSES
    ]
    expected = set(expected_ids)

    counts = Counter(str(row.get("id", "")) for row in translations)
    duplicates = sorted(segment_id for segment_id, count in counts.items() if count > 1)
    translation_by_id = {str(row["id"]): row for row in translations}
    missing = sorted(expected - set(translation_by_id))
    extra = sorted(set(translation_by_id) - expected)
    empty = sorted(
        segment_id
        for segment_id in expected & set(translation_by_id)
        if not str(translation_by_id[segment_id].get("target_text", "")).strip()
    )
    if duplicates or missing or extra or empty:
        raise SystemExit(
            json.dumps(
                {
                    "duplicates": duplicates,
                    "missing": missing,
                    "extra": extra,
                    "empty": empty,
                },
                ensure_ascii=False,
                indent=2,
            )
        )

    numeric_warnings: list[dict[str, object]] = []
    for row in segments:
        segment_id = str(row["id"])
        if segment_id not in expected:
            continue
        target = str(translation_by_id[segment_id]["target_text"]).strip()
        row["target_text"] = target
        row["status"] = str(translation_by_id[segment_id].get("status", "draft"))

        source_numbers = number_counts(str(row.get("normalized_text", row.get("source_text", ""))))
        target_numbers = number_counts(target)
        missing_numbers = {
            number: count - target_numbers[number]
            for number, count in source_numbers.items()
            if count > target_numbers[number]
        }
        if missing_numbers:
            numeric_warnings.append(
                {
                    "id": segment_id,
                    "missing_source_number_occurrences": missing_numbers,
                }
            )

    by_id = {str(row["id"]): row for row in segments}
    bracket_warnings: list[dict[str, object]] = []
    for row in segments:
        if str(row["id"]) not in expected or row.get("continues_from"):
            continue
        group_ids = [str(row["id"])]
        combined = str(row.get("target_text", ""))
        cursor = row
        while cursor.get("continues_in"):
            next_id = str(cursor["continues_in"])
            cursor = by_id[next_id]
            group_ids.append(next_id)
            combined += str(cursor.get("target_text", ""))
        for opening, closing in (("（", "）"), ("“", "”")):
            if combined.count(opening) != combined.count(closing):
                bracket_warnings.append(
                    {
                        "ids": group_ids,
                        "pair": opening + closing,
                        "counts": [combined.count(opening), combined.count(closing)],
                    }
                )

    args.output.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in segments) + "\n",
        encoding="utf-8",
    )
    args.report.write_text(
        json.dumps(
            {
                "segments_total": len(segments),
                "translatable_segments": len(expected_ids),
                "translations_loaded": len(translations),
                "duplicates": duplicates,
                "missing": missing,
                "extra": extra,
                "empty": empty,
                "numeric_warnings": numeric_warnings,
                "bracket_warnings": bracket_warnings,
                "status_counts": dict(Counter(str(row.get("status", "")) for row in segments)),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
