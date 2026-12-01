from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


DIGIT_RE = re.compile(r"(?<![A-Za-z])\d+(?:[.,]\d+)*(?![A-Za-z])")
SUP_RE = re.compile(r"[\u00b9\u00b2\u00b3\u2070\u2074-\u2079]+")
FORBIDDEN_PREFIXES = ("译文：", "以下是", "翻译如下", "当然，以下")
KEY_TERMS = {
    "assertiveness": ("强势",),
    "practice theory": ("实践理论",),
    "habitus": ("惯习",),
    "diplomatic field": ("外交场域",),
    "representational role": ("表征作用", "表征职责", "表征职能"),
    "corporate practices": ("团体实践",),
    "embodied practices": ("具身实践",),
    "communicative practices": ("沟通实践",),
    "Ministry of Foreign Affairs": ("外交部",),
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def normalize_number(token: str) -> str:
    return token.replace(",", "")


def numbers(text: str) -> Counter[str]:
    return Counter(normalize_number(token) for token in DIGIT_RE.findall(text))


def superscripts(text: str) -> Counter[str]:
    return Counter(SUP_RE.findall(text))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    project = args.project.resolve()
    source_rows = read_jsonl(project / "work/segments-full.normalized.jsonl")
    by_id = {row["id"]: row for row in source_rows}
    findings: list[dict] = []
    checked = 0

    for file in sorted((project / "work/translations").glob("*.jsonl")):
        for item in read_jsonl(file):
            checked += 1
            ids = item["ids"]
            source = " ".join((by_id[id].get("normalized_text") or by_id[id].get("source_text", "")) for id in ids)
            target = item.get("target", "").strip()
            if item.get("status") == "excluded":
                continue
            if not target:
                findings.append({"severity": "error", "type": "empty_target", "ids": ids})
                continue
            if target.startswith(FORBIDDEN_PREFIXES):
                findings.append({"severity": "error", "type": "model_preface", "ids": ids, "target": target[:80]})

            src_sup = superscripts(source)
            tgt_sup = superscripts(target)
            if src_sup != tgt_sup:
                findings.append(
                    {
                        "severity": "error",
                        "type": "footnote_marker_mismatch",
                        "ids": ids,
                        "source": dict(src_sup),
                        "target": dict(tgt_sup),
                    }
                )

            src_numbers = numbers(source)
            tgt_numbers = numbers(target)
            missing = src_numbers - tgt_numbers
            added = tgt_numbers - src_numbers
            if missing or added:
                findings.append(
                    {
                        "severity": "review",
                        "type": "number_mismatch",
                        "ids": ids,
                        "missing": dict(missing),
                        "added": dict(added),
                    }
                )

            lower = source.lower()
            for english, chinese_options in KEY_TERMS.items():
                if english.lower() in lower and not any(option in target for option in chinese_options):
                    findings.append(
                        {
                            "severity": "review",
                            "type": "term_not_observed",
                            "ids": ids,
                            "source_term": english,
                            "expected_any": chinese_options,
                        }
                    )

            for left, right, name in (("“", "”", "double_quotes"), ("‘", "’", "single_quotes")):
                if target.count(left) != target.count(right):
                    findings.append(
                        {
                            "severity": "review",
                            "type": "unbalanced_quotes",
                            "quote_type": name,
                            "ids": ids,
                            "left": target.count(left),
                            "right": target.count(right),
                        }
                    )

    counts = Counter(finding["severity"] for finding in findings)
    report = {
        "checked_translation_groups": checked,
        "finding_counts": dict(counts),
        "findings": findings,
    }
    output = args.output or project / "qa/full-translation-integrity.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"checked_translation_groups": checked, "finding_counts": dict(counts), "report": str(output)}, ensure_ascii=False, indent=2))
    if counts.get("error"):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
