from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


RUNNING_HEAD_PATTERNS = [
    re.compile(r"^\d+\s+\d+\s+.+$"),
    re.compile(r"^\d+(?:\.\d+)*\s+.+\s+\d+$"),
]


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def add_note(row: dict, note: str) -> None:
    notes = row.setdefault("notes", [])
    if note not in notes:
        notes.append(note)


def looks_like_running_head(row: dict) -> bool:
    text = str(row.get("source_text", "")).strip()
    if len(text) > 90 or row.get("kind") not in {"paragraph", "heading"}:
        return False
    if text.startswith("© The Author(s)"):
        return True
    if re.fullmatch(r"References\s+\d+", text, re.I):
        return True
    return any(pattern.fullmatch(text) for pattern in RUNNING_HEAD_PATTERNS)


def merge_long_heading_runs(rows: list[dict]) -> int:
    merged = 0
    index = 0
    while index < len(rows):
        row = rows[index]
        if row.get("kind") != "heading" or len(str(row.get("source_text", ""))) < 60:
            index += 1
            continue
        run = [row]
        cursor = index + 1
        while cursor < len(rows):
            candidate = rows[cursor]
            if candidate.get("chapter") != row.get("chapter"):
                break
            if candidate.get("kind") != "heading" or len(str(candidate.get("source_text", ""))) < 60:
                break
            run.append(candidate)
            cursor += 1
        if len(run) < 2:
            row["kind"] = "paragraph"
            add_note(row, "reclassified-long-heading-as-paragraph")
            index += 1
            continue
        first = run[0]
        first["kind"] = "paragraph"
        first["normalized_text"] = " ".join(str(item.get("source_text", "")).strip() for item in run)
        add_note(first, "merged-layout-split:" + ",".join(str(item["id"]) for item in run[1:]))
        for item in run[1:]:
            item["status"] = "excluded"
            item["target_text"] = ""
            add_note(item, f"merged-into:{first['id']}")
        merged += len(run) - 1
        index = cursor
    return merged


def prepare_chinas_two_identities(rows: list[dict]) -> dict:
    excluded = 0
    reclassified_bibliography = 0
    for row in rows:
        segment_id = str(row.get("id", ""))
        chapter = str(row.get("chapter", ""))
        if chapter == "front-matter":
            number = int(segment_id.rsplit("s", 1)[-1])
            if number <= 13 or 16 <= number <= 32:
                row["status"] = "excluded"
                row["target_text"] = ""
                add_note(row, "excluded-front-matter-packaging-or-source-toc")
                excluded += 1
        if looks_like_running_head(row):
            row["status"] = "excluded"
            row["target_text"] = ""
            add_note(row, "excluded-running-head-or-copyright-line")
            excluded += 1

    for chapter in sorted({str(row.get("chapter")) for row in rows if str(row.get("chapter")).isdigit()}, key=int):
        chapter_rows = [row for row in rows if str(row.get("chapter")) == chapter]
        reference_index = next(
            (index for index, row in enumerate(chapter_rows) if str(row.get("source_text", "")).strip().lower() == "references"),
            None,
        )
        if reference_index is None:
            continue
        heading = chapter_rows[reference_index]
        heading["kind"] = "heading"
        heading["target_text"] = "参考文献"
        heading["status"] = "reviewed"
        for row in chapter_rows[reference_index + 1 :]:
            if "running-head" in " ".join(row.get("notes", [])):
                continue
            row["kind"] = "bibliography"
            row["target_text"] = row.get("source_text", "")
            row["status"] = "retain_source"
            add_note(row, "reclassified-as-chapter-bibliography")
            reclassified_bibliography += 1

    merged = merge_long_heading_runs(rows)
    return {"excluded": excluded, "bibliography": reclassified_bibliography, "merged_layout_fragments": merged}


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare PDF-derived book segments for translation.")
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--project-id", required=True)
    args = parser.parse_args()
    rows = read_jsonl(args.input)
    if args.project_id == "02-chinas-two-identities":
        report = prepare_chinas_two_identities(rows)
    else:
        raise SystemExit(f"unsupported project id: {args.project_id}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_jsonl(args.output, rows)
    print(json.dumps({"project_id": args.project_id, "segments": len(rows), **report}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
