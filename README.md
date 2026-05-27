# Book Translation Workflow Skill

Manual, chapter-by-chapter book translation workflow for Codex.

This skill is designed for long books where terminology, character voice, scientific concepts, and later-chapter discoveries must stay consistent. It treats Codex as an engineering translation executor, not as a one-click machine-translation black box.

## What It Does

- Handles EPUB-first workflows with structured extraction and later EPUB rebuild.
- Supports PDF/MinerU-first workflows for scanned or layout-heavy sources.
- Keeps each book in a clean two-folder layout: `章节/` for translated chapter Markdown and `其他/` for everything else.
- Maintains rolling style guides, glossaries, character-name policies, QA terms, and revision decisions.
- Encourages calibration, terminology stabilization, back-propagation, and final consistency passes.
- Includes mechanical helper scripts for project bootstrap, Markdown splitting, QA checks, review HTML, and optional DeepSeek review.

## Core Rule

Codex translates the book itself. Do not use OpenAI, DeepSeek, Claude, Google, or any other external API to translate the book.

Scripts in this skill are only for mechanical work:

- EPUB extraction / apply / validation through an upstream EPUB workflow
- PDF-to-Markdown or MinerU preprocessing support
- QA checks
- review HTML assembly
- optional DeepSeek review
- format conversion

Translation decisions, wording, style, terminology, and revisions remain manual Codex work.

## Install

Clone or copy this skill into your Codex skills directory:

```bash
mkdir -p ~/.codex/skills
git clone <this-repo-url> ~/.codex/skills/book-translation-workflow
```

Codex will detect the skill by its `SKILL.md` metadata.

## Project Layout

Each book should have one local project folder. The top level must contain only two folders:

```text
<book-folder>/
  章节/
    001.zh.md
    002.zh.md
  其他/
    book/
    references/
    work/
    output/
    logs/
    .codex/skills/epub-translate/
    .gitignore
```

Keep source books, extracted units, full translations, review files, and output EPUB/DOCX/HTML files local unless you explicitly intend to publish them and have the legal right to do so.

## Bootstrap A Book

```bash
python3 ~/.codex/skills/book-translation-workflow/scripts/bootstrap_project.py \
  --project-dir "<book-folder>" \
  --book "<path/to/book.epub-or-pdf>" \
  --profile scifi \
  --target-lang zh-Hans
```

Use `--profile academic` for textbooks, monographs, technical books, or scholarly PDFs.

## EPUB Workflow

Use EPUB as the primary structure source when available.

1. Install the upstream EPUB extractor/repacker into the book project:

   ```bash
   python3 ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py \
     --repo eugenepyvovarov/epub-translate-skill \
     --path . \
     --name epub-translate \
     --dest "<book-folder>/其他/.codex/skills"
   ```

2. Extract only:

   ```bash
   cd "<book-folder>/其他"
   ~/.codex/skills/book-translation-workflow/scripts/run_epub_translate.sh extract \
     --epub book/<book>.epub \
     --include-opf-title
   ```

3. Build `其他/work/chapter_map.md` from the extracted `units.jsonl`.

4. Translate a calibration range manually into `章节/`.

5. Update `其他/references/glossary_working.md` and `其他/work/term_decisions.md`.

6. Continue chapter by chapter, revising earlier chapters when terminology stabilizes.

7. Rebuild and validate the EPUB only after the final consistency pass.

## PDF / MinerU Workflow

For PDF-only, scanned, academic, or layout-heavy books, convert to MinerU Markdown first. Then split into units:

```bash
python3 ~/.codex/skills/book-translation-workflow/scripts/split_markdown_units.py \
  --input "<mineru-output>/full.md" \
  --out work/units.jsonl \
  --target-chars 2200
```

Translate manually from the Markdown or units into `章节/<NN>.zh.md`.

## Optional DeepSeek Review

DeepSeek review is optional. It is a reviewer only, not a translator.

The script defaults to:

- `model`: `deepseek-v4-pro`
- `thinking`: enabled
- `reasoning_effort`: `max`

No API key is stored in this repository. Set it through an environment variable:

```bash
export DEEPSEEK_API_KEY="<your-deepseek-api-key>"
```

Run review for one chapter:

```bash
python3 ~/.codex/skills/book-translation-workflow/scripts/deepseek_review.py \
  --units "<job-dir>/units.jsonl" \
  --translation "../章节/047.zh.md" \
  --reference-dir references \
  --unit-range 2788-2883 \
  --chapter-label "Chapter 47" \
  --out work/reviews/deepseek_047.md
```

Optional overrides:

```bash
export DEEPSEEK_MODEL="deepseek-v4-pro"
export DEEPSEEK_REASONING_EFFORT="max"
export DEEPSEEK_BASE_URL="https://api.deepseek.com"
```

After review, Codex must read the review file, decide which suggestions are correct, manually revise the chapter, and record accepted/rejected decisions in `work/reviews/decisions_<NN>.md`.

## Quality Gates

Before calling a translation range complete, check:

- untranslated English residue
- glossary consistency
- named-entity consistency
- suspicious length outliers
- markup preservation for EPUB XHTML
- domain-specific terms such as biology, AI, cognition, language, math, citations, or formulas
- DeepSeek review decisions, if review was enabled

## Security

- Never hard-code API keys.
- Do not commit `.env` files.
- Do not commit source books, extracted copyrighted text, full translations, generated EPUB/DOCX/HTML artifacts, or DeepSeek review files unless you explicitly have the right to publish them.
- Rotate any token that has been pasted into chat, logs, terminal history, or issue trackers.

## License

MIT. See `LICENSE`.
