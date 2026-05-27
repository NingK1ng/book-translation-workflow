#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


def iter_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--units", required=True)
    parser.add_argument("--translations", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    units = list(iter_jsonl(Path(args.units).expanduser().resolve()))
    translations = {int(r["id"]): r for r in iter_jsonl(Path(args.translations).expanduser().resolve())}
    missing = []
    parts = []
    for unit in units:
        uid = int(unit["id"])
        rec = translations.get(uid)
        if not rec:
            missing.append(uid)
            continue
        parts.append(str(rec.get("translated_markdown") or rec.get("translated_inner_html") or "").strip())
    if missing:
        raise SystemExit(f"missing translations for units: {missing[:20]}{'...' if len(missing) > 20 else ''}")

    out = Path(args.out).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n\n".join(parts).rstrip() + "\n", encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
