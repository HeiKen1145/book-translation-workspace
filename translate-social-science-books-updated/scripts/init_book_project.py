from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

from common import sha256_file, slugify, write_json, yaml_scalar
from inspect_book import inspect


def write_book_yaml(path: Path, source_name: str, source_hash: str, project_id: str) -> None:
    source_format = Path(source_name).suffix.lower().lstrip(".") or "unknown"
    content = "\n".join(
        [
            f"project_id: {yaml_scalar(project_id)}",
            f"source_title: {yaml_scalar('China’s Rising Foreign Ministry' if 'Chinas Rising Foreign' in source_name else Path(source_name).stem)}",
            f"source_author: {yaml_scalar('Dylan M. H. Loh' if 'Chinas Rising Foreign' in source_name else '')}",
            'source_language: "en"',
            'target_language: "zh-Hans"',
            f"authority_source: {yaml_scalar('source/' + source_name)}",
            'authority_basis: "single-source"',
            'authority_status: "pending-ingestion-validation"',
            f"source_format: {yaml_scalar(source_format)}",
            "supporting_sources: []",
            'pilot_chapter: "1"',
            'translation_register: "mainland-academic"',
            'term_display: "first-use-bilingual"',
            'scholarly_apparatus: "preserve-all-and-rebuild-index"',
            'layout_reference: "pending-user-sample"',
            "layout_reference_sources: []",
            'style_profile_status: "pending"',
            'glossary_status: "candidate"',
            f"created: {yaml_scalar(date.today().isoformat())}",
            f"source_sha256: {yaml_scalar(source_hash)}",
            "",
        ]
    )
    path.write_text(content, encoding="utf-8")


def initialize(source: Path, project_root: Path) -> dict:
    source_hash = sha256_file(source)
    project_id = project_root.name or slugify(source.stem, source_hash)
    project_root.mkdir(parents=True, exist_ok=False)
    for relative in ["source", "work/assets", "review", "output", "qa"]:
        (project_root / relative).mkdir(parents=True, exist_ok=True)

    copied_source = project_root / "source" / source.name
    shutil.copy2(source, copied_source)
    copied_hash = sha256_file(copied_source)
    if copied_hash != source_hash:
        raise RuntimeError("copied source hash does not match the original")

    report = inspect(copied_source)
    write_json(project_root / "work" / "source-report.json", report)
    write_json(
        project_root / "qa" / "source-manifest.json",
        {
            "files": [
                {
                    "relative_path": f"source/{source.name}",
                    "sha256": source_hash,
                    "size_bytes": source.stat().st_size,
                }
            ]
        },
    )
    write_book_yaml(project_root / "work" / "book.yaml", source.name, source_hash, project_id)
    (project_root / "work" / "decisions.md").write_text(
        "# Translation decisions\n\n"
        f"- Authority source: `source/{source.name}` (single supplied source; pending ingestion validation).\n"
        "- Pilot: Chapter 1.\n"
        "- Register: mainland academic Chinese.\n"
        "- Term display: Chinese plus source form at first occurrence.\n"
        "- Layout profile: pending user-provided Chinese reference book.\n",
        encoding="utf-8",
    )
    return {
        "project_root": str(project_root.resolve()),
        "project_id": project_id,
        "source": str(copied_source.resolve()),
        "sha256": source_hash,
        "warnings": report.get("warnings", []),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize an immutable-source monograph translation project.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--project-root", required=True, type=Path)
    args = parser.parse_args()
    if not args.source.is_file():
        parser.error(f"source file does not exist: {args.source}")
    if args.project_root.exists():
        parser.error(f"project root already exists: {args.project_root}")
    result = initialize(args.source, args.project_root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
