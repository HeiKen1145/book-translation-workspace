from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path


def source_forms(source_term: str) -> list[str]:
    forms = {source_term.strip()}
    match = re.fullmatch(r"(.+?)\s*\(([^()]+)\)", source_term.strip())
    if match:
        forms.add(match.group(1).strip())
        forms.add(match.group(2).strip())
    return sorted((form for form in forms if form), key=len, reverse=True)


def matches(text: str, form: str) -> bool:
    if re.fullmatch(r"[A-Za-z0-9 -]+", form):
        return bool(re.search(rf"(?i)(?<![A-Za-z0-9]){re.escape(form)}(?![A-Za-z0-9])", text))
    return form in text


def annotate(segments_path: Path, terminology_path: Path, output_path: Path) -> dict:
    terms = json.loads(terminology_path.read_text(encoding="utf-8"))
    segments = [
        json.loads(line)
        for line in segments_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    counts: Counter[str] = Counter()
    for segment in segments:
        text = segment.get("source_text", "")
        refs = []
        for term in terms:
            source_term = term["source_term"]
            if any(matches(text, form) for form in source_forms(source_term)):
                refs.append(source_term)
                counts[source_term] += 1
        segment["term_refs"] = refs

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp = output_path.with_suffix(output_path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8", newline="\n") as stream:
        for segment in segments:
            stream.write(json.dumps(segment, ensure_ascii=False) + "\n")
    os.replace(temp, output_path)
    return {
        "segments": len(segments),
        "segments_with_terms": sum(1 for segment in segments if segment["term_refs"]),
        "matched_terms": dict(counts.most_common()),
        "unmatched_terms": [term["source_term"] for term in terms if term["source_term"] not in counts],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Attach terminology references to JSONL book segments.")
    parser.add_argument("segments", type=Path)
    parser.add_argument("terminology", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = annotate(args.segments, args.terminology, args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
