from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from common import sha256_file

REQUIRED_DIRECTORIES = ["source", "work", "review", "output", "qa"]
REQUIRED_WORK_FILES = ["book.yaml", "source-report.json", "segments.jsonl", "terminology.xlsx", "issues.xlsx", "decisions.md"]
ALLOWED_STATUSES = {"untranslated", "draft", "reviewed", "approved", "retain_source", "excluded"}
ALLOWED_ORIGINAL_STATUSES = {"candidate", "verified", "paraphrase", "unresolved", "not_applicable"}


def validate(project: Path) -> dict:
    errors = []
    warnings = []
    for relative in REQUIRED_DIRECTORIES:
        if not (project / relative).is_dir():
            errors.append(f"missing directory: {relative}")
    for relative in REQUIRED_WORK_FILES:
        if not (project / "work" / relative).is_file():
            errors.append(f"missing work file: {relative}")

    manifest_path = project / "qa" / "source-manifest.json"
    if not manifest_path.is_file():
        errors.append("missing qa/source-manifest.json")
    else:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for item in manifest.get("files", []):
            source_path = project / item["relative_path"]
            if not source_path.is_file():
                errors.append(f"manifest source is missing: {item['relative_path']}")
                continue
            actual_hash = sha256_file(source_path)
            if actual_hash != item.get("sha256"):
                errors.append(f"source hash mismatch: {item['relative_path']}")

    segment_path = project / "work" / "segments.jsonl"
    segment_count = 0
    translatable_count = 0
    ids = set()
    original_text_records = 0
    if segment_path.is_file():
        for line_number, line in enumerate(segment_path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                segment = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"invalid JSON on segments line {line_number}: {exc}")
                continue
            segment_count += 1
            segment_id = segment.get("id")
            if not segment_id:
                errors.append(f"missing segment id on line {line_number}")
            elif segment_id in ids:
                errors.append(f"duplicate segment id: {segment_id}")
            else:
                ids.add(segment_id)
            status = segment.get("status")
            if status not in ALLOWED_STATUSES:
                errors.append(f"invalid status for {segment_id}: {status}")
            if not segment.get("source_text"):
                errors.append(f"blank source text for {segment_id}")
            if status not in {"excluded", "retain_source"}:
                translatable_count += 1
            if status in {"draft", "reviewed", "approved"} and not segment.get("target_text"):
                errors.append(f"translated status without target text: {segment_id}")
            original = segment.get("target_language_original")
            if original is not None:
                original_text_records += 1
                if not isinstance(original, dict):
                    errors.append(f"target_language_original must be an object for {segment_id}")
                else:
                    original_status = original.get("status")
                    if original_status not in ALLOWED_ORIGINAL_STATUSES:
                        errors.append(f"invalid target-language-original status for {segment_id}: {original_status}")
                    if original_status == "verified":
                        for key in ("text", "work", "evidence"):
                            if not original.get(key):
                                errors.append(f"verified target-language original missing {key}: {segment_id}")
                    if status == "approved" and original_status == "candidate":
                        errors.append(f"approved segment still has candidate target-language original: {segment_id}")
                    if status == "approved" and original_status == "unresolved":
                        warnings.append(f"approved segment has unresolved target-language original: {segment_id}")

    book_yaml = project / "work" / "book.yaml"
    if book_yaml.is_file():
        text = book_yaml.read_text(encoding="utf-8")
        authority_match = re.search(r'^authority_source:\s*"([^"]+)"', text, re.MULTILINE)
        if not authority_match:
            errors.append("authority_source is not declared")
        elif authority_match.group(1).startswith("pending"):
            warnings.append("authority source is still pending")
        else:
            authority_path = project / authority_match.group(1)
            if not authority_path.is_file():
                errors.append(f"authority source is missing: {authority_match.group(1)}")
        if 'authority_status: "pending' in text:
            warnings.append("authority source has not passed ingestion validation")
        layout_match = re.search(r'^layout_reference:\s*"([^"]+)"', text, re.MULTILINE)
        if not layout_match or layout_match.group(1).startswith("pending"):
            warnings.append("Chinese layout reference is still pending")
        elif not (project / layout_match.group(1)).is_file():
            errors.append(f"layout reference is missing: {layout_match.group(1)}")

    return {
        "project": str(project.resolve()),
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "segments": segment_count,
        "translatable_segments": translatable_count,
        "target_language_original_records": original_text_records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a social-science monograph translation project.")
    parser.add_argument("project", type=Path)
    parser.add_argument("--json", dest="json_path", type=Path)
    args = parser.parse_args()
    report = validate(args.project)
    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
