#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def blocks(markdown: str) -> list[str]:
    lines = markdown.splitlines()
    out = []
    cur = []
    fence = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```") or stripped == "$$":
            cur.append(line)
            fence = None if fence else stripped[:3]
            continue
        if fence:
            cur.append(line)
            continue
        if stripped == "":
            if cur:
                out.append("\n".join(cur).strip())
                cur = []
            continue
        if stripped.startswith("#") and cur:
            out.append("\n".join(cur).strip())
            cur = [line]
            continue
        cur.append(line)
    if cur:
        out.append("\n".join(cur).strip())
    return [b for b in out if b]


def text_only(md: str) -> str:
    s = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", md)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"[#>*_`~|]", "", s)
    return " ".join(s.split())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--target-chars", type=int, default=2200)
    args = parser.parse_args()

    source = Path(args.input).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve()
    parts = blocks(source.read_text(encoding="utf-8", errors="replace"))
    units = []
    cur = []
    cur_len = 0
    heading_path = []

    def flush():
        nonlocal cur, cur_len
        if not cur:
            return
        md = "\n\n".join(cur).strip()
        if md:
            unit_id = len(units) + 1
            units.append({
                "id": unit_id,
                "kind": "markdown-block",
                "heading_path": " > ".join(heading_path),
                "source_markdown": md,
                "source_text": text_only(md),
                "source_hash": sha(md),
            })
        cur = []
        cur_len = 0

    for part in parts:
        if part.startswith("#"):
            flush()
            heading_path = [part.lstrip("#").strip()]
            cur.append(part)
            cur_len = len(part)
            continue
        if cur and cur_len + len(part) > args.target_chars:
            flush()
        cur.append(part)
        cur_len += len(part)
    flush()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for unit in units:
            f.write(json.dumps(unit, ensure_ascii=False) + "\n")
    print(json.dumps({"units": len(units), "out": str(out_path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
