from __future__ import annotations

import argparse
import json
from pathlib import Path


def freeze_file(path: Path, chapter: str) -> dict[str, int]:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    changed = 0
    preserved = 0
    for row in rows:
        if str(row.get("chapter")) != chapter:
            continue
        if row.get("status") in {"excluded", "retain_source"}:
            preserved += 1
            continue
        if not str(row.get("target_text", "")).strip():
            raise ValueError(f"cannot approve empty translation: {row.get('id')}")
        if row.get("status") != "approved":
            row["status"] = "approved"
            changed += 1
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )
    return {"rows": len(rows), "approved_changed": changed, "preserved": preserved}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chapter", required=True)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    report = {str(path): freeze_file(path, args.chapter) for path in args.paths}
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
