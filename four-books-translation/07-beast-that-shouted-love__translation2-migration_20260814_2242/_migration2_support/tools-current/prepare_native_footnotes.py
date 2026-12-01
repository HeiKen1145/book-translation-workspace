from __future__ import annotations

import argparse
import json
import re
from copy import deepcopy
from pathlib import Path


MARKER = re.compile(r"\[\[FN\d{4}\]\]")


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepare an auditable build-only segment file with native footnote markers"
    )
    parser.add_argument("--segments", required=True, type=Path)
    parser.add_argument("--map", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    rows = read_jsonl(args.segments)
    mapping = json.loads(args.map.read_text(encoding="utf-8"))
    if not isinstance(mapping, list):
        raise SystemExit("Footnote map must be a JSON list")
    numbers = [int(item["number"]) for item in mapping]
    if numbers != list(range(1, len(numbers) + 1)):
        raise SystemExit("Footnote numbers must be unique, ordered, and continuous from 1")

    by_id = {str(row["id"]): row for row in rows}
    if len(by_id) != len(rows):
        raise SystemExit("Duplicate segment ids")
    if any(MARKER.search(str(row.get("target_text", ""))) for row in rows):
        raise SystemExit("Input already contains native-footnote markers")

    prepared = deepcopy(rows)
    prepared_by_id = {str(row["id"]): row for row in prepared}
    synthetic: list[dict[str, object]] = []
    for item in mapping:
        number = int(item["number"])
        reference_id = str(item["reference_segment"])
        note_id = str(item["note_segment"])
        anchor = str(item["anchor_text"])
        reference = prepared_by_id.get(reference_id)
        note = prepared_by_id.get(note_id)
        if reference is None or note is None:
            raise SystemExit(f"Missing mapped segment: reference={reference_id}, note={note_id}")
        text = str(reference.get("target_text", ""))
        if text.count(anchor) != 1:
            raise SystemExit(
                f"Footnote anchor must occur exactly once: {reference_id} / {anchor!r}"
            )
        reference["target_text"] = text.replace(
            anchor, f"{anchor}[[FN{number:04d}]]", 1
        )
        note_text = str(note.get("target_text", "")).strip()
        if not note_text:
            raise SystemExit(f"Empty mapped footnote: {note_id}")
        note["status"] = "excluded"
        note["target_text"] = ""
        note["exclusion_reason"] = (
            f"Converted to native Word footnote {number} attached to {reference_id}."
        )
        synthetic.append(
            {
                "id": f"endnote-{number}",
                "chapter": str(reference.get("chapter", "")),
                "kind": "endnote",
                "source_locator": note.get("source_locator", {}),
                "source_text": note.get("source_text", ""),
                "normalized_text": note.get("normalized_text", ""),
                "target_text": note_text,
                "status": "reviewed",
                "source_note_segment": note_id,
            }
        )

    prepared.extend(synthetic)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in prepared) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "input_segments": len(rows),
                "output_segments": len(prepared),
                "footnotes": len(synthetic),
                "output": str(args.output),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
