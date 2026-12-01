import json
from pathlib import Path

root = Path(r"F:\学习资料\待翻译文件\i-want-to-believe-posadism")
sections = json.loads((root / "work" / "chapter_map.json").read_text(encoding="utf-8"))["sections"]
rows = [json.loads(x) for x in (root / "work" / "segments.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
for row in rows:
    page = int(row["source_locator"]["page"])
    match = next((s for s in sections if s["pdf_start"] <= page <= s["pdf_end"]), None)
    if match:
        row["chapter"] = match["id"]
        if match["id"] in {"notes", "index"}:
            row["kind"] = "endnote" if match["id"] == "notes" else "index_entry"
        row["source_locator"]["section"] = match["label"]
(root / "work" / "segments.jsonl").write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
print(f"annotated={len(rows)}")
