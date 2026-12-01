from __future__ import annotations

"""Create evidence-led review queues for bilingual book segment stores."""

import argparse
import collections
import json
import re
from pathlib import Path


YEAR_RE = re.compile(r"(?<!\d)((?:1[5-9]|20)\d{2})(s?)(?!\d)", re.IGNORECASE)
FOOTNOTE_RE = re.compile(r"\[\[FN\d{2,4}\]\]")
ENGLISH_WORD_RE = re.compile(r"\b[A-Za-z][A-Za-z'’\-]{8,}\b")
ALLOWED = {"reviewed", "approved", "retain_source", "excluded"}
SOURCE_RETAIN_KINDS = {"bibliography", "index_entry"}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def short(value: object, limit: int = 220) -> str:
    text = str(value or "").replace("\n", " ").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def add_issue(issues: list[dict], row: dict, severity: str, category: str, finding: str) -> None:
    issues.append({
        "issue_id": f"AUTO-{len(issues) + 1:05d}",
        "segment_id": row.get("id"),
        "chapter": row.get("chapter"),
        "kind": row.get("kind"),
        "source_locator": row.get("source_locator", {}),
        "severity": severity,
        "category": category,
        "source_excerpt": short(row.get("normalized_text") or row.get("source_text")),
        "target_excerpt": short(row.get("target_text")),
        "finding": finding,
        "decision": "",
        "status": "open",
        "origin": "automated-review-queue",
    })


def target_represents_year(target: str, year: str, decade: bool) -> bool:
    """Accept exact years and normal Chinese decade renderings such as 20世纪80年代."""
    if year in target:
        return True
    if decade and year.endswith("0") and year.startswith(("15", "16", "17", "18", "19")):
        century = int(year[:2]) + 1
        decade = year[2:]
        compact = f"{decade}年代"
        variants = {
            "50": "五十年代", "60": "六十年代", "70": "七十年代",
            "80": "八十年代", "90": "九十年代",
        }
        return (
            f"{century}世纪{decade}年代" in target
            or compact in target
            or variants.get(decade, "") in target
            or (decade in {"50", "60"} and ("五六十年代" in target or "50、60年代" in target))
            or (decade in {"30", "40"} and ("三四十年代" in target or "30、40年代" in target))
        )
    return False


def audit(rows: list[dict]) -> tuple[dict, list[dict]]:
    issues: list[dict] = []
    statuses = collections.Counter()
    kinds = collections.Counter()
    chapters = collections.Counter()
    in_scope = 0
    for row in rows:
        status = str(row.get("status", ""))
        kind = str(row.get("kind", ""))
        statuses[status] += 1
        kinds[kind] += 1
        if status == "excluded":
            continue
        in_scope += 1
        chapters[str(row.get("chapter", ""))] += 1
        source = str(row.get("normalized_text") or row.get("source_text") or "")
        target = str(row.get("target_text") or "")
        if status not in ALLOWED:
            add_issue(issues, row, "high", "segment status", f"Unsupported final status: {status or 'missing'}")
        if not target.strip():
            add_issue(issues, row, "high", "coverage", "In-scope segment has no target text")
            continue
        if FOOTNOTE_RE.findall(source) != FOOTNOTE_RE.findall(target):
            add_issue(issues, row, "high", "footnote marker", "Footnote markers differ between source and target")
        source_years = [(match.group(1), bool(match.group(2))) for match in YEAR_RE.finditer(source)]
        missing_years = sorted({year + ("s" if decade else "") for year, decade in source_years if not target_represents_year(target, year, decade)})
        if missing_years:
            add_issue(issues, row, "medium", "year or date", f"Source years absent from target: {', '.join(missing_years)}")
        original = row.get("target_language_original")
        if isinstance(original, dict) and original.get("status") in {"candidate", "unresolved"}:
            add_issue(issues, row, "medium", "target-language original", f"Original-text restoration remains {original.get('status')}")
        if kind not in SOURCE_RETAIN_KINDS and status != "retain_source" and len(ENGLISH_WORD_RE.findall(target)) >= 4:
            add_issue(issues, row, "low", "residual English", "Target has four or more long English tokens; verify necessity")
    summary = {
        "segments": len(rows),
        "in_scope_segments": in_scope,
        "status_counts": dict(statuses),
        "kind_counts": dict(kinds),
        "chapter_counts": dict(chapters),
        "issues": len(issues),
        "issues_by_severity": dict(collections.Counter(item["severity"] for item in issues)),
        "review_rule": "Automated queue only; every in-scope semantic segment still requires manual source-target review.",
    }
    return summary, issues


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--issues", required=True, type=Path)
    args = parser.parse_args()
    summary, issues = audit(read_jsonl(args.segments))
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.issues.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.issues.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in issues), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
