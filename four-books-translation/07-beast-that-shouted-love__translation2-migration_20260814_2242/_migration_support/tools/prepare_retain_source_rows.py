from __future__ import annotations

import argparse
import json
from pathlib import Path


RETAIN_KINDS = {"endnote", "bibliography", "index_entry"}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create explicit retain-source dispositions for scholarly apparatus"
    )
    parser.add_argument("segments", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--chapter", action="append")
    parser.add_argument("--kind", action="append")
    args = parser.parse_args()
    chapters = set(args.chapter or [])
    kinds = set(args.kind or RETAIN_KINDS)
    rows = [
        json.loads(line)
        for line in args.segments.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    output: list[dict[str, str]] = []
    for row in rows:
        if chapters and str(row.get("chapter")) not in chapters:
            continue
        if str(row.get("kind")) not in kinds:
            continue
        if row.get("status") in {"reviewed", "approved", "retain_source", "excluded"}:
            continue
        source = str(row.get("source_text", ""))
        output.append(
            {"id": str(row["id"]), "target_text": source, "status": "retain_source"}
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in output),
        encoding="utf-8",
    )
    print(json.dumps({"rows": len(output), "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
