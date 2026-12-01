import json
import sys
from pathlib import Path

segments = Path(sys.argv[1])
translation_map = Path(sys.argv[2])
output = Path(sys.argv[3])

rows = [json.loads(line) for line in segments.read_text(encoding="utf-8").splitlines() if line.strip()]
updates = {}
for line in translation_map.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    item = json.loads(line)
    updates[item["id"]] = item

for row in rows:
    item = updates.get(row["id"])
    if not item:
        continue
    if "target_text" in item:
        row["target_text"] = item["target_text"]
    if "chapter" in item:
        row["chapter"] = item["chapter"]
    if "kind" in item:
        row["kind"] = item["kind"]
    row["status"] = item.get("status", "reviewed")
    if item.get("notes"):
        row.setdefault("notes", []).extend(item["notes"])
        row["notes"] = list(dict.fromkeys(row["notes"]))
    if "target_language_original" in item:
        row["target_language_original"] = item["target_language_original"]

output.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
print(json.dumps({"total": len(rows), "updated": len(updates), "translated": sum(bool(r.get("target_text")) for r in rows), "output": str(output)}, ensure_ascii=False))
