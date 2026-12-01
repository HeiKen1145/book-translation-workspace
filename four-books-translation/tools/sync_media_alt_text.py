from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\u00ad", "").replace("\ufeff", "")).strip()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Synchronize included-media Chinese captions and alt text from a segment store")
    parser.add_argument("segments", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    by_source: dict[str, dict] = {}
    for row in read_jsonl(args.segments):
        target = str(row.get("target_text") or "").strip()
        if not target:
            continue
        for value in (row.get("source_text"), row.get("normalized_text")):
            key = clean(str(value or ""))
            if key:
                by_source.setdefault(key, row)

    rows = read_jsonl(args.manifest)
    changed = 0
    missing: list[str] = []
    for asset in rows:
        if not str(asset.get("disposition", "")).startswith("include:"):
            continue
        asset_changed = False
        for ref in asset.get("references", []):
            caption = clean(str(ref.get("caption_source") or ""))
            if not caption:
                continue
            segment = by_source.get(caption)
            if segment is None:
                missing.append(f"{asset.get('asset_id')}:{caption[:80]}")
                continue
            target = str(segment["target_text"])
            ref["caption_target"] = target
            asset["caption_target"] = target
            asset["alt_target"] = target
            asset["caption_segment_id"] = segment["id"]
            asset_changed = True
        if asset_changed:
            changed += 1
    if missing:
        raise SystemExit("Missing Chinese caption segments: " + " | ".join(missing))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    print(json.dumps({"included_media_synced": changed, "missing": missing}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
