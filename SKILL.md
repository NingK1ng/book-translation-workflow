---
name: book-translation-workflow
description: Guide Codex through manual, chapter-by-chapter full-book translation for EPUB or PDF/MinerU sources without calling translation APIs. Use when Codex itself must translate novels, science fiction, academic books, technical monographs, or long-form EPUB/PDF documents while preserving structure, maintaining a rolling glossary/style guide, revising earlier chapters after terminology stabilizes, and producing local Markdown, bilingual review, DOCX, or EPUB outputs.
---

# Book Translation Workflow

## Core Rule

Codex translates the book itself, one chapter or coherent section at a time. Do not call external translation APIs, do not use bulk machine-translation scripts, and do not treat the workflow as a black box.

Scripts are allowed only for mechanical operations: EPUB extraction/repacking/validation, PDF-to-Markdown preprocessing via MinerU, lightweight QA, bilingual review assembly, DeepSeek review, and format conversion. Translation decisions, wording, terminology, and revision are done by Codex in context.

Do not print complete copyrighted source text or complete translations into chat. Keep source, work, and outputs in the book folder. Do not commit `其他/book/`, `其他/work/`, `其他/output/`, extracted XHTML, JSONL units, translated Markdown, DOCX, or EPUB artifacts unless the user explicitly asks.

## Route Selection

- **EPUB available**: use EPUB as the primary structure source. Use the upstream project-local `epub-translate` skill only for `extract`, `apply`, and `validate`; Codex writes translations manually into chapter files or `translations.jsonl`.
- **PDF only or scanned/complex academic layout**: use MinerU first to create `full.md`, then split Markdown into translation units with `scripts/split_markdown_units.py`.
- **Both EPUB and PDF available**: prefer EPUB for final EPUB rebuilding; use PDF/MinerU output as a structural and omission audit source when needed.
- **Science fiction / technical fiction**: load `references/scifi_hard_sf.md` and create a book-specific glossary before translating.
- **Academic / technical books**: load `references/academic_books.md`; preserve equations, citations, table labels, figure labels, theorem/proof structure, and term definitions.

## Project Layout

Use one local folder per book. The book folder must contain only two top-level folders:

```text
<book-folder>/
  章节/                            # translated chapter Markdown files only
    001-<chapter-title>.zh.md
    002-<chapter-title>.zh.md
  其他/                            # everything that is not a translated chapter
    book/                          # source files, local only
    references/                    # style, glossary, names, rules, QA terms
    work/                          # units, maps, decisions, QA logs, reviews
    output/                        # compiled EPUB/DOCX/HTML/complete Markdown
    logs/
    .codex/skills/epub-translate/  # upstream EPUB extractor/repacker, if needed
    .gitignore
```

Do not create `references/`, `work/`, `output/`, `book/`, or `.codex/` directly under the book folder. They belong under `其他/`.

Bootstrap this layout with:

```bash
python3 ~/.codex/skills/book-translation-workflow/scripts/bootstrap_project.py \
  --project-dir "<book-folder>" \
  --book "<path/to/book.epub-or-pdf>" \
  --profile scifi \
  --target-lang zh-Hans
```

For academic books, use `--profile academic`.

## EPUB Workflow

1. Ensure the upstream EPUB skill exists project-locally:

   ```bash
   python3 ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py \
     --repo eugenepyvovarov/epub-translate-skill \
     --path . \
     --name epub-translate \
     --dest "<book-folder>/其他/.codex/skills"
   ```

2. Extract only. Do not translate yet:

   ```bash
   cd "<book-folder>/其他"
   ~/.codex/skills/book-translation-workflow/scripts/run_epub_translate.sh extract \
     --epub book/<book>.epub \
     --include-opf-title
   ```

   Record the printed job directory. It contains `units.jsonl` and unpacked EPUB files.

3. Build a chapter map from `units.jsonl` and the unpacked spine. Do this by reading `job.json`, `units.jsonl`, OPF/spine names, and XHTML titles. Write:

   - `其他/work/chapter_map.md`: chapter/section boundaries, unit id ranges, document paths.
   - `其他/work/translation_plan.md`: order of work and revision checkpoints.

4. Create or update book-specific references before translating:

   - `其他/references/style_profile.md`
   - `其他/references/glossary_seed.md`
   - `其他/references/character_names.md`
   - `其他/references/translation_rules.md`
   - `其他/references/qa_terms.yaml`

   Treat initial glossary terms as provisional. Do not claim they are final.

5. Translate a calibration range manually. Prefer one of:

   - Front matter plus the first chapter for fiction.
   - Introduction plus first substantive section for academic books.
   - A user-selected chapter when the opening is not representative.

   Write the translation to `章节/<NN>-<slug>.zh.md` for review. If EPUB repacking is needed, also maintain `其他/work/translations.zh.jsonl` with one record per translated unit:

   ```json
   {"id": 123, "translated_inner_html": "译文，保留原 XHTML 内部标签。"}
   ```

6. After the calibration range, update:

   - `其他/references/glossary_working.md`: actual decisions found during translation.
   - `其他/work/term_decisions.md`: uncertain terms, user decisions, and rationale.
   - `其他/work/revision_todo.md`: earlier passages to revisit after term decisions change.

7. Continue chapter by chapter. After each chapter:

   - Add newly discovered terms to `glossary_working.md`.
   - Mark changed terms that require retroactive updates.
   - Review previous chapters affected by changed terminology.
   - Update already translated chapter files and corresponding JSONL records if EPUB repacking is planned.
   - Run lightweight QA when useful.

8. Terminology stabilization is iterative:

   - **Early phase**: translate 1-2 representative chapters; keep glossary provisional.
   - **Stabilization phase**: after several chapters, consolidate recurring terms, names, conceptual distinctions, and style decisions.
   - **Back-propagation phase**: revise earlier translated chapters to match the stabilized glossary.
   - **Final pass**: produce `其他/output/glossary_final.md` and run consistency checks across all translated chapters.

9. Optional QA after each chapter or milestone:

   ```bash
   python3 ~/.codex/skills/book-translation-workflow/scripts/qa_check.py \
     --units "<job-dir>/units.jsonl" \
     --translations work/translations.zh.jsonl \
     --reference-dir references \
     --out-md work/qa_report_<NN>.md \
     --out-json work/qa_report_<NN>.json
   ```

10. Optional DeepSeek review after a manually translated chapter:

   Use DeepSeek only as a reviewer. The local review script reads its API key from the environment; never hard-code keys in this skill, project files, shell history, or Git commits. The script defaults to the V4-Pro thinking-max API setting:

   - `model = deepseek-v4-pro`
   - `thinking = {"type": "enabled"}`
   - `reasoning_effort = max`

   Enable it only when the user explicitly wants reviewer feedback:

   ```bash
   export DEEPSEEK_API_KEY="<your-deepseek-api-key>"
   ```

   ```bash
   python3 ~/.codex/skills/book-translation-workflow/scripts/deepseek_review.py \
     --units "<job-dir>/units.jsonl" \
     --translation ../章节/<NN>-<slug>.zh.md \
     --reference-dir references \
     --unit-range <start-id>-<end-id> \
     --chapter-label "<chapter label>" \
     --out work/reviews/deepseek_<NN>.md
   ```

   Optional overrides:

   ```bash
   export DEEPSEEK_MODEL="deepseek-v4-pro"
   export DEEPSEEK_REASONING_EFFORT="max"
   export DEEPSEEK_BASE_URL="https://api.deepseek.com"
   ```

   Then Codex must read `其他/work/reviews/deepseek_<NN>.md`, judge each suggestion, apply only accepted fixes manually, and write `其他/work/reviews/decisions_<NN>.md` with:

   - accepted fixes
   - rejected suggestions
   - reasons for each rejection
   - any glossary updates or back-propagation tasks

   DeepSeek is a reviewer only. It must not produce the final translation.

11. Optional bilingual review HTML:

    ```bash
    python3 ~/.codex/skills/book-translation-workflow/scripts/make_review_html.py \
      --units "<job-dir>/units.jsonl" \
     --translations work/translations.zh.jsonl \
      --out output/bilingual_review.html
    ```

12. Apply and validate final EPUB only after the manual translation and final consistency pass:

    ```bash
    ~/.codex/skills/book-translation-workflow/scripts/run_epub_translate.sh apply \
      --job-dir "<job-dir>" \
      --translations work/translations.zh.jsonl \
      --target-lang zh-Hans \
      --out-epub output/book.zh-Hans.epub

    ~/.codex/skills/book-translation-workflow/scripts/run_epub_translate.sh validate \
      --epub output/book.zh-Hans.epub
    ```

## PDF / MinerU Workflow

Use MinerU when the source is PDF-only, scanned, layout-heavy, or academic. First create MinerU Markdown, typically `full.md`, then:

```bash
python3 ~/.codex/skills/book-translation-workflow/scripts/split_markdown_units.py \
  --input "<mineru-output>/full.md" \
  --out work/units.jsonl \
  --target-chars 2200
```

Then translate manually chapter by chapter from the Markdown units or directly from `full.md`, writing `章节/<NN>.zh.md`. For Markdown outputs, merge chapter files manually or use `merge_markdown_translations.py` only if you maintained JSONL unit translations.

```bash
python3 ~/.codex/skills/book-translation-workflow/scripts/merge_markdown_translations.py \
  --units work/units.jsonl \
  --translations work/translations.zh.jsonl \
  --out output/book.zh.md
```

## Translation Policy

Always consult the book's `其他/references/` files while translating:

- `style_profile.md`: style and register constraints.
- `glossary_seed.md`: mandatory term choices.
- `character_names.md`: names, places, organizations, and transliteration policy.
- `translation_rules.md`: generic safety and structure rules.
- `qa_terms.yaml`: deterministic QA terms.

Maintain three glossary levels:

- `glossary_seed.md`: initial seed, never treated as complete.
- `glossary_working.md`: rolling decisions discovered while translating.
- `其他/output/glossary_final.md`: final consolidated glossary after back-propagation and consistency pass.

For science fiction, preserve conceptual distinctions such as `consciousness`, `sentience`, `intelligence`, `awareness`, `sign`, `signal`, `symbol`, and `language`. Do not over-humanize nonhuman intelligence. In octopus or cephalopod contexts, translate `arm` as `腕` or `腕足` unless the source actually says `tentacle`.

For academic books, preserve mathematical notation, citations, theorem/proof labels, figure/table numbering, index terms, and definitions. Prefer stable bilingual technical terms over elegant paraphrase.

## Quality Gates

Do not report a stage as complete until these checks have run on the current translated range:

- Markup validation for EPUB XHTML fragments.
- Untranslated English residue check.
- Glossary consistency check.
- Named entity consistency check.
- Length ratio outlier check.
- Domain-specific term check, especially biology/cognition/AI for hard SF or math/citation/formula labels for academic books.
- DeepSeek review when the user has enabled it for the project; Codex decides whether to accept or reject each suggestion.

If QA fails, revise `其他/references/glossary_seed.md`, `其他/references/character_names.md`, or `其他/references/translation_rules.md`, then retranslate affected units. Do not silently patch final XHTML/Markdown by broad string replacement unless the change is purely mechanical and QA-verifiable.

## What Not To Do

- Do not call OpenAI, DeepSeek, Claude, Google, or any other API to translate the book.
- DeepSeek may be called only as a reviewer when the user has explicitly enabled it. It returns critique, not final prose.
- Do not use a fixed "first 80 units" rule as a claim of terminology coverage.
- Do not translate the whole book before terminology has gone through at least one stabilization and back-propagation pass.
- Do not let scripts decide literary style, academic terminology, name policy, or conceptual distinctions.
- Do not assume one calibration range reveals all terms; later chapters may introduce decisive meanings that require revising earlier choices.

## Reference Files

- Read this skill's `references/scifi_hard_sf.md` when translating science fiction, speculative fiction, AI, cognition, biology, or ecology-heavy books.
- Read this skill's `references/academic_books.md` when translating textbooks, monographs, technical books, papers-as-books, or scholarly PDFs.
- Use this skill's `references/qa_terms_template.yaml` as the baseline for `其他/references/qa_terms.yaml`.
