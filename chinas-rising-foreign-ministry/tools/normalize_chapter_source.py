from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


LINE_HYPHEN = re.compile(r"\b([A-Za-z]{2,})-\s+([a-z]{2,})\b")
NUMERIC_TOKEN = re.compile(r"\b[0-9IOl]*\d[0-9IOl]*\b")
NOTE_MARKER_JOIN = re.compile(r"(?<=\D)(\d{1,2})(?=[A-Za-z“])")

KEEP_HYPHEN: dict[tuple[str, str], str] = {
    ("self", "perceived"): "self-perceived",
    ("so", "called"): "so-called",
    ("lower", "level"): "lower-level",
    ("practice", "sensitive"): "practice-sensitive",
    ("in", "depth"): "in-depth",
    ("eighty", "four"): "eighty-four",
    ("rule", "and"): "rule- and",
    ("psychology", "or"): "psychology- or",
}

LITERAL_REPAIRS = {
    "state state/governmental authority": "state/governmental authority",
    "notion offields": "notion of fields",
    "notion offield": "notion of field",
    " offield": " of field",
    " ofthe": " of the",
    " ofa ": " of a ",
    "ofits leaders": "of its leaders",
    "I990s": "1990s",
    "ofstrident nationalism": "of strident nationalism",
    "typical ofa ": "typical of a ",
    "product ofobedience": "product of obedience",
    "stakes ofthe game": "stakes of the game",
    "non- Chinese": "non-Chinese",
    "RMB $60 billion": "RMB 60 billion",
    "RMB $30 billion": "RMB 30 billion",
    "in anyway being": "in any way being",
    "objectively‘regulated’": "objectively ‘regulated’",
    "‘regular’without": "‘regular’ without",
    "State Coun- cil5": "State Council 5",
    "Bourdieu’sfield": "Bourdieu’s field",
    "andinstitutions": "and institutions",
    "mean– ingful": "meaningful",
    "I990b": "1990b",
    "p. II": "p. 11",
    "agents’lived": "agents’ lived",
    "agents’practices": "agents’ practices",
    "track-I.5": "track-1.5",
    "termsforeign policy": "terms foreign policy",
    "takeforeign policy": "take foreign policy",
    "Adler- Nissen": "Adler-Nissen",
    "scholars’preoccupation": "scholars’ preoccupation",
    "virtual/ phone": "virtual/phone",
    "19711": "1971 1",
    "State Council 5(": "State Council 5 (",
}

CONTINUATIONS = [
    ("ch01-s0008", "ch01-s0010"),
    ("ch01-s0013", "ch01-s0015"),
    ("ch01-s0019", "ch01-s0020"),
    ("ch01-s0029", "ch01-s0031"),
    ("ch01-s0035", "ch01-s0036"),
    ("ch01-s0040", "ch01-s0042"),
    ("ch01-s0045", "ch01-s0046"),
    ("ch01-s0050", "ch01-s0052"),
    ("ch01-s0054", "ch01-s0055"),
    ("ch01-s0057", "ch01-s0059"),
    ("ch01-s0063", "ch01-s0064"),
    ("ch01-s0070", "ch01-s0072"),
    ("ch01-s0075", "ch01-s0076"),
    ("ch01-s0080", "ch01-s0082"),
    ("ch01-s0086", "ch01-s0087"),
    ("ch01-s0089", "ch01-s0091"),
    ("ch01-s0094", "ch01-s0095"),
    ("ch01-s0100", "ch01-s0102"),
    ("ch01-s0111", "ch01-s0112"),
    ("ch01-s0115", "ch01-s0117"),
    ("ch01-s0119", "ch01-s0120"),
    ("ch01-n0002", "ch01-n0003"),
]

WORD_SPLITS = {
    ("ch01-s0008", "ch01-s0010"): ("pac-", "ifism", "pacifism"),
    ("ch01-s0019", "ch01-s0020"): ("high-", "quality", "high-quality"),
    ("ch01-s0050", "ch01-s0052"): ("dou-", "bled", "doubled"),
    ("ch01-s0057", "ch01-s0059"): ("con-", "clude", "conclude"),
    ("ch01-s0086", "ch01-s0087"): ("simultane-", "ously", "simultaneously"),
    ("ch01-s0094", "ch01-s0095"): ("prefer-", "ences", "preferences"),
}


def normalize(text: str) -> tuple[str, list[dict[str, str]]]:
    changes: list[dict[str, str]] = []

    def join_hyphen(match: re.Match[str]) -> str:
        before = match.group(0)
        key = (match.group(1).lower(), match.group(2).lower())
        replacement = KEEP_HYPHEN.get(key, match.group(1) + match.group(2))
        if match.group(1)[0].isupper() and replacement:
            replacement = replacement[0].upper() + replacement[1:]
        changes.append({"kind": "line_hyphen", "before": before, "after": replacement})
        return replacement

    normalized = LINE_HYPHEN.sub(join_hyphen, text)

    def repair_numeric(match: re.Match[str]) -> str:
        before = match.group(0)
        replacement = before.translate(str.maketrans({"I": "1", "l": "1", "O": "0"}))
        if replacement != before:
            changes.append({"kind": "numeric_glyph", "before": before, "after": replacement})
        return replacement

    normalized = NUMERIC_TOKEN.sub(repair_numeric, normalized)
    repaired = re.sub(r"\bI(?=[–-](?:I|\d))", "1", normalized)
    if repaired != normalized:
        changes.append({"kind": "numeric_glyph", "before": "I–", "after": "1–"})
        normalized = repaired

    for before, after in LITERAL_REPAIRS.items():
        if before in normalized:
            normalized = normalized.replace(before, after)
            changes.append({"kind": "literal", "before": before, "after": after})

    repaired = NOTE_MARKER_JOIN.sub(r"\1 ", normalized)
    if repaired != normalized:
        changes.append({"kind": "note_marker_spacing", "before": "joined", "after": "spaced"})
        normalized = repaired

    repaired = re.sub(r"(?<=[A-Za-z0-9])(?=[“‘])", " ", normalized)
    repaired = re.sub(r"(?<=”)(?=[A-Za-z])", " ", repaired)
    if repaired != normalized:
        changes.append({"kind": "quotation_spacing", "before": "joined", "after": "spaced"})
        normalized = repaired

    return normalized, changes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()

    rows = [
        json.loads(line)
        for line in args.segments.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report_rows: list[dict[str, object]] = []
    counts: Counter[str] = Counter()
    for row in rows:
        normalized, changes = normalize(str(row["source_text"]))
        row["normalized_text"] = normalized
        if changes:
            report_rows.append({"id": row["id"], "changes": changes})
            counts.update(change["kind"] for change in changes)
            notes = list(row.get("notes", []))
            if "conversion_noise_normalized" not in notes:
                notes.append("conversion_noise_normalized")
            row["notes"] = notes

    by_id = {row["id"]: row for row in rows}
    for previous_id, next_id in CONTINUATIONS:
        previous = by_id[previous_id]
        following = by_id[next_id]
        previous["continues_in"] = next_id
        following["continues_from"] = previous_id
        split = WORD_SPLITS.get((previous_id, next_id))
        if split:
            previous_fragment, next_fragment, joined = split
            if not previous["normalized_text"].endswith(previous_fragment):
                raise ValueError(f"unexpected previous fragment for {previous_id}: {previous_fragment}")
            if not following["normalized_text"].startswith(next_fragment):
                raise ValueError(f"unexpected following fragment for {next_id}: {next_fragment}")
            previous["normalized_text"] = previous["normalized_text"][: -len(previous_fragment)] + joined
            following["normalized_text"] = following["normalized_text"][len(next_fragment):].lstrip()

    args.output.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )
    args.report.write_text(
        json.dumps(
            {
                "segments_changed": len(report_rows),
                "change_counts": dict(counts),
                "segments": report_rows,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
