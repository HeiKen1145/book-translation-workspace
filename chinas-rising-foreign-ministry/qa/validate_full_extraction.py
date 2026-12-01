from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


ALLOWED_KINDS = {
    "chapter_title",
    "heading",
    "paragraph",
    "quotation",
    "caption",
    "table_cell",
    "endnote",
    "bibliography",
    "index_entry",
    "running_head",
    "page_number",
    "front_matter",
}
ALLOWED_STATUSES = {"untranslated", "draft", "reviewed", "approved", "retain_source", "excluded"}
SUPERSCRIPT = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
SUPERSCRIPT_TO_ASCII = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def group_notes(rows: list[dict[str, object]]) -> list[str]:
    by_id = {str(row["id"]): row for row in rows}
    grouped = []
    for row in rows:
        if row.get("continues_from"):
            continue
        parts = [str(row.get("normalized_text", row.get("source_text", "")))]
        cursor = row
        seen = {str(row["id"])}
        while cursor.get("continues_in"):
            next_id = str(cursor["continues_in"])
            if next_id in seen:
                raise ValueError(f"continuation cycle: {next_id}")
            seen.add(next_id)
            cursor = by_id[next_id]
            parts.append(str(cursor.get("normalized_text", cursor.get("source_text", ""))))
        grouped.append(" ".join(parts))
    return grouped


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--approved-chapter-one", required=True, type=Path)
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    args = parser.parse_args()

    rows = read_jsonl(args.segments)
    approved = read_jsonl(args.approved_chapter_one)
    errors: list[str] = []
    warnings: list[str] = []
    ids = [str(row.get("id")) for row in rows]
    duplicates = sorted(segment_id for segment_id, count in Counter(ids).items() if count > 1)
    if duplicates:
        errors.append(f"duplicate IDs: {duplicates[:10]}")

    for row in rows:
        if row.get("kind") not in ALLOWED_KINDS:
            errors.append(f"invalid kind {row.get('kind')}: {row.get('id')}")
        if row.get("status") not in ALLOWED_STATUSES:
            errors.append(f"invalid status {row.get('status')}: {row.get('id')}")
        for asset in row.get("assets", []):
            asset_path = args.project_root / "work" / "assets" / "source-media" / Path(str(asset)).name
            if not asset_path.is_file():
                errors.append(f"missing asset {asset}: {row.get('id')}")

    full_chapter_one = [row for row in rows if str(row.get("chapter")) == "1"]
    if full_chapter_one != approved:
        errors.append("approved Chapter 1 rows changed during full-book extraction")

    per_part: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        per_part[str(row.get("chapter"))].append(row)

    apparatus = {}
    for chapter in ["introduction", "1", "2", "3", "4", "5", "conclusion"]:
        chapter_rows = per_part[chapter]
        note_rows = [row for row in chapter_rows if row.get("kind") == "endnote"]
        body_rows = [
            row
            for row in chapter_rows
            if row.get("kind") != "endnote" and row.get("status") not in {"excluded", "retain_source"}
        ]
        note_numbers = []
        for text in group_notes(note_rows):
            match = re.match(r"^(\d+)\.\s*", text)
            if not match:
                errors.append(f"unnumbered note in {chapter}: {text[:60]}")
                continue
            note_numbers.append(int(match.group(1)))
        markers = []
        for row in body_rows:
            if chapter == "1":
                text = str(row.get("target_text", ""))
            else:
                text = str(row.get("normalized_text", row.get("source_text", "")))
            markers.extend(int(match.group(0).translate(SUPERSCRIPT_TO_ASCII)) for match in SUPERSCRIPT.finditer(text))
        note_set = set(note_numbers)
        marker_set = set(markers)
        if note_numbers and note_numbers != list(range(1, max(note_numbers) + 1)):
            warnings.append(f"nonsequential note groups in {chapter}: {note_numbers}")
        missing_notes = sorted(marker_set - note_set)
        unreferenced_notes = sorted(note_set - marker_set)
        if missing_notes:
            errors.append(f"missing note texts in {chapter}: {missing_notes}")
        if unreferenced_notes:
            warnings.append(f"unreferenced notes in {chapter}: {unreferenced_notes}")
        apparatus[chapter] = {
            "body_markers": len(markers),
            "unique_body_markers": sorted(marker_set),
            "note_groups": len(note_numbers),
            "note_numbers": note_numbers,
            "missing_notes": missing_notes,
            "unreferenced_notes": unreferenced_notes,
        }

    report = {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "segments": len(rows),
        "status_counts": dict(Counter(str(row["status"]) for row in rows)),
        "kind_counts": dict(Counter(str(row["kind"]) for row in rows)),
        "apparatus": apparatus,
    }
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["valid"] else 1)


if __name__ == "__main__":
    main()
