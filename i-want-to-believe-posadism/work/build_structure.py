from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(r"F:\学习资料\待翻译文件\i-want-to-believe-posadism")
OCR = ROOT / "work" / "ocr" / "ocr-pages.jsonl"
WORK = ROOT / "work"
QA = ROOT / "qa"

rows = [json.loads(line) for line in OCR.read_text(encoding="utf-8").splitlines() if line.strip()]
segments = []
low_pages = []
blank_pages = []

def classify(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return "front_matter"
    if re.fullmatch(r"(?:PART\s+[IVX]+:.*|CHAPTER\s+\d+.*|\d+\.\s+.+)", stripped.replace("\n", " "), re.I):
        return "chapter_title"
    if stripped.lower() in {"contents", "acknowledgements", "introduction", "timeline", "notes", "index", "bibliography"}:
        return "heading"
    if len(stripped.split()) < 18 and "\n" not in stripped:
        return "heading"
    return "paragraph"

for page in rows:
    text = page["text"].strip()
    if page["confidence"] < 85 or page["short_or_empty"]:
        low_pages.append({"page": page["page"], "confidence": page["confidence"], "characters": page["characters"], "reason": "low_confidence_or_short"})
    if not text:
        blank_pages.append(page["page"])
    parts = [part.strip() for part in re.split(r"\n\s*\n+", text) if part.strip()]
    if not parts:
        parts = [""]
    for idx, part in enumerate(parts, 1):
        kind = classify(part)
        sid = f"p{page['page']:03d}-s{idx:03d}"
        segments.append({
            "id": sid,
            "chapter": "",
            "kind": kind,
            "source_locator": {"file": "source/I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf", "page": page["page"], "ocr_confidence": page["confidence"]},
            "source_text": part,
            "normalized_text": part,
            "target_text": "",
            "status": "untranslated",
            "term_refs": [],
            "target_language_original": None,
            "notes": ["OCR-derived; verify against page image before approval."] if page["confidence"] < 85 else [],
        })

WORK.joinpath("segments.jsonl").write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in segments) + "\n", encoding="utf-8")

source = ROOT / "source" / "I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf"
manifest = {
    "project_id": "i-want-to-believe-posadism",
    "source": str(source),
    "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "pages": len(rows),
    "ocr_pages": len(rows),
    "ocr_characters": sum(row["characters"] for row in rows),
    "average_confidence": round(sum(row["confidence"] for row in rows) / len(rows), 3),
    "segments": len(segments),
    "low_confidence_or_short_pages": low_pages,
    "blank_pages": blank_pages,
}
QA.joinpath("ocr-report.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"segments": len(segments), "low_pages": low_pages, "blank_pages": blank_pages, "average_confidence": manifest["average_confidence"]}, ensure_ascii=False))
