from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from pypdf import PdfReader


CHAPTERS = [
    (
        "introduction",
        "导论　中国外交部与外交官为何至关重要（比我们以为的更重要）",
        "中国外交部与外交官为何",
        ["崛起中的中国外交部及其表征作用", "实践理论路径与中国外交", "研究范围", "本书结构"],
    ),
    (
        "1",
        "第一章　中国外交政策、外交部的角色与“实践转向”",
        "中国外交政策、外交部的角色",
        [
            "一个“强势”的中国", "精英行动者与官僚政治", "历史、传统与文化", "国内政治与民族主义",
            "前后不一的外交政策实践", "现有文献的不足", "中国外交与实践理论", "实践的界定",
            "国际关系中的实践理论", "实践概念的操作化", "惯习", "场域", "研究设计",
        ],
    ),
    (
        "2",
        "第二章　外交地位的上升",
        "外交地位的上升",
        ["中国的外交政策与外交", "中国外交的具身实践与沟通实践", "东盟的南海问题声明", "团体实践与个体实践", "结语"],
    ),
    (
        "3",
        "第三章　中国的外交场域",
        "第三章",
        [
            "场域的转变", "研究场域", "中国外交场域", "习近平主席掌控全局", "约束", "忠诚展示",
            "跨国场域", "横贯性扰动", "第二轨道外交场域", "多边场域", "中国—马来西亚双边场域", "结论",
        ],
    ),
    (
        "4",
        "第四章　制度惯习与外交部的身份效应",
        "制度惯习与外交部的身份效应",
        ["制度惯习", "外交部的成立与发展", "绘制外交部惯习", "制度记忆与历史", "政治忠诚", "制度纪律与自我规制", "外交部的身份效应", "结论"],
    ),
    (
        "5",
        "第五章　中国的推特外交",
        "第五章",
        ["中国推特外交案例", "中国对话语权的运用", "话语的放大", "内外抵抗", "结论"],
    ),
    (
        "conclusion",
        "结论　强势性的表现与“战狼”",
        "强势性的表现与",
        ["解释中国的外交部与外交", "以实践路径研究中国", "方法论挑战与创新", "实践理论与中国外交研究"],
    ),
    (
        "appendix-a",
        "附录A　中国在东南亚的合作行为与强势行为实例",
        "中国在东南亚的合作行为",
        [],
    ),
    ("appendix-b", "附录B　受访者概况", "受访者概况", []),
    ("references", "参考文献", "参考文献", []),
    ("index", "索引", "索引", []),
]


INDEX_TERMS = [
    "外交部", "中国外交", "中国外交政策", "强势性", "强势外交", "战狼外交", "实践理论", "实践转向",
    "惯习", "制度惯习", "场域", "外交场域", "跨国场域", "横贯性扰动", "表征作用", "具身实践",
    "沟通实践", "团体实践", "个体实践", "话语权", "推特外交", "公众舆论", "忠诚", "政治忠诚",
    "制度纪律", "自我规制", "社会化", "约束", "东盟", "南海", "一带一路", "外交学院",
    "中国人民解放军", "中共中央政治局常委会", "中央外事工作委员会", "中共中央对外联络部", "国有企业",
    "智库", "外交官", "第二轨道外交", "多边外交",
    "王毅", "杨洁篪", "习近平", "赵立坚", "华春莹", "耿爽", "洪磊", "周恩来", "毛泽东", "邓小平",
    "布迪厄", "Pouliot", "Neumann", "Adler-Nissen", "民族主义", "官僚政治", "制度记忆", "社会资本",
    "外交礼仪", "记者会", "蓝厅", "国际新闻中心", "一个中国原则",
]


def norm(value: str) -> str:
    return re.sub(r"\s+", "", value).replace("／", "/").replace("—", "-")


def visible_page_number(text: str, physical: int, known: dict[int, int]) -> int | None:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines and re.fullmatch(r"\d{1,3}", lines[0]):
        return int(lines[0])
    if physical == 11:
        return 1
    previous = known.get(physical - 1)
    return previous + 1 if previous is not None else None


def find_page(texts: list[str], needle: str, start: int, end: int, *, line_exact: bool = False) -> int:
    normalized_needle = norm(needle)
    for index in range(start - 1, end):
        if line_exact:
            lines = [norm(line) for line in texts[index].splitlines()]
            if normalized_needle in lines:
                return index + 1
        elif normalized_needle in norm(texts[index]):
            return index + 1
    raise ValueError(f"heading not found: {needle!r} in physical pages {start}-{end}")


def compact_pages(pages: list[int]) -> list[str]:
    if not pages:
        return []
    pages = sorted(set(pages))
    result: list[str] = []
    start = previous = pages[0]
    for page in pages[1:]:
        if page == previous + 1:
            previous = page
            continue
        result.append(str(start) if start == previous else f"{start}—{previous}")
        start = previous = page
    result.append(str(start) if start == previous else f"{start}—{previous}")
    return result


def select_index_pages(term: str, body: list[tuple[int, str]], limit: int = 24) -> list[int]:
    needle = norm(term)
    matches: list[tuple[int, int]] = []
    for printed_page, text in body:
        count = norm(text).count(needle)
        if count:
            matches.append((printed_page, count))
    if len(matches) <= limit:
        return [page for page, _ in matches]
    ranked = sorted(matches, key=lambda item: (-item[1], item[0]))
    selected = {page for page, _ in ranked[: limit - 2]}
    selected.add(matches[0][0])
    selected.add(matches[-1][0])
    return sorted(selected)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--toc", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    reader = PdfReader(str(args.pdf))
    texts = [page.extract_text() or "" for page in reader.pages]
    chapter_starts: list[int] = []
    cursor = 1
    for _, _, marker, _ in CHAPTERS:
        chapter_starts.append(find_page(texts, marker, cursor, len(texts)))
        cursor = chapter_starts[-1] + 1

    physical_to_printed: dict[int, int] = {}
    for physical, text in enumerate(texts, start=1):
        number = visible_page_number(text, physical, physical_to_printed)
        if number is not None:
            physical_to_printed[physical] = number

    toc_entries: list[dict[str, object]] = []
    missing_headings: list[str] = []
    for chapter_index, (_, display_title, _, headings) in enumerate(CHAPTERS):
        start = chapter_starts[chapter_index]
        end = chapter_starts[chapter_index + 1] - 1 if chapter_index + 1 < len(chapter_starts) else len(texts)
        page = physical_to_printed.get(start)
        if page is None:
            raise ValueError(f"no visible page number for chapter start on physical page {start}")
        toc_entries.append({"title": display_title, "level": 1, "page": page})
        search_cursor = start
        for heading in headings:
            try:
                physical = find_page(texts, heading, search_cursor, end, line_exact=True)
            except ValueError:
                try:
                    physical = find_page(texts, heading, search_cursor, end)
                except ValueError:
                    missing_headings.append(f"{display_title}: {heading}")
                    continue
            printed = physical_to_printed.get(physical)
            if printed is None:
                missing_headings.append(f"{display_title}: {heading} (page number missing)")
                continue
            toc_entries.append({"title": heading, "level": 2, "page": printed})
            search_cursor = physical

    body_end = chapter_starts[-2] - 1
    body = [
        (physical_to_printed[physical], texts[physical - 1])
        for physical in range(chapter_starts[0], body_end + 1)
        if physical in physical_to_printed
    ]
    index_entries: list[dict[str, object]] = []
    absent_terms: list[str] = []
    for term in INDEX_TERMS:
        pages = select_index_pages(term, body)
        if not pages:
            absent_terms.append(term)
            continue
        index_entries.append({"term": term, "pages": compact_pages(pages)})
    index_entries.sort(key=lambda item: str(item["term"]))

    args.toc.parent.mkdir(parents=True, exist_ok=True)
    args.index.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.toc.write_text(json.dumps(toc_entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.index.write_text(json.dumps(index_entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {
        "pdf_pages": len(texts),
        "chapter_physical_starts": dict(zip((item[0] for item in CHAPTERS), chapter_starts)),
        "toc_entries": len(toc_entries),
        "index_entries": len(index_entries),
        "missing_headings": missing_headings,
        "absent_index_terms": absent_terms,
        "max_index_page_groups": max((len(item["pages"]) for item in index_entries), default=0),
    }
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
