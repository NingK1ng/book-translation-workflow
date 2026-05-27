#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"
SKILL_NAME="epub-translate"
SKILL_ROOT="${PROJECT_ROOT}/.codex/skills/epub-translate"
EPUB_TRANSLATE_PY="${SKILL_ROOT}/scripts/epub_translate.py"

if [[ ! -f "$EPUB_TRANSLATE_PY" ]]; then
  echo "epub-translate not found: $EPUB_TRANSLATE_PY" >&2
  echo "Install it into <project>/.codex/skills/epub-translate first." >&2
  exit 2
fi

if [[ -d /opt/homebrew/opt/expat/lib ]]; then
  export DYLD_LIBRARY_PATH="/opt/homebrew/opt/expat/lib:${DYLD_LIBRARY_PATH:-}"
fi

export SKILL_NAME
export SKILL_ROOT
export SKILL_DATA_ROOT="${SKILL_DATA_ROOT:-$PROJECT_ROOT/.skills-data}"
export SKILL_DATA_DIR="${SKILL_DATA_DIR:-$PROJECT_ROOT/.skills-data/$SKILL_NAME}"
export PYTHONPYCACHEPREFIX="${PYTHONPYCACHEPREFIX:-$SKILL_DATA_DIR/cache/pycache}"

mkdir -p "$PYTHONPYCACHEPREFIX"

exec python3 "$EPUB_TRANSLATE_PY" "$@"
