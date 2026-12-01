from __future__ import annotations

import hashlib
import json
import mimetypes
import posixpath
import re
import zipfile
from collections import Counter
from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

from lxml import etree, html
from PIL import Image


IMAGE_TAGS = {"img", "image", "source"}
CONTENT_ROLES = {"figure", "photo", "map", "chart", "diagram", "facsimile"}
MARKETING_STEMS = {
    "backad",
    "backcover",
    "cover",
    "cvi",
    "logo",
    "next-reads",
    "title",
    "titlepage",
    "tp",
}


def local_name(element) -> str:
    return str(element.tag).split("}")[-1].lower()


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_href(current_name: str, href: str) -> str:
    href = unquote((href or "").split("#", 1)[0])
    return posixpath.normpath(posixpath.join(posixpath.dirname(current_name), href))


def decode_xhtml(data: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "cp1252"):
        try:
            text = data.decode(encoding)
            return re.sub(r"^\s*<\?xml[^>]*\?>", "", text, count=1, flags=re.I)
        except UnicodeDecodeError:
            continue
    text = data.decode("utf-8", errors="replace")
    return re.sub(r"^\s*<\?xml[^>]*\?>", "", text, count=1, flags=re.I)


def package_data(zf: zipfile.ZipFile) -> tuple[str, list[dict], list[str]]:
    container = etree.fromstring(zf.read("META-INF/container.xml"))
    opf_name = container.xpath("//*[local-name()='rootfile']/@full-path")[0]
    opf = etree.fromstring(zf.read(opf_name))
    manifest: list[dict] = []
    by_id: dict[str, dict] = {}
    for item in opf.xpath("//*[local-name()='manifest']/*[local-name()='item']"):
        href = item.get("href") or ""
        row = {
            "id": item.get("id"),
            "href": href,
            "path": resolve_href(opf_name, href),
            "media_type": item.get("media-type") or mimetypes.guess_type(href)[0] or "application/octet-stream",
            "properties": (item.get("properties") or "").split(),
        }
        manifest.append(row)
        if row["id"]:
            by_id[str(row["id"])] = row
    spine = []
    for itemref in opf.xpath("//*[local-name()='spine']/*[local-name()='itemref']"):
        item = by_id.get(itemref.get("idref") or "")
        if item:
            spine.append(str(item["path"]))
    return opf_name, manifest, spine


def image_dimensions(data: bytes, media_type: str) -> tuple[int | None, int | None]:
    if media_type == "image/svg+xml":
        root = etree.fromstring(data)
        view_box = (root.get("viewBox") or "").replace(",", " ").split()
        if len(view_box) == 4:
            try:
                return round(float(view_box[2])), round(float(view_box[3]))
            except ValueError:
                pass
        def number(value):
            match = re.search(r"[0-9.]+", value or "")
            return round(float(match.group())) if match else None
        return number(root.get("width")), number(root.get("height"))
    try:
        with Image.open(BytesIO(data)) as image:
            return image.width, image.height
    except Exception:
        return None, None


def classify_asset(path: str, properties: list[str], references: list[dict], width: int | None, height: int | None) -> tuple[str, str]:
    name = PurePosixPath(path).name.lower()
    stem = PurePosixPath(path).stem.lower()
    joined = " ".join([path, stem, *properties]).lower()
    if "cover-image" in properties or "cover" in joined or stem in MARKETING_STEMS:
        return "cover", "exclude:source-cover-or-back-cover"
    if "logo" in joined or "trademark" in joined:
        return "logo", "exclude:publisher-logo-or-trademark"
    if "backad" in joined or "next-read" in joined or any("bob" in r.get("document", "").lower() for r in references):
        return "advertisement", "exclude:publisher-advertising"
    if path.lower().startswith(("mathjax/", "oebps/mathjax/")):
        return "support", "exclude:unreferenced-renderer-support-asset"
    if width is not None and height is not None and width <= 32 and height <= 32:
        return "inline_glyph", "restore_as-unicode-or-target-text"
    context = " ".join(str(r.get("context", "")) for r in references).lower()
    if "illustration" in context or re.search(r"\bphoto(graph)?\b", context):
        return "photo", "include:content-photo"
    if re.search(r"\b(figure|fig\.|chart|map|diagram)\s*\d", context):
        return "figure", "include:content-figure"
    if references:
        return "decorative", "exclude:decorative-or-title-art"
    return "unreferenced", "exclude:unreferenced-resource"


def element_href(element) -> str | None:
    value = (
        element.get("src")
        or element.get("href")
        or element.get("{http://www.w3.org/1999/xlink}href")
        or element.get("srcset")
    )
    if not value:
        return None
    return value.split(",", 1)[0].strip().split()[0]


def figure_context(element) -> tuple[object, str, str]:
    container = element
    while container is not None and local_name(container) not in {"figure", "p", "div", "section"}:
        container = container.getparent()
    if container is None:
        container = element
    caption = container.xpath(".//*[local-name()='figcaption']")
    caption_text = clean_text(caption[0].text_content()) if caption else ""
    return container, clean_text(container.text_content()), caption_text


def build_manifest(epub: Path, *, extract_root: Path | None = None) -> list[dict]:
    with zipfile.ZipFile(epub) as zf:
        _, manifest, spine = package_data(zf)
        spine_index = {name: index for index, name in enumerate(spine)}
        references: dict[str, list[dict]] = {}
        for document in spine:
            if not document.lower().endswith((".xhtml", ".html", ".htm")):
                continue
            root = html.fromstring(decode_xhtml(zf.read(document)))
            for node_index, element in enumerate(root.xpath("//*[local-name()='img' or local-name()='image' or local-name()='source']"), start=1):
                href = element_href(element)
                if not href:
                    continue
                container, context, caption = figure_context(element)
                path = resolve_href(document, href)
                references.setdefault(path, []).append({
                    "document": document,
                    "spine_index": spine_index[document],
                    "node_index": node_index,
                    "container_tag": local_name(container),
                    "container_id": container.get("id"),
                    "alt_source": element.get("alt") or "",
                    "context": context,
                    "caption_source": caption,
                })
            for node_index, element in enumerate(root.xpath("//*[@style]"), start=1):
                for href in re.findall(r"url\(['\"]?([^)'\"]+)", element.get("style") or "", re.I):
                    path = resolve_href(document, href)
                    references.setdefault(path, []).append({
                        "document": document,
                        "spine_index": spine_index[document],
                        "node_index": node_index,
                        "container_tag": local_name(element),
                        "container_id": element.get("id"),
                        "alt_source": "",
                        "context": clean_text(element.text_content()),
                        "caption_source": "",
                    })

        rows = []
        image_items = [item for item in manifest if str(item["media_type"]).startswith("image/")]
        for sequence, item in enumerate(image_items, start=1):
            path = str(item["path"])
            data = zf.read(path)
            width, height = image_dimensions(data, str(item["media_type"]))
            refs = sorted(references.get(path, []), key=lambda r: (r["spine_index"], r["node_index"]))
            role, disposition = classify_asset(path, list(item["properties"]), refs, width, height)
            asset_id = f"asset-{sequence:04d}-{sha256_bytes(data)[:10]}"
            extracted = None
            if extract_root is not None:
                extracted_path = extract_root / "source" / PurePosixPath(path)
                extracted_path.parent.mkdir(parents=True, exist_ok=True)
                extracted_path.write_bytes(data)
                extracted = str(extracted_path)
            rows.append({
                "asset_id": asset_id,
                "source_path": path,
                "media_type": item["media_type"],
                "properties": item["properties"],
                "sha256": sha256_bytes(data),
                "bytes": len(data),
                "width_px": width,
                "height_px": height,
                "role": role,
                "disposition": disposition,
                "references": refs,
                "caption_target": "",
                "alt_target": "",
                "derivative_path": None,
                "extracted_path": extracted,
                "qa_status": "pending" if disposition.startswith("include:") else "not_applicable",
            })
        return rows


def write_jsonl(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def summary(rows: list[dict]) -> dict:
    return {
        "assets": len(rows),
        "references": sum(len(row["references"]) for row in rows),
        "roles": dict(Counter(row["role"] for row in rows)),
        "dispositions": dict(Counter(row["disposition"] for row in rows)),
        "included": sum(row["disposition"].startswith("include:") for row in rows),
        "unresolved": [row["asset_id"] for row in rows if not row.get("disposition")],
    }
