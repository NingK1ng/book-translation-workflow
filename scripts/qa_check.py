#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import html
import json
import re
from pathlib import Path


def iter_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def load_translations(path: Path) -> dict[int, dict]:
    out = {}
    for rec in iter_jsonl(path):
        try:
            out[int(rec["id"])] = rec
        except Exception:
            pass
    return out


TAG_RE = re.compile(r"<[^>]+>")
TAG_TOKEN_RE = re.compile(r"<\s*(/)?\s*([A-Za-z0-9_.:-]+)([^>]*)>")
ATTR_RE = re.compile(r"([A-Za-z_:][A-Za-z0-9_.:-]*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s\"'>/]+)")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’-]{2,}")


def strip_tags(text: str) -> str:
    return html.unescape(TAG_RE.sub("", text or ""))


def markup_tokens_fragment(fragment: str) -> list:
    tokens = []
    for match in TAG_TOKEN_RE.finditer(fragment or ""):
        closing, name, rest = match.groups()
        raw = match.group(0)
        if raw.startswith("<!--") or raw.startswith("<!"):
            continue
        if closing:
            tokens.append(("end", name))
            continue
        attrs = tuple(sorted((m.group(1), m.group(2)) for m in ATTR_RE.finditer(rest or "")))
        self_closing = rest.rstrip().endswith("/")
        tokens.append(("start", name, attrs))
        if self_closing:
            tokens.append(("end", name))
    return tokens


def source_payload(unit: dict) -> str:
    return str(unit.get("source_inner_html") or unit.get("source_markdown") or unit.get("source_text") or "")


def translated_payload(rec: dict) -> str:
    return str(rec.get("translated_inner_html") or rec.get("translated_markdown") or "")


def parse_names(path: Path) -> dict[str, list[str]]:
    names = {}
    if not path.exists():
        return names
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        src, tgt = [x.strip() for x in line.split("=", 1)]
        options = [x.strip() for x in re.split(r"\s*/\s*", tgt) if x.strip()]
        if src and options:
            names[src] = options
    return names


def parse_qa_terms(path: Path) -> dict[str, dict[str, list[str]]]:
    terms: dict[str, dict[str, list[str]]] = {}
    if not path.exists():
        return terms
    current = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.strip().startswith("#") or raw.strip() == "critical_terms:":
            continue
        term_match = re.match(r"^\s{2}([^:]+):\s*$", raw)
        if term_match:
            current = term_match.group(1).strip()
            terms[current] = {}
            continue
        field_match = re.match(r"^\s{4}(zh_allowed|forbidden):\s*(\[.*\])\s*$", raw)
        if field_match and current:
            try:
                terms[current][field_match.group(1)] = list(ast.literal_eval(field_match.group(2)))
            except Exception:
                terms[current][field_match.group(1)] = []
    return terms


def contains_term(text: str, term: str) -> bool:
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]*", term):
        pattern = r"\b" + re.escape(term).replace(r"\ ", r"\s+") + r"\b"
        return re.search(pattern, text, re.I) is not None
    return term in text


def issue(kind: str, unit_id: int, message: str, severity: str = "error") -> dict:
    return {"severity": severity, "kind": kind, "id": unit_id, "message": message}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--units", required=True)
    parser.add_argument("--translations", required=True)
    parser.add_argument("--reference-dir", required=True)
    parser.add_argument("--out-md", required=True)
    parser.add_argument("--out-json")
    parser.add_argument("--min-ratio", type=float, default=0.18)
    parser.add_argument("--max-ratio", type=float, default=2.8)
    args = parser.parse_args()

    units = list(iter_jsonl(Path(args.units).expanduser().resolve()))
    translations = load_translations(Path(args.translations).expanduser().resolve())
    ref_dir = Path(args.reference_dir).expanduser().resolve()
    names = parse_names(ref_dir / "character_names.md")
    terms = parse_qa_terms(ref_dir / "qa_terms.yaml")
    problems = []

    for unit in units:
        unit_id = int(unit["id"])
        rec = translations.get(unit_id)
        src_raw = source_payload(unit)
        src_text = str(unit.get("source_text") or strip_tags(src_raw))
        if not rec:
            problems.append(issue("missing_translation", unit_id, "translation missing"))
            continue
        tgt_raw = translated_payload(rec)
        tgt_text = strip_tags(tgt_raw)

        if "source_inner_html" in unit:
            if markup_tokens_fragment(src_raw) != markup_tokens_fragment(tgt_raw):
                problems.append(issue("markup", unit_id, "translated XHTML changed tags or attributes"))

        if len(src_text) >= 50:
            ratio = len(tgt_text) / max(1, len(src_text))
            if ratio < args.min_ratio or ratio > args.max_ratio:
                problems.append(issue("length_ratio", unit_id, f"target/source char ratio {ratio:.2f} outside {args.min_ratio}-{args.max_ratio}", "warning"))

        ascii_words = [w for w in WORD_RE.findall(tgt_text) if all(w not in opts for opts in names.values())]
        if len(ascii_words) >= 10:
            problems.append(issue("untranslated", unit_id, f"possible English residue: {' '.join(ascii_words[:14])}", "warning"))

        for source_name, options in names.items():
            if contains_term(src_text, source_name) and not any(opt in tgt_text for opt in options):
                problems.append(issue("named_entity", unit_id, f"{source_name} appears in source but none of {options} appears in target", "warning"))

        for term, rule in terms.items():
            if not contains_term(src_text, term):
                continue
            allowed = rule.get("zh_allowed", [])
            forbidden = rule.get("forbidden", [])
            if allowed and not any(x in tgt_text for x in allowed):
                problems.append(issue("glossary", unit_id, f"{term} appears in source but target lacks allowed terms {allowed}", "warning"))
            for bad in forbidden:
                if bad in tgt_text:
                    problems.append(issue("forbidden_term", unit_id, f"{term} maps to forbidden target term {bad}"))

    summary = {
        "units": len(units),
        "translations": len(translations),
        "issues": len(problems),
        "errors": sum(1 for p in problems if p["severity"] == "error"),
        "warnings": sum(1 for p in problems if p["severity"] == "warning"),
    }

    lines = ["# QA Report", "", "## Summary", ""]
    for key, value in summary.items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Issues", ""])
    if problems:
        for p in problems:
            lines.append(f"- [{p['severity']}] unit {p['id']} `{p['kind']}`: {p['message']}")
    else:
        lines.append("- No issues found.")

    out_md = Path(args.out_md).expanduser().resolve()
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    if args.out_json:
        out_json = Path(args.out_json).expanduser().resolve()
        out_json.write_text(json.dumps({"summary": summary, "issues": problems}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
