"""Reconcile page-collated note IDs and markers without asserting output QA."""
import argparse
import hashlib
import json
import re
from pathlib import Path

SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
SUPER_CHARS = "⁰¹²³⁴⁵⁶⁷⁸⁹"

def note_markers(text):
    for match in re.finditer(r"\[\^ch\d+-(\d+)\]|[" + SUPER_CHARS + r"]+", text):
        token = match.group()
        if token.startswith("[^ch"):
            number = int(match.group(1))
        else:
            number = int(token.translate(SUPER))
        yield number, token, match

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snapshot", type=Path)
    ap.add_argument("config", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    rows = read_jsonl(args.snapshot)
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate segment IDs")
    root = args.snapshot.parent.parent
    source = root / config["source_file"]
    if hashlib.sha256(source.read_bytes()).hexdigest() != config["source_sha256"]:
        raise ValueError("Authority source changed")
    records = []
    for chapter, spec in config["chapters"].items():
        markers = []
        for row in rows:
            if row.get("chapter") != chapter or row.get("status") == "excluded":
                continue
            if not spec["body_pages"][0] <= row["source_locator"]["page"] <= spec["body_pages"][1]:
                continue
            if row.get("content_blocks"):
                blocks = "\n\n".join(b.get("text", "") for b in row["content_blocks"])
                if blocks != row.get("target_text", ""):
                    raise ValueError("Block/target mismatch: " + row["id"])
            for number, token, match in note_markers(row.get("target_text", "")):
                markers.append((number, token, row, match))
        note_ids = spec["note_ids"]
        if [n for n, _, _, _ in markers] != list(range(1, len(note_ids) + 1)):
            raise ValueError("Missing/duplicate/out-of-order markers: " + chapter + " " + str([n for n, _, _, _ in markers]))
        for (number, token, row, match), note_id in zip(markers, note_ids):
            note = by_id[note_id]
            entry = re.match(r"\s*(\d+)\.", note.get("target_text", ""))
            if note.get("status") == "excluded" or not entry or int(entry.group(1)) != number:
                raise ValueError("Note number mismatch: " + note_id)
            page = next(p for start, end, p in spec["marker_source_pages"] if start <= number <= end)
            pages = spec.get("cross_page_notes", {}).get(str(number), [note["source_locator"]["page"]])
            records.append({
                "id": f"{chapter}-n{number:03}", "chapter": chapter, "source_note_number": number,
                "source_sha256": config["source_sha256"], "segment_snapshot": args.snapshot.name,
                "segment_snapshot_sha256": hashlib.sha256(args.snapshot.read_bytes()).hexdigest(),
                "body_segment_id": row["id"], "body_source_locator": row["source_locator"],
                "body_marker_source_page": page, "body_marker": token,
                "body_marker_offset": match.start(), "body_context": row["target_text"][max(0, match.start()-80):match.end()+40],
                "note_segment_id": note_id, "note_source_locator": note["source_locator"],
                "note_source_pages": pages, "note_target_text": note["target_text"],
                "evidence": {"body_image": f"work/pages-160dpi/page-{page:03}.png",
                             "note_images": [f"work/pages-160dpi/page-{p:03}.png" for p in pages],
                             "method": "manual page-image collation plus exact marker/entry sequence checks",
                             "date": config["date"]},
                "status": "linked_source_collation_recorded_final_review_pending",
                "unresolved_issue_ids": spec.get("issues", {}).get(str(number), []),
                "final_note_number": None, "native_ooxml_validated": False,
                "url_availability_checked": False})
    args.output.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(json.dumps({"entries": len(records), "source_hash_verified": True,
                      "counts": {c: len(s["note_ids"]) for c,s in config["chapters"].items()}}, ensure_ascii=False))

if __name__ == "__main__":
    main()
