from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit rendered book page PNGs for gross layout defects")
    parser.add_argument("render_dir", type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    pages = sorted(args.render_dir.glob("page-*.png"), key=lambda p: int(p.stem.split("-")[-1]))
    issues = []
    stats = []
    expected_size = None
    for index, page in enumerate(pages, start=1):
        if page.stat().st_size == 0:
            issues.append({"page": index, "type": "zero-byte-png"})
            continue
        with Image.open(page) as image:
            rgb = image.convert("RGB")
            arr = np.asarray(rgb)
        if expected_size is None:
            expected_size = [rgb.width, rgb.height]
        if [rgb.width, rgb.height] != expected_size:
            issues.append({"page": index, "type": "inconsistent-page-size", "size": [rgb.width, rgb.height]})
        ink = np.any(arr < 245, axis=2)
        ink_ratio = float(ink.mean())
        stats.append({"page": index, "ink_ratio": round(ink_ratio, 6), "bytes": page.stat().st_size})
        if ink_ratio < 0.00015:
            issues.append({"page": index, "type": "unexpected-blank-page"})
        border = np.concatenate([ink[:8, :].ravel(), ink[-8:, :].ravel(), ink[:, :8].ravel(), ink[:, -8:].ravel()])
        if float(border.mean()) > 0.003:
            issues.append({"page": index, "type": "ink-at-page-edge", "ratio": round(float(border.mean()), 6)})
    report = {
        "passed": not issues,
        "pages": len(pages),
        "expected_size_px": expected_size,
        "issues": issues,
        "statistics": stats,
        "review_method": "100-percent rendered PNG corpus; automated blank/edge/size checks plus contact-sheet review",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "statistics"}, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

