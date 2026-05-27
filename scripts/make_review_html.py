#!/usr/bin/env python3
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def iter_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def strip_tags(text: str) -> str:
    import re
    return html.unescape(re.sub(r"<[^>]+>", "", text or ""))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--units", required=True)
    parser.add_argument("--translations", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    units = list(iter_jsonl(Path(args.units).expanduser().resolve()))
    translations = {}
    for rec in iter_jsonl(Path(args.translations).expanduser().resolve()):
        translations[int(rec["id"])] = rec

    rows = []
    last_doc = None
    for unit in units:
        uid = int(unit["id"])
        doc = str(unit.get("doc_path") or unit.get("heading_path") or "")
        if doc != last_doc:
            rows.append(f'<tr class="doc"><th colspan="3">{html.escape(doc)}</th></tr>')
            last_doc = doc
        src = strip_tags(str(unit.get("source_inner_html") or unit.get("source_markdown") or unit.get("source_text") or ""))
        rec = translations.get(uid, {})
        tgt = strip_tags(str(rec.get("translated_inner_html") or rec.get("translated_markdown") or ""))
        rows.append(
            "<tr>"
            f'<td class="id">{uid}</td>'
            f'<td class="src">{html.escape(src)}</td>'
            f'<td class="tgt">{html.escape(tgt)}</td>'
            "</tr>"
        )

    doc = """<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<title>Bilingual Review</title>
<style>
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;margin:24px;line-height:1.55}
table{border-collapse:collapse;width:100%;table-layout:fixed}
td,th{border:1px solid #ddd;vertical-align:top;padding:8px}
.id{width:56px;color:#666;text-align:right}
.src,.tgt{width:48%;white-space:pre-wrap}
.doc th{background:#f3f4f6;text-align:left}
</style>
</head>
<body>
<h1>Bilingual Review</h1>
<table>
<thead><tr><th>ID</th><th>Source</th><th>Translation</th></tr></thead>
<tbody>
""" + "\n".join(rows) + """
</tbody>
</table>
</body>
</html>
"""
    out = Path(args.out).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
