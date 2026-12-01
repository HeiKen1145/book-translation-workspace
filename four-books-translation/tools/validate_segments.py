from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


MARKER = re.compile(r"\[\[FN(\d{4})\]\]")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--chapter")
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.segments.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [row.get("id") for row in rows]
    duplicates = sorted(item for item, count in Counter(ids).items() if count > 1)
    required = {"id", "chapter", "kind", "source_locator", "source_text", "normalized_text", "target_text", "status", "term_refs", "notes"}
    missing_fields = {row.get("id"): sorted(required - set(row)) for row in rows if required - set(row)}
    scope = [row for row in rows if args.chapter is None or str(row.get("chapter")) == args.chapter]
    unresolved = [row["id"] for row in scope if row.get("status") not in {"reviewed", "approved", "retain_source", "excluded"}]
    empty_targets = [row["id"] for row in scope if row.get("status") in {"reviewed", "approved"} and not str(row.get("target_text", "")).strip()]
    emitted_scope = [row for row in scope if row.get("status") != "excluded"]
    # Extraction repair may deliberately keep the immutable source text with
    # local note markers (for example ``LOCALFN``) while writing the canonical,
    # globally numbered ``FN`` markers to ``normalized_text``.  Coverage must
    # therefore compare the translated markers with the normalized source
    # layer, falling back to the immutable source only when no normalized text
    # is present.
    source_markers = [
        int(value)
        for row in emitted_scope
        if row.get("kind") != "endnote"
        for value in MARKER.findall(
            str(row.get("normalized_text") or row.get("source_text", ""))
        )
    ]
    target_markers = [int(value) for row in emitted_scope if row.get("kind") != "endnote" for value in MARKER.findall(str(row.get("target_text", "")))]
    footnote_ids = {int(str(row["id"]).split("-")[-1]) for row in rows if str(row.get("id", "")).startswith("fn-")}
    missing_notes = sorted(set(target_markers) - footnote_ids)
    report = {
        "segments": len(rows),
        "scope_segments": len(scope),
        "duplicate_ids": duplicates,
        "missing_fields": missing_fields,
        "unresolved": unresolved,
        "empty_targets": empty_targets,
        "source_marker_count": len(source_markers),
        "target_marker_count": len(target_markers),
        "marker_sequence_equal": source_markers == target_markers,
        "missing_note_rows": missing_notes,
        "passed": not any([duplicates, missing_fields, unresolved, empty_targets, missing_notes]) and source_markers == target_markers,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
