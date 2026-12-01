"""Apply final bibliography spacing corrections for chapter 18 notes."""
import json
import sys
from pathlib import Path

base, output = map(Path, sys.argv[1:3])
rows = [json.loads(line) for line in base.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
by_id = {row["id"]: row for row in rows}
if len(by_id) != len(rows):
    raise ValueError("Duplicate segment IDs")
if output.exists():
    raise FileExistsError(output)

fixes = {
    "p256-s002": [("Riddell译， 可在", "Riddell译，可在")],
    "p256-s006": [("Aveling译， Moscow:", "Aveling译，Moscow:")],
    "p257-s002": [("M_E. Sharpe", "M.E. Sharpe")],
}
decisions = []
for segment_id, replacements in fixes.items():
    row = by_id[segment_id]
    text = row.get("target_text", "")
    for old, new in replacements:
        count = text.count(old)
        if count != 1:
            raise ValueError(f"Expected one occurrence of {old!r} in {segment_id}; got {count}")
        text = text.replace(old, new, 1)
    decisions.append({"id": segment_id, "target_text": text, "status": "draft",
                      "notes": ["尾注图像复核后的英文书目分隔格式微调；不更改书目信息。"]})

output.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in decisions), encoding="utf-8")
print(json.dumps({"note_segments": len(decisions), "output": str(output)}, ensure_ascii=False))
