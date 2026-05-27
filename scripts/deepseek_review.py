#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEFAULT_DEEPSEEK_MODEL = "deepseek-v4-pro"
DEFAULT_DEEPSEEK_REASONING_EFFORT = "max"


def iter_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def parse_ranges(values: list[str]) -> set[int]:
    ids: set[int] = set()
    for value in values:
        for part in value.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                start, end = part.split("-", 1)
                ids.update(range(int(start), int(end) + 1))
            else:
                ids.add(int(part))
    return ids


def load_source(units_path: Path, unit_ranges: list[str], doc_paths: list[str], max_chars: int) -> str:
    selected_ids = parse_ranges(unit_ranges) if unit_ranges else set()
    selected_docs = set(doc_paths)
    parts = []
    total = 0
    for unit in iter_jsonl(units_path):
        uid = int(unit.get("id", 0))
        doc = str(unit.get("doc_path") or unit.get("heading_path") or "")
        if selected_ids and uid not in selected_ids:
            continue
        if selected_docs and doc not in selected_docs:
            continue
        text = str(unit.get("source_text") or unit.get("source_markdown") or unit.get("source_inner_html") or "").strip()
        if not text:
            continue
        chunk = f"[unit {uid} | {doc}]\n{text}"
        if total + len(chunk) > max_chars:
            break
        parts.append(chunk)
        total += len(chunk)
    return "\n\n".join(parts)


def read_refs(reference_dir: Path, max_chars: int) -> str:
    names = [
        "style_profile.md",
        "glossary_seed.md",
        "glossary_working.md",
        "character_names.md",
        "translation_rules.md",
        "qa_terms.yaml",
    ]
    parts = []
    total = 0
    for name in names:
        path = reference_dir / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            continue
        block = f"## {name}\n{text}"
        if total + len(block) > max_chars:
            break
        parts.append(block)
        total += len(block)
    return "\n\n".join(parts)


def extract_text(response: dict) -> str:
    choice = (response.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    return str(message.get("content") or "").strip()


def call_deepseek(prompt: str, api_key: str, base_url: str, model: str, timeout: int, reasoning_effort: str) -> dict:
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是严格的中英书籍翻译审校员。你的任务是指出译文问题，"
                    "不是重译全章。只给可操作的审查意见。"
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "thinking": {"type": "enabled"},
        "reasoning_effort": reasoning_effort,
        "stream": False,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(
        base_url.rstrip("/") + "/chat/completions",
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"DeepSeek HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"DeepSeek request failed: {exc}") from exc


def build_prompt(chapter_label: str, source: str, translation: str, refs: str) -> str:
    return f"""请审查下面这一段书籍翻译。只输出审查意见，不要重译全章，不要扩写，不要总结剧情。

审查目标：
1. 找出误译、漏译、反译、过度解释、语气漂移。
2. 找出术语不一致，尤其是 glossary/style profile 中的术语。
3. 找出科幻/生物学/认知科学/AI 主体性/语言学术语风险。
4. 找出中文表达别扭但确实影响阅读或含义的地方。
5. 对每条意见给出“是否必须修”的优先级判断。

返回 Markdown，格式固定为：

# DeepSeek Review: {chapter_label}

## Overall
- 一句话总评

## Must Fix
- 位置/短引文：
  问题：
  建议：
  理由：

## Consider
- 位置/短引文：
  问题：
  建议：
  理由：

## Glossary / Style Notes
- ...

如果没有问题，明确写“未发现必须修改项”。

参考规则与术语：
{refs}

英文原文摘录：
{source}

中文译文：
{translation}
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--units", required=True, help="Source units.jsonl")
    parser.add_argument("--translation", required=True, help="Manual Chinese translation file")
    parser.add_argument("--reference-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--chapter-label", default="chapter")
    parser.add_argument("--unit-range", action="append", default=[], help="Unit id range, e.g. 20-164. Can repeat.")
    parser.add_argument("--doc-path", action="append", default=[], help="EPUB doc_path to include. Can repeat.")
    parser.add_argument("--max-source-chars", type=int, default=24000)
    parser.add_argument("--max-translation-chars", type=int, default=26000)
    parser.add_argument("--max-reference-chars", type=int, default=9000)
    parser.add_argument("--api-key-env", default="DEEPSEEK_API_KEY", help="Environment variable containing the DeepSeek API key.")
    parser.add_argument("--base-url", default=os.environ.get("DEEPSEEK_BASE_URL", DEFAULT_DEEPSEEK_BASE_URL))
    parser.add_argument("--model", default=os.environ.get("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL))
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument(
        "--reasoning-effort",
        choices=["high", "max"],
        default=os.environ.get("DEEPSEEK_REASONING_EFFORT", DEFAULT_DEEPSEEK_REASONING_EFFORT),
    )
    args = parser.parse_args()

    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        raise SystemExit(f"Missing DeepSeek API key. Set {args.api_key_env} or pass --api-key-env with another env var name.")

    units_path = Path(args.units).expanduser().resolve()
    translation_path = Path(args.translation).expanduser().resolve()
    reference_dir = Path(args.reference_dir).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve()

    source = load_source(units_path, args.unit_range, args.doc_path, args.max_source_chars)
    translation = translation_path.read_text(encoding="utf-8", errors="replace")[: args.max_translation_chars]
    refs = read_refs(reference_dir, args.max_reference_chars)
    if not source.strip():
        raise SystemExit("No source text selected. Provide --unit-range or --doc-path.")
    if not translation.strip():
        raise SystemExit("Translation file is empty.")

    prompt = build_prompt(args.chapter_label, source, translation, refs)
    response = call_deepseek(prompt, api_key, args.base_url, args.model, args.timeout, args.reasoning_effort)
    review = extract_text(response)
    if not review:
        review = json.dumps(response, ensure_ascii=False, indent=2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(review.rstrip() + "\n", encoding="utf-8")
    usage = response.get("usage")
    if usage:
        usage_path = out_path.with_suffix(out_path.suffix + ".usage.json")
        usage_path.write_text(json.dumps(usage, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
