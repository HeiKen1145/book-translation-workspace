from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, required=True)
    args = parser.parse_args()

    project = args.project.resolve()
    source = project / "work/segments-full.normalized.jsonl"
    translations_dir = project / "work/translations"
    output = project / "work/segments-full.translated.jsonl"
    report_path = project / "qa/full-translation-merge-report.json"

    rows = read_jsonl(source)
    by_id = {row["id"]: row for row in rows}
    seen: set[str] = set()
    translation_files = sorted(translations_dir.glob("*.jsonl"))
    group_count = 0

    for translation_file in translation_files:
        for item in read_jsonl(translation_file):
            ids = item.get("ids") or []
            target = item.get("target", "")
            status = item.get("status", "reviewed")
            if not ids:
                raise ValueError(f"missing ids in {translation_file}")
            if not target.strip() and status != "excluded":
                raise ValueError(f"empty target for {ids} in {translation_file}")
            group_count += 1
            for index, segment_id in enumerate(ids):
                if segment_id in seen:
                    raise ValueError(f"duplicate translation id: {segment_id}")
                if segment_id not in by_id:
                    raise KeyError(f"unknown segment id: {segment_id}")
                seen.add(segment_id)
                row = by_id[segment_id]
                row["target_text"] = target if index == 0 else ""
                row["status"] = status
                if index:
                    notes = row.setdefault("notes", [])
                    marker = f"translation_carried_by:{ids[0]}"
                    if marker not in notes:
                        notes.append(marker)

    write_jsonl(output, rows)
    status_counts = Counter(row.get("status", "") for row in rows)
    chapter_counts: dict[str, Counter] = {}
    for row in rows:
        chapter_counts.setdefault(row.get("chapter", ""), Counter())[row.get("status", "")] += 1

    report = {
        "source": str(source),
        "output": str(output),
        "translation_files": [str(path) for path in translation_files],
        "translation_groups": group_count,
        "translated_segment_ids": len(seen),
        "status_counts": dict(status_counts),
        "chapter_status_counts": {key: dict(value) for key, value in chapter_counts.items()},
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
