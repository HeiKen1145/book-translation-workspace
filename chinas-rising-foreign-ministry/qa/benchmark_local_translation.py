from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path


PROJECT = Path(r"F:\codex_book_work")
SERVER = PROJECT / "work/local-runtime/llama-vulkan/llama-server.exe"
MODEL = (
    PROJECT
    / "work/local-model-cache/qwen2.5-14b-instruct-q4_k_m/"
    "qwen2.5-14b-instruct-q4_k_m-00001-of-00003.gguf"
)
INPUT = PROJECT / "work/parts/chapter-1.jsonl"
OUTPUT = PROJECT / "qa/local-translation-benchmark.json"
STDOUT_LOG = PROJECT / "qa/local-translation-benchmark-server.log"
STDERR_LOG = PROJECT / "qa/local-translation-benchmark-server.err.log"
PORT = 8088

GLOSSARY = """固定术语：
China's Rising Foreign Ministry＝《崛起中的中国外交部》；Ministry of Foreign Affairs (MOFA)＝中国外交部；
assertiveness＝强势性；assertive diplomacy＝强势外交；practice turn＝实践转向；
practice theory＝实践理论；practice＝实践；habitus＝惯习；field（理论概念）＝场域；
capital（布迪厄概念）＝资本；doxa＝信念；actor-network theory＝行动者网络理论；
actant＝行动元；bureaucratic politics＝官僚政治；community of practice＝实践共同体；
representational role＝表征作用；identity effects＝身份效应；discursive power＝话语权。"""

SYSTEM = f"""你是一名中国大陆学术出版社的资深社会科学译者和责任编辑。
把英文原文忠实、完整地译成自然、严谨、可出版的简体中文。保持论证层次、语气、引文、年份、专名和脚注上标；
不增写说明，不省略信息，不输出分析、标题、引号或“译文：”等前后缀。遇到长句可合理拆分，但不得改变逻辑关系。
{GLOSSARY}"""

FOOTNOTE_RE = re.compile(r"[\u00b9\u00b2\u00b3\u2070\u2074-\u2079]+")
DIGIT_RE = re.compile(r"\d+(?:[.,]\d+)*")


def load_rows() -> list[dict]:
    return [json.loads(line) for line in INPUT.read_text(encoding="utf-8").splitlines() if line.strip()]


def choose_samples(rows: list[dict], count: int) -> list[dict]:
    candidates = [
        row
        for row in rows
        if row.get("status") == "approved"
        and row.get("kind") in {"paragraph", "quotation"}
        and len(row.get("source_text", "")) >= 220
        and row.get("target_text")
        and not row.get("continues_from")
    ]
    terms = ["practice", "habitus", "field", "doxa", "assertive", "Ministry", "representational"]
    selected: list[dict] = []
    for term in terms:
        match = next((r for r in candidates if term.lower() in r["source_text"].lower() and r not in selected), None)
        if match:
            selected.append(match)
    ranked = sorted(candidates, key=lambda r: len(r["source_text"]), reverse=True)
    for row in ranked:
        if row not in selected:
            selected.append(row)
        if len(selected) >= count:
            break
    return selected[:count]


def request_json(url: str, payload: dict | None = None, timeout: int = 300) -> dict:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def wait_ready(timeout: int = 180) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            request_json(f"http://127.0.0.1:{PORT}/health", timeout=3)
            return
        except (OSError, urllib.error.URLError, json.JSONDecodeError):
            time.sleep(1)
    raise TimeoutError("local model server did not become ready")


def translate(text: str) -> str:
    response = request_json(
        f"http://127.0.0.1:{PORT}/v1/chat/completions",
        {
            "model": "local-qwen2.5-14b",
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": text},
            ],
            "temperature": 0.05,
            "top_p": 0.9,
            "max_tokens": 2048,
        },
    )
    return response["choices"][0]["message"]["content"].strip()


def multiset(pattern: re.Pattern[str], text: str) -> dict[str, int]:
    return dict(Counter(pattern.findall(text)))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=10)
    args = parser.parse_args()

    rows = choose_samples(load_rows(), args.count)
    if len(rows) < args.count:
        raise RuntimeError(f"only found {len(rows)} benchmark rows")

    with STDOUT_LOG.open("w", encoding="utf-8") as stdout, STDERR_LOG.open("w", encoding="utf-8") as stderr:
        process = subprocess.Popen(
            [
                str(SERVER), "-m", str(MODEL), "-ngl", "99", "-c", "8192",
                "--host", "127.0.0.1", "--port", str(PORT), "--jinja", "--metrics",
            ],
            cwd=str(SERVER.parent),
            stdout=stdout,
            stderr=stderr,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            wait_ready()
            results = []
            for index, row in enumerate(rows, 1):
                source = row["source_text"]
                generated = translate(source)
                approved = row["target_text"]
                results.append(
                    {
                        "id": row["id"],
                        "source": source,
                        "approved": approved,
                        "local_model": generated,
                        "source_digits": multiset(DIGIT_RE, source),
                        "approved_digits": multiset(DIGIT_RE, approved),
                        "local_digits": multiset(DIGIT_RE, generated),
                        "source_footnotes": multiset(FOOTNOTE_RE, source),
                        "approved_footnotes": multiset(FOOTNOTE_RE, approved),
                        "local_footnotes": multiset(FOOTNOTE_RE, generated),
                        "lengths": {
                            "source_chars": len(source),
                            "approved_zh_chars": len(approved),
                            "local_zh_chars": len(generated),
                        },
                    }
                )
                print(f"translated benchmark {index}/{len(rows)}: {row['id']}", flush=True)
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()

    report = {
        "model": "Qwen2.5-14B-Instruct-GGUF Q4_K_M via llama.cpp Vulkan",
        "purpose": "quality gate only; local output is not accepted without editorial review",
        "sample_count": len(results),
        "results": results,
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
