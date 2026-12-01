"""Normalize note punctuation and spacing after source-image collation."""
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
    "p255-s008": [("这已经不是J.波萨达斯所处的阶段。他不可能预见，已经高度发展的再生进程在形式上竟会发生倒退", "这不是J.波萨达斯所处的阶段。他不可能预见，高度发展的再生进程会在形式上倒退"), ("。”Joel Horacio", "。” Joel Horacio")],
    "p255-s009": [("在线版： http", "在线版：http")],
    "p255-s011": [("在线版： http", "在线版：http")],
    "p256-s002": [("“Theses on Comintern Tactics” 5 December", "“Theses on Comintern Tactics,” 5 December"), ("查阅： https", "查阅：https")],
    "p256-s005": [("查阅： https", "查阅：https")],
    "p256-s006": [("查阅： https", "查阅：https")],
    "p256-s008": [("/depression/ wfmh_", "/depression/wfmh_")],
    "p256-s009": [("在线访问： http", "在线访问：http")],
    "p256-s010": [("在线版： https", "在线版：https")],
    "p256-s011": [("M.E. Sharpe", "M.E. Sharpe"), ("查阅： https", "查阅：https")],
    "p256-s012": [("同上， https", "同上，https")],
    "p256-s013": [("译， Moscow", "译，Moscow"), ("查阅： https", "查阅：https")],
    "p257-s003": [("网页存档： https", "网页存档：https")],
    "p257-s004": [("在线版： http", "在线版：http")],
    "p257-s006": [("译， New York", "译，New York"), ("查阅： https", "查阅：https")],
    "p257-s007": [("译， https", "译，https")],
}

decisions = []
for segment_id, replacements in fixes.items():
    row = by_id[segment_id]
    text = row.get("target_text", "")
    before = text
    for old, new in replacements:
        if old == new:
            continue
        count = text.count(old)
        if count != 1:
            raise ValueError(f"Expected one occurrence of {old!r} in {segment_id}; got {count}")
        text = text.replace(old, new, 1)
    if text != before:
        decisions.append({"id": segment_id, "target_text": text, "status": "draft",
                          "notes": ["复核PDF255–257页注释图后统一中英文分隔空格与引文标点；保留原书书目信息。"]})

output.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in decisions), encoding="utf-8")
print(json.dumps({"note_segments": len(decisions), "output": str(output)}, ensure_ascii=False))
