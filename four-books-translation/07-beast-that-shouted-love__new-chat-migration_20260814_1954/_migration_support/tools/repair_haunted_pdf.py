from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pdfplumber
from pypdf import PdfReader


BODY_PARTS = {
    "introduction": (16, 23, 8),
    "1": (24, 67, 138),
    "2": (68, 141, 240),
    "3": (142, 184, 140),
    "4": (185, 223, 76),
    "5": (224, 250, 46),
    "conclusion": (251, 263, 1),
}
PART_TITLES = {
    "introduction": "Introduction",
    "1": "Forging Great China",
    "2": "Mao Zedong and the Balance of Power",
    "3": "Deng Xiaoping and Seeking Truth from Facts",
    "4": "Jiang Zemin, Hu Jintao, and the Virtue of Dullness",
    "5": "Xi Jinping and the Insecurity of Power",
    "conclusion": "Conclusion",
}
NOTE_HEADINGS = {
    "Introduction": "introduction",
    "1. Forging Great China": "1",
    "2. Mao Zedong and the Balance of Power": "2",
    "3. Deng Xiaoping and Seeking Truth from Facts": "3",
    "4. Jiang Zemin, Hu Jintao, and the Virtue of Dullness": "4",
    "5. Xi Jinping and the Insecurity of Power": "5",
    "Conclusion": "conclusion",
}
CHAPTER_HEADING_PAGES = {16, 24, 68, 142, 185, 224, 251}
RUNNING_HEAD = re.compile(r"^(?:Introduction|Conclusion|Forging Great China|Mao Zedong and the Balance of Power|Deng Xiaoping and Seeking Truth from Facts|Jiang Zemin, Hu Jintao, and the Virtue of Dullness|Xi Jinping and the Insecurity of Power)$", re.I)
NOTE_RUNNING_HEAD = re.compile(r"^Notes? to Pages?\s+", re.I)
NUMBERED_NOTE = re.compile(r"^(\d{1,3})\.\s+(.*)$", re.S)
SPACE = re.compile(r"\s+")
PUBLISHER_SPLITS = {
    "a ctual": "actual", "a dept": "adept", "a ctions": "actions", "a fter": "after",
    "b attle": "battle", "b attles": "battles", "b ecause": "because", "b ehind": "behind",
    "cap i tal ist": "capitalist", "co ali tion": "coalition", "con temporary": "contemporary",
    "dif er ent": "different", "dis appeared": "disappeared", "e nemy": "enemy",
    "efective": "effective", "efectiveness": "effectiveness", "En glish": "English",
    "Eu rope": "Europe", "fi nally": "finally", "fi nancial": "financial",
    "f uture": "future", "g oing": "going", "g rand": "grand", "g reat": "great",
    "Guomin dang": "Guomindang", "H ere": "Here", "h ere": "here", "im mense": "immense",
    "im mensely": "immensely", "impor tant": "important", "in de pen dent": "independent",
    "Japa nese": "Japanese", "K orea": "Korea", "l ittle": "little", "lit er a ture": "literature",
    "m atter": "matter", "mea sure": "measure", "natu ral": "natural", "o thers": "others",
    "par tic u lar": "particular", "p eople": "people", "po liti cal": "political",
    "pos si ble": "possible", "pres ent": "present", "prob lem": "problem", "prob lems": "problems",
    "pro gress": "progress", "r eally": "really", "re sis tance": "resistance",
    "Rus sia": "Russia", "s imple": "simple", "staf": "staff", "t hese": "these",
    "G reat": "Great", "F our": "Four", "D oing": "Doing", "W hether": "Whether",
    "T here": "There", "t here": "there", "t hose": "those", "t oward": "toward",
    "T ian anmen": "Tiananmen", "U nder": "Under", "Viet nam ese": "Vietnamese",
    "w ater": "water", "w ere": "were", "w hole": "whole", "w ill": "will",
    # Verified missing-f ligatures in this edition's embedded Centaur font.
    "bufer": "buffer", "bufers": "buffers", "cofee": "coffee",
    "counterofensive": "counteroffensive", "counterofensives": "counteroffensives",
    "difer": "differ", "difered": "differed", "diference": "difference",
    "diferences": "differences", "diferent": "different", "diferently": "differently",
    "diferentiate": "differentiate", "difers": "differs", "difuse": "diffuse",
    "efect": "effect", "efects": "effects", "ofender": "offender", "ofense": "offense",
    "ofensive": "offensive", "ofer": "offer", "ofered": "offered",
    "ofering": "offering", "oferings": "offerings", "ofers": "offers",
    "ofshore": "offshore", "profered": "proffered", "scofed": "scoffed",
    "stuf": "stuff", "sufer": "suffer", "sufered": "suffered",
    "sufering": "suffering", "tarifs": "tariffs",
    # Layout-only discretionary hyphens that remained inside a source line.
    "Amer-ican": "American", "an-other": "another", "be-have": "behave",
    "busi-ness": "business", "coopera-tion": "cooperation", "declara-tion": "declaration",
    "docu-ments": "documents", "guer-rilla": "guerrilla", "im-portance": "importance",
    "inter-fere": "interfere", "Jan-uary": "January", "mis-sions": "missions",
    "moderniza-tions": "modernizations", "noti-fication": "notification",
    "Per-haps": "Perhaps", "physi-cian": "physician", "pos-sible": "possible",
    "pre-lude": "prelude", "Pre-liminary": "Preliminary", "pro-nounced": "pronounced",
    "relation-ships": "relationships", "So-viets": "Soviets", "ter-ritorial": "territorial",
    "unre-solved": "unresolved", "Viet-namese": "Vietnamese", "won-dering": "wondering",
    "illinformed": "ill-informed",
    "entities of against": "entities off against",
    "came to see him of when": "came to see him off when",
    "set of full-scale": "set off full-scale",
    "war efort": "war effort",
    "shutting of the": "shutting off the",
    "it afected": "it affected",
    "bluf": "bluff", "started of with": "started off with",
    "joint efort": "joint effort", "war efort": "war effort",
    "peeling them of": "peeling them off", "could aford": "could afford",
    "foreign afairs": "foreign affairs",
}

# This PDF uses several custom glyphs for ordinary punctuation.  Keep the
# exact glyph stream in source_text, but expose standard Unicode punctuation
# in normalized_text so that translation and quotation matching are reliable.
ENCODED_PUNCTUATION = str.maketrans({
    "※": "“",
    "§": "”",
    "〞": "—",
    "＊": "’",
    "每": "–",
})


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_text(text: str) -> tuple[str, list[str]]:
    original = text
    text = text.replace("\u00ad", "").replace("\u00a0", " ")
    text = text.translate(ENCODED_PUNCTUATION)
    text = re.sub(r"(?<=\w)-\s+([a-z])", r"-\1", text)
    for source, target in PUBLISHER_SPLITS.items():
        text = re.sub(r"(?<![A-Za-z])" + re.escape(source) + r"(?![A-Za-z])", target, text)
        if source[:1].islower():
            text = re.sub(
                r"(?<![A-Za-z])" + re.escape(source.capitalize()) + r"(?![A-Za-z])",
                target.capitalize(),
                text,
            )
    # Decorative drop capitals are separate text objects in the PDF.
    text = re.sub(r"^(F) or\b", r"\1or", text)
    text = re.sub(r"^(M) ao\b", r"\1ao", text)
    text = re.sub(r"^(T) he\b", r"\1he", text)
    text = re.sub(r"^(T) o\b", r"\1o", text)
    text = re.sub(r"^(I) n\b", r"\1n", text)
    text = re.sub(r"^(N) one\b", r"\1one", text)
    text = SPACE.sub(" ", text).strip()
    repairs = []
    if text != original:
        repairs.append("normalized-layout-hyphenation-and-publisher-word-splits")
    return text, repairs


def page_lines(page) -> list[dict]:
    result = []
    for line in page.extract_text_lines(layout=False, strip=True, return_chars=True):
        chars = line.get("chars", [])
        if not chars:
            continue
        result.append({
            "text": line["text"].strip(),
            "x0": float(line["x0"]),
            "x1": float(line["x1"]),
            "top": float(line["top"]),
            "bottom": float(line["bottom"]),
            "sizes": sorted({round(float(char.get("size", 0)), 3) for char in chars}),
            "chars": chars,
        })
    return result


def body_part(page_number: int) -> str | None:
    for part, (start, end, _) in BODY_PARTS.items():
        if start <= page_number <= end:
            return part
    return None


def strip_body_furniture(lines: list[dict], page_number: int) -> list[dict]:
    kept = []
    for line in lines:
        text = line["text"]
        top = line["top"]
        if top < 58 and RUNNING_HEAD.fullmatch(text):
            continue
        if top > 515 and re.fullmatch(r"\d+", text):
            continue
        if page_number in CHAPTER_HEADING_PAGES and top < 190:
            continue
        kept.append(line)
    return kept


def ordered_page_lines(page, expected: int = 1, limit: int = 0) -> tuple[list[dict], list[int], int]:
    words = page.extract_words(
        use_text_flow=True,
        keep_blank_chars=False,
        extra_attrs=["fontname", "size"],
    )
    # Remove running heads and folios before following the PDF's content
    # stream.  Filtering them later can leave a head embedded in a body line
    # because italic and roman glyphs use different baselines in this file.
    words = [word for word in words if 58 <= float(word["top"]) <= 515]
    logical_lines: list[list[dict]] = []
    current: list[dict] = []
    for word in words:
        if current and (
            float(word["x0"]) + 1 < float(current[-1]["x0"])
            or abs(float(word["top"]) - float(current[-1]["top"])) > 10
        ):
            logical_lines.append(current)
            current = []
        current.append(word)
    if current:
        logical_lines.append(current)
    lines = []
    markers: list[int] = []
    for line_words in logical_lines:
        tokens = []
        previous_word = None
        for word in line_words:
            token = str(word["text"])
            if token.isdigit() and float(word.get("size", 0)) < 8.6 and int(token) == expected <= limit:
                token = f"[[LOCALFN{expected:03d}]]"
                markers.append(expected)
                expected += 1
            # The publisher split many words into adjacent PDF text objects
            # (real + ity, Amer + i + ca, geopo + liti + cal).  Those objects
            # have virtually no visual gap.  Genuine word spaces are wider.
            if previous_word is not None and float(word["x0"]) - float(previous_word["x1"]) < 1.15:
                tokens[-1] += token
            else:
                tokens.append(token)
            previous_word = word
        text = " ".join(tokens).strip()
        if not text:
            continue
        lines.append({
            "text": text,
            "x0": min(float(item["x0"]) for item in line_words),
            "x1": max(float(item["x1"]) for item in line_words),
            "top": min(float(item["top"]) for item in line_words),
            "bottom": max(float(item["bottom"]) for item in line_words),
            "sizes": sorted({round(float(item.get("size", 0)), 3) for item in line_words}),
        })
    return lines, markers, expected


def line_text_and_markers(line: dict, expected: int, limit: int) -> tuple[str, list[int], int]:
    if "chars" not in line:
        return line["text"], [], expected
    chars = line["chars"]
    markers: list[int] = []
    source_line = line["text"]
    char_to_text: list[int] = []
    text_cursor = 0
    for char in chars:
        value = str(char.get("text", ""))
        found = source_line.find(value, text_cursor)
        if found < 0:
            found = text_cursor
        char_to_text.append(found)
        text_cursor = found + len(value)
    replacements: list[tuple[int, int, str]] = []
    index = 0
    while index < len(chars):
        char = chars[index]
        if str(char.get("text", "")).isdigit() and float(char.get("size", 0)) < 8.6:
            cursor = index
            digits = []
            while cursor < len(chars) and str(chars[cursor].get("text", "")).isdigit() and float(chars[cursor].get("size", 0)) < 8.6:
                digits.append(str(chars[cursor]["text"]))
                cursor += 1
            number = int("".join(digits))
            if expected <= limit and number == expected:
                start = char_to_text[index]
                end = char_to_text[cursor - 1] + len(str(chars[cursor - 1].get("text", "")))
                replacements.append((start, end, f"[[LOCALFN{number:03d}]]"))
                markers.append(number)
                expected += 1
            index = cursor
            continue
        index += 1
    for start, end, replacement in reversed(replacements):
        source_line = source_line[:start] + replacement + source_line[end:]
    return source_line.strip(), markers, expected


def paragraphize(lines: list[dict], expected: int, limit: int) -> tuple[list[dict], list[int], int]:
    parsed = []
    all_markers: list[int] = []
    for line in lines:
        text, markers, expected = line_text_and_markers(line, expected, limit)
        if not text:
            continue
        parsed.append({**line, "text": text})
        all_markers.extend(markers)
    paragraphs: list[dict] = []
    current: list[dict] = []
    prior = None
    drop_cap_active = False
    for line in parsed:
        starts_paragraph = line["x0"] >= 59.5 and prior is not None
        is_block_quote = max(line["sizes"]) <= 10.6 and line["x0"] >= 60
        prior_is_block_quote = prior is not None and max(prior["sizes"]) <= 10.6 and prior["x0"] >= 60
        gap = line["top"] - prior["bottom"] if prior else 0
        if current and (
            starts_paragraph
            and not (is_block_quote and prior_is_block_quote)
            and not drop_cap_active
            or gap > 8
        ):
            paragraphs.append(join_paragraph(current))
            current = []
            drop_cap_active = False
        current.append(line)
        if any(size > 20 for size in line["sizes"]):
            drop_cap_active = True
        elif drop_cap_active and line["x0"] < 55:
            drop_cap_active = False
        prior = line
    if current:
        paragraphs.append(join_paragraph(current))
    return paragraphs, all_markers, expected


def join_paragraph(lines: list[dict]) -> dict:
    pieces = []
    for line in lines:
        text = line["text"]
        if pieces and pieces[-1].endswith("-") and text[:1].islower():
            pieces[-1] = pieces[-1][:-1] + text
        else:
            pieces.append(text)
    source_text = " ".join(pieces)
    normalized, repairs = normalize_text(source_text)
    return {
        "source_text": source_text,
        "normalized_text": normalized,
        "repairs": repairs,
        "top": lines[0]["top"],
        "bottom": lines[-1]["bottom"],
        "quote": max(lines[0]["sizes"]) <= 10.6 and lines[0]["x0"] >= 60,
        "heading": bool(lines) and all(
            all(11.9 <= size <= 12.1 for size in line["sizes"])
            for line in lines
        ) and len(normalized.split()) <= 16,
    }


def merge_across_pages(rows: list[dict]) -> list[dict]:
    output: list[dict] = []
    for row in rows:
        if output and row["chapter"] == output[-1]["chapter"] and row["kind"] != "heading" and output[-1]["kind"] != "heading":
            previous = output[-1]
            previous_text = previous["normalized_text"]
            continuation = not re.search(r"[.!?\u2026\]\)](?:\[\[LOCALFN\d{3}\]\])?$", previous_text)
            if continuation and previous["source_locator"]["page_end"] + 1 == row["source_locator"]["page_start"]:
                previous["source_text"] += " " + row["source_text"]
                combined, repairs = normalize_text(previous["normalized_text"] + " " + row["normalized_text"])
                previous["normalized_text"] = combined
                previous["source_locator"]["page_end"] = row["source_locator"]["page_end"]
                previous["notes"].append(f"merged-across-page:{row['source_locator']['page_start']}")
                previous["notes"].extend(item for item in repairs if item not in previous["notes"])
                continue
        output.append(row)
    counters: Counter[str] = Counter()
    for row in output:
        if row["kind"] != "heading":
            counters[row["chapter"]] += 1
            row["id"] = f"{row['chapter']}-s{counters[row['chapter']]:04d}"
    for part in BODY_PARTS:
        count = 0
        for row in output:
            if row["chapter"] == part and row["kind"] not in {"heading"}:
                count += 1
                row["id"] = f"{part}-s{count:04d}"
    return output


def merge_page_fragments(rows: list[dict]) -> list[dict]:
    output: list[dict] = []
    for row in rows:
        if output and row["chapter"] == output[-1]["chapter"] and row["kind"] != "heading" and output[-1]["kind"] != "heading":
            previous = output[-1]
            prior_text = previous["normalized_text"]
            page_same = previous["source_locator"]["page_end"] == row["source_locator"]["page_start"]
            likely_fragment = (
                not re.search(r"[.!?\u2026\]\)](?:\[\[LOCALFN\d{3}\]\])?$", prior_text)
                or len(prior_text.split()) <= 5
            )
            if page_same and likely_fragment:
                joiner = ""
                if not prior_text.endswith("-"):
                    joiner = " "
                previous["source_text"] += joiner + row["source_text"]
                combined, repairs = normalize_text(previous["normalized_text"] + joiner + row["normalized_text"])
                previous["normalized_text"] = combined
                previous["notes"].append(f"merged-layout-fragment:{row['source_locator'].get('block')}")
                previous["notes"].extend(item for item in repairs if item not in previous["notes"])
                continue
        output.append(row)
    return output


def extract_body(pdf, source_name: str) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    marker_report = {}
    for part, (start, end, limit) in BODY_PARTS.items():
        title_id = f"{part}-s0000"
        rows.append({
            "id": title_id,
            "chapter": part,
            "kind": "heading",
            "source_locator": {"file": source_name, "page_start": start, "page_end": start},
            "source_text": PART_TITLES[part],
            "normalized_text": PART_TITLES[part],
            "target_text": "",
            "status": "untranslated",
            "term_refs": [],
            "notes": ["reconstructed-from-PDF-chapter-opening"],
        })
        local_rows: list[dict] = []
        expected = 1
        found: list[int] = []
        for page_number in range(start, end + 1):
            lines, page_markers, expected = ordered_page_lines(pdf.pages[page_number - 1], expected, limit)
            lines = strip_body_furniture(lines, page_number)
            paragraphs, _, _ = paragraphize(lines, 1, 0)
            found.extend(page_markers)
            for block, paragraph in enumerate(paragraphs, start=1):
                local_rows.append({
                    "id": "pending",
                    "chapter": part,
                    "kind": "heading" if paragraph["heading"] else ("quotation" if paragraph["quote"] else "paragraph"),
                    "source_locator": {"file": source_name, "page_start": page_number, "page_end": page_number, "block": block},
                    "source_text": paragraph["source_text"],
                    "normalized_text": paragraph["normalized_text"],
                    "target_text": "",
                    "status": "untranslated",
                    "term_refs": [],
                    "notes": paragraph["repairs"],
                    "local_note_refs": re.findall(r"\[\[LOCALFN(\d{3})\]\]", paragraph["normalized_text"]),
                })
        local_rows = merge_across_pages(merge_page_fragments(local_rows))
        heading_number = 0
        segment_number = 0
        for row in local_rows:
            if row["kind"] == "heading":
                heading_number += 1
                row["id"] = f"{part}-h{heading_number:03d}"
            else:
                segment_number += 1
                row["id"] = f"{part}-s{segment_number:04d}"
        rows.extend(local_rows)
        marker_report[part] = {
            "expected_count": limit,
            "found_count": len(found),
            "sequence_matches": found == list(range(1, limit + 1)),
            "first": found[:5],
            "last": found[-5:],
        }
    return rows, marker_report


def notes_text(pdf) -> str:
    lines: list[str] = []
    for page_number in range(264, 308):
        # Follow the PDF content stream here.  Italic book titles are drawn
        # on a shifted baseline; geometric line extraction consequently
        # moves them behind the parenthetical publication data.
        ordered, _, _ = ordered_page_lines(pdf.pages[page_number - 1])
        for line in ordered:
            text = line["text"]
            if line["top"] < 58 and (NOTE_RUNNING_HEAD.match(text) or text == "NOTES"):
                continue
            if line["top"] > 515 and re.fullmatch(r"\d+", text):
                continue
            if page_number == 264 and line["top"] < 440:
                continue
            lines.append(text)
    normalized, _ = normalize_text(" ".join(lines))
    return normalized


def split_notes(text: str) -> tuple[dict[str, list[str]], dict]:
    positions = []
    cursor = 0
    for title, part in NOTE_HEADINGS.items():
        match = re.search(r"(?<!\w)" + re.escape(title) + r"\s+(?=1\.\s)", text[cursor:], re.I)
        if not match:
            raise ValueError(f"Missing notes heading: {title}")
        absolute_start = cursor + match.start()
        absolute_end = cursor + match.end()
        positions.append((absolute_start, absolute_end, part, title))
        cursor = absolute_end
    result: dict[str, list[str]] = {}
    report = {}
    for index, (start, heading_end, part, title) in enumerate(positions):
        end = positions[index + 1][0] if index + 1 < len(positions) else len(text)
        section = text[heading_end:end].strip()
        matches = list(re.finditer(r"(?<![\w:])([1-9]\d{0,2})\.\s+", section))
        expected_count = BODY_PARTS[part][2]
        selected: list[tuple[int, re.Match]] = []
        expected = 1
        for match in matches:
            number = int(match.group(1))
            if number == expected:
                selected.append((number, match))
                expected += 1
                if expected > expected_count:
                    break
        notes = []
        for note_index, (number, match) in enumerate(selected):
            note_end = selected[note_index + 1][1].start() if note_index + 1 < len(selected) else len(section)
            value = section[match.end():note_end].strip()
            notes.append(value)
        result[part] = notes
        report[part] = {
            "heading": title,
            "expected_count": expected_count,
            "found_count": len(notes),
            "sequence_matches": len(notes) == expected_count,
        }
    return result, report


def add_global_notes(rows: list[dict], note_sections: dict[str, list[str]], source_name: str) -> tuple[list[dict], dict]:
    offsets = {}
    next_number = 1
    for part in BODY_PARTS:
        offsets[part] = next_number - 1
        next_number += BODY_PARTS[part][2]
    reference_numbers = []
    for row in rows:
        part = row["chapter"]
        if part not in offsets:
            continue
        def replacement(match):
            global_number = offsets[part] + int(match.group(1))
            reference_numbers.append(global_number)
            return f"[[FN{global_number:04d}]]"
        row["normalized_text"] = re.sub(r"\[\[LOCALFN(\d{3})\]\]", replacement, row["normalized_text"])
        row.pop("local_note_refs", None)
    note_rows = []
    for part in BODY_PARTS:
        for local_number, note in enumerate(note_sections[part], start=1):
            global_number = offsets[part] + local_number
            note_rows.append({
                "id": f"fn-{global_number:04d}",
                "chapter": part,
                "kind": "endnote",
                "source_locator": {"file": source_name, "section": PART_TITLES[part], "local_note": local_number, "pages": "264-307"},
                "source_text": note,
                "normalized_text": note,
                "target_text": "",
                "status": "untranslated",
                "term_refs": [],
                "notes": [f"global_footnote_number:{global_number}", f"source_local_note:{part}:{local_number}"],
            })
    return rows + note_rows, {
        "global_count": len(note_rows),
        "reference_count": len(reference_numbers),
        "reference_sequence_matches": reference_numbers == list(range(1, len(note_rows) + 1)),
        "note_ids_continuous": [int(row["id"].split("-")[-1]) for row in note_rows] == list(range(1, len(note_rows) + 1)),
        "offsets": offsets,
    }


def extract_other_parts(pdf, source_name: str) -> list[dict]:
    result = []
    for chapter, title, start, end in (
        ("bibliography", "Further Reading", 308, 311),
        ("acknowledgements", "Acknowledgments", 312, 317),
    ):
        result.append({
            "id": f"{chapter}-s0000", "chapter": chapter, "kind": "heading",
            "source_locator": {"file": source_name, "page_start": start, "page_end": start},
            "source_text": title, "normalized_text": title, "target_text": "",
            "status": "untranslated", "term_refs": [], "notes": ["reconstructed-heading"],
        })
        local_rows = []
        for page_number in range(start, end + 1):
            lines = []
            ordered, _, _ = ordered_page_lines(pdf.pages[page_number - 1])
            for line in ordered:
                if line["top"] < 58:
                    continue
                if line["top"] > 515 and re.fullmatch(r"\d+", line["text"]):
                    continue
                if page_number == start and line["top"] < 250:
                    continue
                lines.append(line)
            paragraphs, _, _ = paragraphize(lines, 1, 0)
            for block, paragraph in enumerate(paragraphs, start=1):
                local_rows.append({
                    "id": "pending", "chapter": chapter,
                    "kind": "bibliography" if chapter == "bibliography" else "paragraph",
                    "source_locator": {"file": source_name, "page_start": page_number, "page_end": page_number, "block": block},
                    "source_text": paragraph["source_text"], "normalized_text": paragraph["normalized_text"],
                    "target_text": paragraph["source_text"] if chapter == "bibliography" else "",
                    "status": "retain_source" if chapter == "bibliography" else "untranslated",
                    "term_refs": [], "notes": paragraph["repairs"],
                })
        local_rows = merge_across_pages(local_rows)
        for number, row in enumerate(local_rows, start=1):
            row["id"] = f"{chapter}-s{number:04d}"
        result.extend(local_rows)
    return result


def render_map_assets(source: Path, assets: Path) -> list[dict]:
    import pypdfium2 as pdfium
    assets.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(source)
    media = []
    for asset_id, pages, label in (
        ("map-1949", [9, 10], "China in 1949"),
        ("map-2017", [11, 12], "China in 2017"),
    ):
        output_files = []
        for page_number in pages:
            image = document[page_number - 1].render(scale=3).to_pil()
            output = assets / f"{asset_id}-page-{page_number}.png"
            image.save(output)
            output_files.append(output.name)
        media.append({
            "asset_id": asset_id,
            "source_pages": pages,
            "source_caption": label,
            "files": output_files,
            "disposition": "include:front-matter-cross-page-map",
            "qa_status": "source-rendered-pending-localization",
        })
    return media


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Repair Haunted by Chaos PDF extraction without changing the source or raw segments.")
    parser.add_argument("source", type=Path)
    parser.add_argument("raw_segments", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--media-manifest", required=True, type=Path)
    parser.add_argument("--assets", required=True, type=Path)
    args = parser.parse_args()
    with pdfplumber.open(args.source) as pdf:
        body_rows, marker_report = extract_body(pdf, args.source.name)
        note_sections, note_report = split_notes(notes_text(pdf))
        other_rows = extract_other_parts(pdf, args.source.name)
    rows, global_report = add_global_notes(body_rows, note_sections, args.source.name)
    rows.extend(other_rows)
    media = render_map_assets(args.source, args.assets)
    write_jsonl(args.output, rows)
    args.media_manifest.parent.mkdir(parents=True, exist_ok=True)
    args.media_manifest.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in media), encoding="utf-8")
    report = {
        "source": str(args.source),
        "source_sha256": sha256(args.source),
        "source_pages": len(PdfReader(args.source).pages),
        "raw_segments_preserved": str(args.raw_segments),
        "repaired_segments": len(rows),
        "body_rows": sum(1 for row in rows if row["kind"] not in {"endnote", "bibliography"}),
        "note_markers": marker_report,
        "note_sections": note_report,
        "global_notes": global_report,
        "media": media,
        "excluded_source_pages": {"blank": [13, 15], "half_title": [14], "source_index_rebuilt": [318, 335]},
        "normalization_policy": "layout-derived hyphenation and enumerated publisher word splits only; source_text retained",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    failures = []
    failures.extend(part for part, item in marker_report.items() if not item["sequence_matches"])
    failures.extend(part for part, item in note_report.items() if not item["sequence_matches"])
    if not all((global_report["reference_sequence_matches"], global_report["note_ids_continuous"])):
        failures.append("global-notes")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if failures:
        raise SystemExit("Repair validation failed: " + ", ".join(failures))


if __name__ == "__main__":
    main()
