"""Build this book's explicitly scoped chapter 6–10 note registry.

The source page images were inspected manually; structural checks here do not
approve translation, resolve bibliographic discrepancies, or verify live URLs.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re

SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
SOURCE_SHA256 = "5f54ba8f29a7557a95b959ad5092a7c7d7d917fb6f5b11d16ce8fb14c8163f0c"
NOTE_IDS = {
    "ch06": [f"p232-s{i:03d}" for i in range(2, 23)] + ["p233-s002"],
    "ch07": [f"p233-s{i:03d}" for i in range(4, 28)]
    + [f"p234-s{i:03d}" for i in range(2, 15)],
    "ch08": [f"p234-s{i:03d}" for i in range(16, 19)]
    + [f"p235-s{i:03d}" for i in range(2, 20)]
    + [f"p236-s{i:03d}" for i in range(2, 24)]
    + [f"p237-s{i:03d}" for i in range(2, 22)]
    + [f"p238-s{i:03d}" for i in range(2, 8)],
    "ch09": [f"p238-s{i:03d}" for i in range(9, 22)]
        + [f"p239-s{i:03d}" for i in range(2, 12)],
    "ch10": [f"p239-s{i:03d}" for i in range(13, 18)]
        + [f"p240-s{i:03d}" for i in range(2, 19)]
        + [f"p241-s{i:03d}" for i in range(2, 15)],
}
# After cross-page merges, the retained segment locator denotes its beginning.
# Record the marker's actual printed location independently.
MARKER_PAGE_OVERRIDES = {
    ("ch07", 10): 95, ("ch07", 35): 101,
    ("ch08", 15): 106, ("ch08", 21): 107, ("ch08", 35): 110,
    ("ch08", 41): 111, ("ch08", 45): 112, ("ch08", 49): 113,
    ("ch08", 64): 115, ("ch08", 69): 116,
    ("ch09", 4): 118,
    ("ch10", 3): 125, ("ch10", 4): 125, ("ch10", 8): 127,
    ("ch10", 14): 128, ("ch10", 20): 130,
    ("ch10", 27): 133, ("ch10", 32): 134,
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--chapters", nargs="+", choices=list(NOTE_IDS), default=list(NOTE_IDS))
    args = parser.parse_args()
    project = Path(__file__).resolve().parent.parent
    source = project / "source/I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf"
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Authority source hash changed")
    if args.output.exists():
        raise FileExistsError(args.output)
    rows = [json.loads(s) for s in args.segments.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    ids = {r["id"]: r for r in rows}
    if len(ids) != len(rows):
        raise ValueError("Duplicate segment IDs")
    registry = []
    for chapter, note_ids in NOTE_IDS.items():
        if chapter not in args.chapters:
            continue
        markers = []
        for row in rows:
            if row["chapter"] != chapter or row["status"] == "excluded":
                continue
            for match in re.finditer(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+", row["target_text"]):
                markers.append((int(match.group().translate(SUPERSCRIPTS)), row, match))
        if [m[0] for m in markers] != list(range(1, len(note_ids) + 1)):
            raise ValueError(f"{chapter}: marker sequence differs: {[m[0] for m in markers]}")
        for note_id, (number, body, marker) in zip(note_ids, markers):
            note = ids[note_id]
            if note["status"] == "excluded" or not re.match(rf"^{number}\.\s", note["target_text"]):
                raise ValueError(f"Wrong note text/number: {note_id}")
            body_page = body["source_locator"]["page"]
            marker_page = MARKER_PAGE_OVERRIDES.get((chapter, number), body_page)
            note_page = note["source_locator"]["page"]
            issues = []
            if chapter == "ch07" and number in (25, 26, 33):
                issues.append("SRC-CH07-025")
            if chapter == "ch07" and number == 31:
                issues.append("RESTORATION-CH07-031")
            if chapter == "ch08" and number == 22:
                issues.append("SRC-CH08-022")
            if chapter == "ch08" and number == 16:
                issues.append("SRC-CH08-016")
            if chapter == "ch08" and number == 43:
                issues.append("SRC-CH08-043")
            if chapter == "ch08" and number == 65:
                issues.append("TERM-CH08-DFS")
            if chapter == "ch08" and number == 67:
                issues.append("TRAN-CH08-FLOOR")
            if chapter == "ch10":
                issues.extend(note.get("unresolved_issue_ids", []))
            registry.append({
                "id": f"{chapter}-n{number:03d}",
                "chapter": chapter,
                "source_note_number": number,
                "source_sha256": SOURCE_SHA256,
                "segment_snapshot": args.segments.name,
                "body_segment_id": body["id"],
                "body_source_locator": body["source_locator"],
                "body_marker_source_page": marker_page,
                "body_marker": marker.group(),
                "body_marker_offset": marker.start(),
                "body_context": body["target_text"][max(0, marker.start()-60):marker.end()+30],
                "note_segment_id": note_id,
                "note_source_locator": note["source_locator"],
                "note_source_pages": sorted({ids[sid]["source_locator"]["page"] for sid in note.get("merged_source_ids", [note_id])}),
                "note_target_text": note["target_text"],
                "evidence": {
                    "body_image": f"work/pages-160dpi/page-{marker_page:03d}.png",
                    "note_image": f"work/pages-160dpi/page-{note_page:03d}.png",
                    "method": "manual page-image collation plus exact marker/entry sequence checks",
                    "date": "2026-11-13" if chapter in ("ch09", "ch10") else "2026-11-12",
                    "note_images": [f"work/pages-160dpi/page-{page:03d}.png" for page in sorted({ids[sid]["source_locator"]["page"] for sid in note.get("merged_source_ids", [note_id])})],
                },
                "status": "linked_source_collation_recorded_final_review_pending",
                "unresolved_issue_ids": issues,
                "final_note_number": None,
                "native_ooxml_validated": False,
                "url_availability_checked": False,
            })
    args.output.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in registry), encoding="utf-8")
    print(json.dumps({"entries": len(registry), "chapters": dict(collections.Counter(r["chapter"] for r in registry)),
                      "source_hash_matches": True, "unique_body_note_links": True,
                      "publication_qa_passed": False, "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
