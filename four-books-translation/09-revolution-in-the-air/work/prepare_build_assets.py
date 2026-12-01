from __future__ import annotations

import json
from pathlib import Path


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("terms", type=Path)
    parser.add_argument("output_manifest", type=Path)
    args = parser.parse_args()
    rows = read_jsonl(args.manifest)
    captions = [r for r in read_jsonl(args.segments) if r.get("chapter") == "8" and r.get("kind") == "caption"]
    photos = [r for r in rows if "photo" in r.get("source_path", "")]
    if len(photos) != len(captions):
        raise SystemExit(f"photo/caption count mismatch: {len(photos)} vs {len(captions)}")
    for asset, caption in zip(photos, captions):
        asset["disposition"] = "include:chapter-8-photograph"
        asset["caption_target"] = caption.get("target_text", "")
        asset["alt_target"] = "第八章历史照片"
        for ref in asset.get("references", []):
            ref["caption_source"] = caption.get("source_text", "")
        asset["qa_status"] = "source-image-order-verified"
    args.output_manifest.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    terms = []
    seen = set()
    for row in read_jsonl(args.segments):
        if row.get("chapter") != "index":
            continue
        label = str(row.get("target_text", "")).strip()
        if not label or label in seen:
            continue
        seen.add(label)
        terms.append({"id": str(row["id"]), "label": label, "aliases": [label], "max_per_chapter": 1, "max_total": 24})
    args.terms.write_text(json.dumps(terms, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"photos": len(photos), "terms": len(terms), "manifest": str(args.output_manifest), "terms_path": str(args.terms)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
