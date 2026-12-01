from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path

MARKER = re.compile(r"\[\[FN(\d{4})\]\]")


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = read(args.source)
    by_global: dict[int, dict] = {}
    for row in rows:
        if row.get("kind") != "endnote" or row.get("status") == "excluded":
            continue
        for note in row.get("notes", []):
            match = re.fullmatch(r"global_footnote_number:(\d+)", str(note))
            if match:
                by_global.setdefault(int(match.group(1)), row)
    prepared = deepcopy(rows)
    for row in prepared:
        if row.get("kind") == "endnote":
            row["status"] = "excluded"
            row["target_text"] = ""
    synthetic: list[dict] = []
    next_number = 1
    missing: list[int] = []
    for row in prepared:
        if row.get("kind") == "endnote" or not row.get("target_text"):
            continue
        text = str(row.get("target_text", ""))

        def replace(match: re.Match[str]) -> str:
            nonlocal next_number
            source_number = int(match.group(1))
            note = by_global.get(source_number)
            if note is None or not str(note.get("target_text", "")).strip():
                missing.append(source_number)
                return match.group(0)
            synthetic.append(
                {
                    "id": f"endnote-{next_number}",
                    "chapter": str(row.get("chapter", "")),
                    "kind": "endnote",
                    "source_locator": note.get("source_locator", {}),
                    "source_text": note.get("source_text", ""),
                    "normalized_text": note.get("normalized_text", ""),
                    "target_text": str(note.get("target_text", "")).strip(),
                    "status": "reviewed",
                    "notes": [],
                    "term_refs": [],
                    "source_note_segment": str(note.get("id", "")),
                    "source_global_number": source_number,
                }
            )
            value = f"[[FN{next_number:04d}]]"
            next_number += 1
            return value

        row["target_text"] = MARKER.sub(replace, text)
    if missing:
        raise SystemExit(f"Missing referenced note targets: {sorted(set(missing))}")
    prepared.extend(synthetic)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in prepared) + "\n", encoding="utf-8")
    print(json.dumps({"segments": len(prepared), "footnotes": len(synthetic), "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
