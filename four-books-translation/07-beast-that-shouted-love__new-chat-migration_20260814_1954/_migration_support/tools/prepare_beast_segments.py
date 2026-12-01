from __future__ import annotations

import argparse
import json
from pathlib import Path


TITLE_SOURCE = {
    "introduction": "Introduction: The Waves in Rio",
    "story_01": "The Beast That Shouted Love at the Heart of the World",
    "story_02": "Along the Scenic Route",
    "story_03": "Phoenix",
    "story_04": "Asleep: With Still Hands",
    "story_05": "Santa Claus vs. S.P.I.D.E.R.",
    "story_06": "Try a Dull Knife",
    "story_07": "The Pitll Pawob Division",
    "story_08": "The Place with No Name",
    "story_09": "White on White",
    "story_10": "Run for the Stars",
    "story_11": "Are You Listening?",
    "story_12": "S.R.O.",
    "story_13": "Worlds to Kill",
    "story_14": "Shattered Like a Glass Goblin",
    "story_15": "A Boy and His Dog",
}

TITLE_ZH = {
    "introduction": "导言：里约的海浪",
    "story_01": "在世界中心呐喊爱的野兽",
    "story_02": "沿观景公路前行",
    "story_03": "凤凰",
    "story_04": "沉睡：双手静止",
    "story_05": "圣诞老人对决S.P.I.D.E.R.",
    "story_06": "试试钝刀",
    "story_07": "皮特尔·帕沃布分部",
    "story_08": "无名之地",
    "story_09": "白上之白",
    "story_10": "向星辰奔逃",
    "story_11": "你在听吗？",
    "story_12": "单间公寓",
    "story_13": "待宰的世界",
    "story_14": "碎如玻璃妖精",
    "story_15": "男孩和他的狗",
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the translation-ready Beast segment store.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()

    rows = read_jsonl(args.source)
    output = []
    excluded = 0
    title_count = 0
    for row in rows:
        row = dict(row)
        if row.get("chapter") == "praise":
            row["status"] = "excluded"
            row["target_text"] = ""
            row.setdefault("notes", []).append("excluded:publisher-praise-and-marketing")
            excluded += 1
            output.append(row)
            continue
        chapter = row.get("chapter")
        if row.get("kind") == "heading" and chapter in TITLE_SOURCE and row["id"].endswith("s0001"):
            row["normalized_text"] = TITLE_SOURCE[chapter]
            row["target_text"] = TITLE_ZH[chapter]
            row["status"] = "reviewed"
            row.setdefault("notes", []).append("heading-restored-from-epub-navigation-and-chapter-xhtml")
            title_count += 1
        elif chapter == "front-matter" and row.get("kind") == "front_matter":
            # Dedication is meaningful front matter and remains in scope.
            row["status"] = "untranslated"
        output.append(row)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in output), encoding="utf-8")
    report = {
        "source_segments": len(rows),
        "output_segments": len(output),
        "excluded_praise_segments": excluded,
        "restored_title_segments": title_count,
        "story_count": 15,
        "body_media_count": 0,
        "package_media_count": 4,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
