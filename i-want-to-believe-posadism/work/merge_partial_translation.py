import json
from pathlib import Path

root = Path(r"F:\学习资料\待翻译文件\i-want-to-believe-posadism")
segments_path = root / "work" / "segments.jsonl"
translation_path = root / "work" / "translations-ch01-part01.jsonl"
rows = [json.loads(x) for x in segments_path.read_text(encoding="utf-8").splitlines() if x.strip()]
translations = {}
for line in translation_path.read_text(encoding="utf-8").splitlines():
    if line.strip():
        item = json.loads(line)
        translations[str(item["id"])] = item
for row in rows:
    item = translations.get(str(row["id"]))
    if item:
        row["target_text"] = item["target_text"]
        row["status"] = item.get("status", "reviewed")
        row.setdefault("notes", []).extend(item.get("notes", []))
        row["notes"] = list(dict.fromkeys(row["notes"]))
out = root / "work" / "segments-ch01-partial.jsonl"
out.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
print(json.dumps({"total": len(rows), "translated": sum(bool(r.get("target_text")) for r in rows), "output": str(out)}, ensure_ascii=False))
