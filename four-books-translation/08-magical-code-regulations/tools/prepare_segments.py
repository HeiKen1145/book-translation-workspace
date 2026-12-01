from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


TERMINAL = re.compile(r"[.!?;:。！？；：”’\])}]$")
STRUCTURAL = re.compile(r"^\((?:\d+|[A-Za-z]|[ivxlcdmIVXLCDM]+)\)\s+")


def add_note(row: dict, value: str) -> None:
    notes = row.setdefault("notes", [])
    if value not in notes:
        notes.append(value)


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def page_of(row: dict) -> int:
    return int(row.get("source_locator", {}).get("page", 0) or 0)


def prepare(rows: list[dict]) -> tuple[list[dict], dict]:
    excluded_toc = 0
    corrected_part = 0
    merged_heading_continuations = 0
    merged_continuations = 0
    merged_same_page_continuations = 0

    for row in rows:
        raw_id = str(row["id"])
        add_note(row, f"raw_id:{raw_id}")
        page = page_of(row)
        if 4 <= page <= 8:
            row["status"] = "excluded"
            row["target_text"] = ""
            add_note(row, "excluded-source-table-of-contents-rebuilt-in-output")
            excluded_toc += 1
        if (
            page == 224
            and row.get("source_text") == "Part VIII: Magical Object Regulation"
        ):
            row["chapter"] = "part-12"
            row["kind"] = "chapter_title"
            row["normalized_text"] = "Part XII: Negligent Spellcasting Regulations"
            add_note(row, "source-heading-corrected-from-part-viii-to-part-xii")
            corrected_part += 1
        if page == 1 and row.get("source_text") == "The Magical Code":
            row["assets"] = ["work/assets/source-title-page.png"]
            add_note(row, "source-title-page-image-preserved")

    # Join layout-wrapped headings while retaining the continuation record for
    # source traceability. Page 1 is intentionally left split because the title
    # is a designed typographic stack rather than an extraction error.
    for index, row in enumerate(rows[:-1]):
        following = rows[index + 1]
        if (
            page_of(row) <= 1
            or row.get("status") == "excluded"
            or following.get("status") == "excluded"
            or row.get("kind") not in {"heading", "chapter_title"}
            or following.get("kind") != "heading"
            or row.get("chapter") != following.get("chapter")
            or page_of(row) != page_of(following)
        ):
            continue
        following_text = str(following.get("normalized_text", "")).strip()
        if re.match(r"^(?:§|Part\b|\((?:\d+|[A-Za-z]|[ivxlcdmIVXLCDM]+)\))", following_text):
            continue
        row["normalized_text"] = (
            f"{str(row.get('normalized_text', '')).strip()} {following_text}".strip()
        )
        following["status"] = "excluded"
        following["target_text"] = ""
        add_note(row, f"merged-heading-continuation:{following['id']}")
        add_note(following, f"merged-into-raw:{row['id']}")
        merged_heading_continuations += 1

    # A small number of headings span three source lines. Fold any remaining
    # non-structural heading into the nearest active heading on the same page,
    # skipping continuation rows already excluded above.
    for index, row in enumerate(rows):
        row_text = str(row.get("normalized_text", "")).strip()
        if (
            page_of(row) <= 1
            or row.get("status") == "excluded"
            or row.get("kind") != "heading"
            or re.match(r"^(?:§|Part\b|\((?:\d+|[A-Za-z]|[ivxlcdmIVXLCDM]+)\))", row_text)
        ):
            continue
        cursor = index - 1
        while cursor >= 0 and rows[cursor].get("status") == "excluded":
            cursor -= 1
        if cursor < 0:
            continue
        previous_heading = rows[cursor]
        if (
            previous_heading.get("kind") not in {"heading", "chapter_title"}
            or previous_heading.get("chapter") != row.get("chapter")
            or page_of(previous_heading) != page_of(row)
        ):
            continue
        previous_heading["normalized_text"] = (
            f"{str(previous_heading.get('normalized_text', '')).strip()} {row_text}".strip()
        )
        row["status"] = "excluded"
        row["target_text"] = ""
        add_note(previous_heading, f"merged-heading-continuation:{row['id']}")
        add_note(row, f"merged-into-raw:{previous_heading['id']}")
        merged_heading_continuations += 1

    # Merge only unambiguous page-break continuations. Source text stays intact in
    # both records; normalized text carries the joined semantic unit.
    previous: dict | None = None
    for row in rows:
        if row.get("status") == "excluded" or row.get("kind") != "paragraph":
            previous = None if row.get("status") != "excluded" else previous
            continue
        if previous is not None:
            previous_text = str(previous.get("normalized_text", "")).strip()
            current_text = str(row.get("normalized_text", "")).strip()
            adjacent_page = page_of(row) == page_of(previous) + 1
            same_chapter = row.get("chapter") == previous.get("chapter")
            if (
                adjacent_page
                and same_chapter
                and previous_text
                and current_text
                and not TERMINAL.search(previous_text)
                and not STRUCTURAL.match(current_text)
            ):
                previous["normalized_text"] = f"{previous_text} {current_text}"
                row["status"] = "excluded"
                row["target_text"] = ""
                add_note(previous, f"merged-page-continuation:{row['id']}")
                add_note(row, f"merged-into-raw:{previous['id']}")
                merged_continuations += 1
                continue
        previous = row

    # PDF layout occasionally splits a written-out duration from its numeric
    # parenthetical on the same page (for example, "within thirty" / "(30)
    # days").  This is a continuation, not a new numbered paragraph.  Merge only
    # this tightly constrained pattern so ordinary structural items remain
    # untouched.
    duration_word = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
    for index, row in enumerate(rows[:-1]):
        following = rows[index + 1]
        if (
            row.get("status") == "excluded"
            or following.get("status") == "excluded"
            or row.get("kind") != "paragraph"
            or following.get("kind") != "paragraph"
            or row.get("chapter") != following.get("chapter")
            or page_of(row) != page_of(following)
        ):
            continue
        current_text = str(row.get("normalized_text", "")).strip()
        following_text = str(following.get("normalized_text", "")).strip()
        if not re.search(rf"\b{duration_word}\s*$", current_text, re.IGNORECASE):
            continue
        if not re.match(r"^\(\d+\)\s+(?:days?|hours?|years?|months?|minutes?)\b", following_text, re.IGNORECASE):
            continue
        row["normalized_text"] = f"{current_text} {following_text}"
        following["status"] = "excluded"
        following["target_text"] = ""
        add_note(row, f"merged-same-page-continuation:{following['id']}")
        add_note(following, f"merged-into-raw:{row['id']}")
        merged_same_page_continuations += 1

    # Assign the definitive, stable IDs only after source corrections and
    # normalization are complete.
    counters: defaultdict[str, int] = defaultdict(int)
    old_to_new: dict[str, str] = {}
    for row in rows:
        chapter = str(row.get("chapter", "front-matter"))
        counters[chapter] += 1
        old_id = str(row["id"])
        new_id = f"{chapter}-s{counters[chapter]:04d}"
        row["id"] = new_id
        old_to_new[old_id] = new_id

    for row in rows:
        revised = []
        for note in row.get("notes", []):
            if note.startswith("merged-page-continuation:"):
                old = note.split(":", 1)[1]
                note = f"merged-page-continuation:{old_to_new.get(old, old)}"
            elif note.startswith("merged-heading-continuation:"):
                old = note.split(":", 1)[1]
                note = f"merged-heading-continuation:{old_to_new.get(old, old)}"
            elif note.startswith("merged-same-page-continuation:"):
                old = note.split(":", 1)[1]
                note = f"merged-same-page-continuation:{old_to_new.get(old, old)}"
            elif note.startswith("merged-into-raw:"):
                old = note.split(":", 1)[1]
                note = f"merged-into:{old_to_new.get(old, old)}"
            revised.append(note)
        row["notes"] = revised

    active = [row for row in rows if row.get("status") != "excluded"]
    report = {
        "segments_total": len(rows),
        "segments_active": len(active),
        "segments_excluded": len(rows) - len(active),
        "source_toc_segments_excluded": excluded_toc,
        "heading_continuations_merged": merged_heading_continuations,
        "page_break_continuations_merged": merged_continuations,
        "same_page_continuations_merged": merged_same_page_continuations,
        "source_part_headings_corrected": corrected_part,
        "part_counts_active": dict(Counter(str(row.get("chapter")) for row in active)),
        "kind_counts_active": dict(Counter(str(row.get("kind")) for row in active)),
        "source_word_tokens_active": sum(
            len(re.findall(r"[A-Za-z]+(?:['’][A-Za-z]+)?", str(row.get("normalized_text", ""))))
            for row in active
        ),
    }
    return rows, report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    rows, report = prepare(read_rows(args.input))
    args.output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
