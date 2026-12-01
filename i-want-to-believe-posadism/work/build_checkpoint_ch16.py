import collections
import hashlib
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
work = root / "work"
qa = root / "qa"
snapshot = work / "segments-review-20261113-70.jsonl"
rows = [json.loads(line) for line in snapshot.read_text(encoding="utf-8").splitlines() if line.strip()]
source = root / "source" / "I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf"
source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
snapshot_hash = hashlib.sha256(snapshot.read_bytes()).hexdigest()
counts = collections.Counter(row["status"] for row in rows)
markers = []
for row in rows:
    if row.get("chapter") != "ch16" or not 179 <= row["source_locator"]["page"] <= 189 or row.get("status") == "excluded":
        continue
    for match in re.finditer("[⁰¹²³⁴⁵⁶⁷⁸⁹]+", row.get("target_text", "")):
        num = int(match.group().translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")))
        markers.append((num, row["id"], row["source_locator"]["page"]))
assert [n for n, _, _ in markers] == list(range(1, 32)), markers
assert source_hash == "5f54ba8f29a7557a95b959ad5092a7c7d7d917fb6f5b11d16ce8fb14c8163f0c"
assert len({r["id"] for r in rows}) == len(rows) == 2157
registry = work / "note-registry-ch16-20261113-70.jsonl"
assert len(registry.read_text(encoding="utf-8").splitlines()) == 31

issues_path = qa / "publishing-review-issues-20261113-70.jsonl"
prior = qa / "publishing-review-issues-20261113-66.jsonl"
issues = [json.loads(line) for line in prior.read_text(encoding="utf-8").splitlines() if line.strip()]
issues.extend([
    {
        "issue_id": "IWB16-SUNDOWNING", "segment_id": "p189-s001", "severity": "medium",
        "category": "translation ambiguity", "source_excerpt": "obsessive sundowning squiggles",
        "question": "sundowning在此可能兼有晚年认知变化或作者的讽刺性用法，底本语境不足以唯一确定。",
        "recommendation": "暂译“暮年所画的执拗涂鸦”，出版终审结合作者用词与原始材料再定。",
        "decision": "暂用上述中性表达，不引入未经证实的临床诊断含义。", "status": "open",
        "source_locator": {"file": "source/I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf", "page": 189, "section": "第十六章"},
        "final_page": None, "date": "2026-11-13"
    },
    {
        "issue_id": "IWB16-LENIN-QUOTE", "segment_id": "p188-s007", "severity": "medium",
        "category": "target-language original", "source_excerpt": "history does not move in a straight line...",
        "question": "英文作者把列宁关于人的认识的原话引申为历史运动。",
        "recommendation": "既有中文原文应替代回译，同时明确原文对象是人的认识。",
        "decision": "已核对《列宁全集》第二版第55卷第305–311页；译文区分作者引申和列宁原话，原文出处记入片段元数据。",
        "status": "resolved", "source_locator": {"file": "source/I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf", "page": 188, "section": "第十六章"},
        "final_page": None, "date": "2026-11-13"
    },
    {
        "issue_id": "IWB16-NOTE-COLLATION", "segment_id": "p180-s002", "severity": "high",
        "category": "scholarly apparatus", "source_excerpt": "chapter 16 notes 1–31",
        "question": "正文脚注标记曾缺漏2、22、31，注15书目跨PDF251–252页。",
        "recommendation": "按正文与注释页原图重建落点和跨页条目。",
        "decision": "已补回缺漏标记并建立31条源文对账注册表；native_ooxml_validated仍为false。",
        "status": "resolved", "source_locator": {"file": "source/I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf", "page": 179, "section": "第十六章"},
        "final_page": None, "date": "2026-11-13"
    },
    {
        "issue_id": "IWB16-FIG05", "segment_id": "p180-s003", "severity": "low",
        "category": "figure", "source_excerpt": "Figure 5 Dante Minazzoli, 1994.",
        "question": "图5的人物、题注、位置与图像是否对应。",
        "recommendation": "核对PDF180原页与提取图片清单。",
        "decision": "人物照片、图号、题注和版面位置一致；无可辨图内文字，保留原图。",
        "status": "resolved", "source_locator": {"file": "source/I Want to Believe - Posadism, UFOs and Apocalypse Communism.pdf", "page": 180, "section": "第十六章"},
        "final_page": None, "date": "2026-11-13"
    }
])
issues_path.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in issues), encoding="utf-8")

chapter_counts = collections.Counter(row["status"] for row in rows if row.get("chapter") == "ch16")
checkpoint = {
    "date": "2026-11-13", "source_sha256": source_hash,
    "segment_snapshot": "work/segments-review-20261113-70.jsonl",
    "segment_snapshot_sha256": snapshot_hash, "segments": len(rows),
    "status_counts": dict(counts), "chapter_review": {
        "ch16": {"body_pdf_pages": [179, 189], "first_pass_reviewed_segments": 20,
                 "status_counts": dict(chapter_counts), "figures_checked": ["fig-05"],
                 "note_registry": "work/note-registry-ch16-20261113-70.jsonl",
                 "notes": 31, "markers": [1, 31], "marker_sequence_verified": True,
                 "native_ooxml_validated": False, "publication_gate": False}},
    "source_hash_verified": True, "publication_gate": False,
    "formal_outputs": [],
    "next": "继续完成第十六章余下翻译审校和未完成章节；随后逐章复核注释、索引、前置内容，再制作并渲染DOCX/PDF/EPUB。"
}
(qa / "checkpoint-20261113-70.json").write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"checkpoint": "70", "snapshot_sha256": snapshot_hash, "status_counts": dict(counts), "chapter16_markers": len(markers), "issues": len(issues)}, ensure_ascii=False))
