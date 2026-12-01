from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


HYPHENATED = re.compile(r"\b([A-Za-z]{2,})-\s+([a-z]{2,})\b")
DIGIT_LETTER = re.compile(r"\b(?:\d+[IOl]\d*|[IOl]\d+)\b")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in args.segments.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    active = [row for row in rows if row.get("status") == "untranslated" and str(row.get("chapter")) != "1"]
    corpus = "\n".join(str(row.get("normalized_text", row.get("source_text", ""))) for row in active)
    pair_counts: Counter[tuple[str, str]] = Counter()
    contexts: defaultdict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    digits: Counter[str] = Counter()
    for row in active:
        text = str(row.get("normalized_text", row.get("source_text", "")))
        for match in HYPHENATED.finditer(text):
            key = (match.group(1), match.group(2))
            pair_counts[key] += 1
            if len(contexts[key]) < 3:
                contexts[key].append({"id": str(row["id"]), "text": text[max(0, match.start() - 50): match.end() + 50]})
        digits.update(DIGIT_LETTER.findall(text))
    hyphens = []
    for (left, right), count in pair_counts.most_common():
        joined = left + right
        hyphenated = left + "-" + right
        hyphens.append(
            {
                "left": left,
                "right": right,
                "count": count,
                "joined_occurrences": len(re.findall(rf"\b{re.escape(joined)}\b", corpus, flags=re.I)),
                "hyphenated_occurrences": len(re.findall(rf"\b{re.escape(hyphenated)}\b", corpus, flags=re.I)),
                "contexts": contexts[(left, right)],
            }
        )
    report = {"active_segments": len(active), "hyphens": hyphens, "digit_letter_tokens": dict(digits.most_common())}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"active_segments": len(active), "unique_hyphen_pairs": len(hyphens), "digit_tokens": len(digits)}, indent=2))


if __name__ == "__main__":
    main()
