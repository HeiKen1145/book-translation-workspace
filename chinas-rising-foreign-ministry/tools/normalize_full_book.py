from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


LINE_HYPHEN = re.compile(r"\b([A-Za-z]{2,})-\s+([a-z]{2,})\b")
NUMERIC_TOKEN = re.compile(r"(?<![A-Za-z])(?=[0-9IOl.–—-]*\d)[0-9IOl]+(?:[.–—-][0-9IOl]+)*(?![A-Za-z])")
JOINED_LITERALS = {
    "ofthe": "of the",
    "ofa": "of a",
    "ofan": "of an",
    "ofits": "of its",
    "offield": "of field",
    "offields": "of fields",
    "inthe": "in the",
    "tothe": "to the",
    "forthe": "for the",
    "withthe": "with the",
    "fromthe": "from the",
    "andthe": "and the",
    "asthe": "as the",
    "atthe": "at the",
    "bythe": "by the",
    "onthe": "on the",
    "andits": "and its",
    "andinstitutions": "and institutions",
    "foreignpolicy": "foreign policy",
    "anywaybeing": "any way being",
    "expost": "ex post",
    "ofcommunication": "of communication",
    "ofArbitration": "of Arbitration",
    "topractice": "to practice",
    "ofconceptualising": "of conceptualising",
    "ofinstitutional": "of institutional",
    "withintraorganization": "with intraorganization",
    "oforganization": "of organization",
    "ofcommunities": "of communities",
    "responsewas": "response was",
    "ofrealist": "of realist",
}
KEEP_HYPHEN = {
    ("self", "perceived"),
    ("so", "called"),
    ("lower", "level"),
    ("higher", "level"),
    ("high", "quality"),
    ("low", "level"),
    ("practice", "sensitive"),
    ("in", "depth"),
    ("eighty", "four"),
    ("rule", "and"),
    ("psychology", "or"),
    ("decision", "making"),
    ("problem", "solving"),
    ("state", "owned"),
    ("state", "sanctioned"),
    ("career", "damaging"),
    ("well", "known"),
    ("track", "two"),
    ("track", "one"),
    ("game", "playing"),
    ("sought", "after"),
    ("diplomat", "turned"),
    ("conversation", "generating"),
}
COMPOUND_PREFIXES = {
    "anti",
    "cross",
    "full",
    "high",
    "intra",
    "inter",
    "long",
    "low",
    "middle",
    "multi",
    "non",
    "part",
    "post",
    "pre",
    "pro",
    "quasi",
    "self",
    "semi",
    "short",
    "so",
    "state",
    "sub",
    "trans",
    "well",
}
COMPOUND_TAILS = {
    "based",
    "centered",
    "damaging",
    "driven",
    "level",
    "making",
    "oriented",
    "related",
    "sensitive",
    "specific",
    "term",
}


def load_dictionary(path: Path) -> set[str]:
    words = set()
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines()[1:]:
        token = line.split("/", 1)[0].strip().lower()
        if token:
            words.add(token)
    return words


def hyphen_decision(left: str, right: str, dictionary: set[str], corpus: str) -> tuple[str, str]:
    left_lower = left.lower()
    right_lower = right.lower()
    joined = left + right
    hyphenated = left + "-" + right
    pair = (left_lower, right_lower)
    if pair in KEEP_HYPHEN:
        return hyphenated, "manual_keep_hyphen"
    if re.search(rf"\b{re.escape(hyphenated)}\b", corpus, flags=re.I):
        return hyphenated, "attested_hyphen"
    if re.search(rf"\b{re.escape(joined)}\b", corpus, flags=re.I):
        return joined, "attested_join"
    if hyphenated.lower() in dictionary:
        return hyphenated, "dictionary_hyphen"
    if joined.lower() in dictionary:
        return joined, "dictionary_join"
    if left_lower in COMPOUND_PREFIXES or right_lower in COMPOUND_TAILS:
        return hyphenated, "compound_heuristic"
    if left_lower in dictionary and right_lower in dictionary:
        return hyphenated, "two_words_heuristic"
    return joined, "fallback_join"


def normalize_text(text: str, dictionary: set[str], corpus: str) -> tuple[str, list[dict[str, str]]]:
    changes: list[dict[str, str]] = []

    def replace_hyphen(match: re.Match[str]) -> str:
        before = match.group(0)
        after, reason = hyphen_decision(match.group(1), match.group(2), dictionary, corpus)
        if before != after:
            changes.append({"kind": "line_hyphen", "reason": reason, "before": before, "after": after})
        return after

    normalized = LINE_HYPHEN.sub(replace_hyphen, text)

    def replace_number(match: re.Match[str]) -> str:
        before = match.group(0)
        after = before.translate(str.maketrans({"I": "1", "l": "1", "O": "0"}))
        if before != after:
            changes.append({"kind": "numeric_glyph", "reason": "numeric_context", "before": before, "after": after})
        return after

    normalized = NUMERIC_TOKEN.sub(replace_number, normalized)
    for before, after in JOINED_LITERALS.items():
        pattern = re.compile(rf"\b{re.escape(before)}\b", flags=re.I)
        if pattern.search(normalized):
            replacement = after.capitalize() if before[0].isupper() else after
            normalized, count = pattern.subn(replacement, normalized)
            changes.extend(
                {"kind": "joined_words", "reason": "literal", "before": before, "after": replacement}
                for _ in range(count)
            )

    repaired = re.sub(r"(?<=[A-Za-z0-9])(?=[‘“])", " ", normalized)
    repaired = re.sub(r"(?<=”)(?=[A-Za-z])", " ", repaired)
    repaired = re.sub(r"\b([A-Za-z]+s)’(?=[A-RT-Za-rt-z])", r"\1’ ", repaired)
    if repaired != normalized:
        changes.append({"kind": "quotation_spacing", "reason": "joined_quote", "before": "joined", "after": "spaced"})
        normalized = repaired
    return normalized, changes


def normalize_cross_segment_splits(rows: list[dict[str, object]], dictionary: set[str], corpus: str, report: list[dict[str, object]]) -> None:
    by_id = {str(row["id"]): row for row in rows}
    for row in rows:
        next_id = row.get("continues_in")
        if not next_id:
            continue
        following = by_id[str(next_id)]
        left_text = str(row.get("normalized_text", ""))
        right_text = str(following.get("normalized_text", ""))
        match_left = re.search(r"\b([A-Za-z]{2,})-$", left_text)
        match_right = re.match(r"([a-z]{2,})\b", right_text)
        if not match_left or not match_right:
            continue
        replacement, reason = hyphen_decision(match_left.group(1), match_right.group(1), dictionary, corpus)
        row["normalized_text"] = left_text[: match_left.start(1)] + replacement
        following["normalized_text"] = right_text[match_right.end():].lstrip()
        report.append(
            {
                "id": row["id"],
                "kind": "cross_segment_word",
                "reason": reason,
                "before": f"{match_left.group(1)}- | {match_right.group(1)}",
                "after": replacement,
            }
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--parts-dir", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument(
        "--dictionary",
        type=Path,
        default=Path(r"C:\Program Files\LibreOffice\share\extensions\dict-en\en_US.dic"),
    )
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in args.segments.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    dictionary = load_dictionary(args.dictionary)
    corpus = "\n".join(str(row.get("normalized_text", row.get("source_text", ""))) for row in rows)
    report_rows: list[dict[str, object]] = []
    counts: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    for row in rows:
        if row.get("status") != "untranslated" or str(row.get("chapter")) == "1":
            continue
        normalized, changes = normalize_text(str(row.get("normalized_text", row.get("source_text", ""))), dictionary, corpus)
        row["normalized_text"] = normalized
        if changes:
            report_rows.append({"id": row["id"], "changes": changes})
            counts.update(str(change["kind"]) for change in changes)
            reasons.update(str(change["reason"]) for change in changes)
            notes = list(row.get("notes", []))
            if "conversion_noise_normalized" not in notes:
                notes.append("conversion_noise_normalized")
            row["notes"] = notes

    cross_segment: list[dict[str, object]] = []
    normalize_cross_segment_splits(rows, dictionary, corpus, cross_segment)
    if cross_segment:
        counts.update(str(change["kind"]) for change in cross_segment)
        reasons.update(str(change["reason"]) for change in cross_segment)

    payload = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(payload, encoding="utf-8")
    args.parts_dir.mkdir(parents=True, exist_ok=True)
    by_chapter: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        by_chapter.setdefault(str(row["chapter"]), []).append(row)
    name_map = {
        "front": "front",
        "introduction": "introduction",
        "1": "chapter-1",
        "2": "chapter-2",
        "3": "chapter-3",
        "4": "chapter-4",
        "5": "chapter-5",
        "conclusion": "conclusion",
        "appendix-a": "appendix-a",
        "appendix-b": "appendix-b",
        "references": "references",
        "index": "index",
    }
    for chapter, chapter_rows in by_chapter.items():
        (args.parts_dir / f"{name_map[chapter]}.jsonl").write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in chapter_rows) + "\n",
            encoding="utf-8",
        )
    report = {
        "segments": len(rows),
        "segments_changed": len(report_rows),
        "change_counts": dict(counts),
        "reason_counts": dict(reasons),
        "cross_segment_changes": cross_segment,
        "segments_with_changes": report_rows,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "segments_with_changes"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
