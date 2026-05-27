#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


GITIGNORE = """book/
work/
output/
logs/
.skills-data/
*.epub
*.jsonl
*.xhtml
*.html
*.md
*.docx
*.pdf
.env
"""


STYLE_SCIFI = """# Style Profile

目标中文风格：
- 冷静、精确、克制，不煽情。
- 科学概念优先准确，其次流畅。
- 不把非人类智能拟人化。
- 不把哲学性论述翻成鸡汤式中文。
- 保留近未来技术、企业系统和生态系统的冷感。
- 对生物学、认知科学、语言学、AI 主体性术语保持一致。
- 对原文含混处保持含混，不擅自解释。

禁止：
- 不要把非人类智能过度人类化。
- 不要把 consciousness、sentience、intelligence、awareness 混译。
- 不要把 sign、signal、symbol、language 混译。
- 不要把 AI、android、robot、automated system 混译。
"""


GLOSSARY_SCIFI = """# Glossary Seed

## Core cognition terms
consciousness = 意识
selfhood = 自我性 / 自我身份（按语境）
sentience = 感知能力 / 主观感受能力（不要机械等同于“智慧”）
intelligence = 智能
awareness = 觉察 / 意识到（按句法处理）
mind = 心智
agency = 能动性
theory of mind = 心智理论
embodied cognition = 具身认知
Umwelt = 环世界（首次可写“环世界（Umwelt）”）

## Octopus / cephalopod biology
octopus = 章鱼
octopuses = 章鱼
cephalopod = 头足类
arm = 腕 / 腕足（优先“腕”，不要译成“触手”）
tentacle = 触手（只有原文明确 tentacle 才用）
sucker = 吸盘
mantle = 外套膜
chromatophore = 色素胞
papillae = 皮肤乳突 / 乳突（按语境）
ink = 墨汁 / 喷墨（按语境）
distributed nervous system = 分布式神经系统

## Language / signs
sign = 符号 / 记号（按语境）
signal = 信号
symbol = 象征符号 / 符号
communication = 交流 / 通信（动物行为语境优先“交流”）
language = 语言
gesture = 姿态 / 手势（章鱼语境慎用“手势”）
pattern = 图案 / 模式
display = 展示 / 显示行为（动物行为语境）

## AI / android
android = 仿生人 / 人形机器人（先统一用“仿生人”）
robot = 机器人
AI = 人工智能 / AI
conscious android = 有意识的仿生人
machine consciousness = 机器意识
"""


STYLE_ACADEMIC = """# Style Profile

目标中文风格：
- 准确、清晰、稳定，优先保持概念定义和论证结构。
- 关键术语首次出现时可采用“中文（English）”，后续统一中文译名。
- 不为追求中文流畅而改写定理、定义、假设、限制条件或因果关系。
- 保留作者的限定语：may、can、often、generally、under certain conditions 等不得强化。
- 保留章节、图表、公式、例题、脚注、参考文献和索引线索。
"""


GLOSSARY_ACADEMIC = """# Glossary Seed

definition = 定义
assumption = 假设
lemma = 引理
theorem = 定理
proof = 证明
corollary = 推论
proposition = 命题
example = 例
remark = 注记 / 说明（按语境）
notation = 记号
variable = 变量
parameter = 参数
objective function = 目标函数
constraint = 约束
approximation = 近似
estimator = 估计量
bias = 偏差
variance = 方差
likelihood = 似然
posterior = 后验
prior = 先验
embedding = 嵌入 / 表征（按学科语境）
representation = 表征
inference = 推断
"""


RULES = """# Translation Rules

- Translate all content completely; do not summarize, omit, explain, or add commentary.
- Preserve EPUB XHTML tags and attributes exactly when translating EPUB units.
- Preserve Markdown syntax, code fences, math blocks, links, image references, citations, and tables when translating Markdown units.
- Keep book-specific glossary terms consistent. When a term is unresolved, record it in `其他/work/term_decisions.md` when referring from the book folder, or `work/term_decisions.md` when working inside `其他/`.
- Keep ambiguity when the source is ambiguous.
- Do not print full source or full translation in chat.
"""


NAMES = """# Character Names

# Use `source = target` lines. During early chapters, keep uncertain names unchanged.
# Example:
# Ha Nguyen = Ha Nguyen
# Evrim = Evrim
# DIANIMA = DIANIMA
"""


QA_SCIFI = """critical_terms:
  consciousness:
    zh_allowed: ["意识"]
  sentience:
    zh_allowed: ["感知能力", "主观感受能力"]
  intelligence:
    zh_allowed: ["智能"]
  awareness:
    zh_allowed: ["觉察", "意识到"]
  sign:
    zh_allowed: ["符号", "记号"]
  signal:
    zh_allowed: ["信号"]
  symbol:
    zh_allowed: ["符号", "象征符号"]
  language:
    zh_allowed: ["语言"]
  octopus:
    zh_allowed: ["章鱼"]
  cephalopod:
    zh_allowed: ["头足类"]
  arm:
    zh_allowed: ["腕", "腕足"]
    forbidden: ["触手"]
  tentacle:
    zh_allowed: ["触手"]
  chromatophore:
    zh_allowed: ["色素胞"]
  distributed nervous system:
    zh_allowed: ["分布式神经系统"]
"""


QA_ACADEMIC = """critical_terms:
  definition:
    zh_allowed: ["定义"]
  assumption:
    zh_allowed: ["假设"]
  theorem:
    zh_allowed: ["定理"]
  proof:
    zh_allowed: ["证明"]
  lemma:
    zh_allowed: ["引理"]
  corollary:
    zh_allowed: ["推论"]
  equation:
    zh_allowed: ["方程", "等式", "公式"]
  figure:
    zh_allowed: ["图"]
  table:
    zh_allowed: ["表"]
"""


def write_once(path: Path, text: str, force: bool) -> None:
    if path.exists() and not force:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-dir", required=True)
    parser.add_argument("--book", help="Optional source book to copy into book/")
    parser.add_argument("--profile", choices=["scifi", "academic", "general"], default="general")
    parser.add_argument("--target-lang", default="zh-Hans")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--no-copy", action="store_true")
    args = parser.parse_args()

    project = Path(args.project_dir).expanduser().resolve()
    chapters_dir = project / "章节"
    other_dir = project / "其他"
    chapters_dir.mkdir(parents=True, exist_ok=True)
    for rel in ["book", "references", "work", "output", "logs", ".codex/skills"]:
        (other_dir / rel).mkdir(parents=True, exist_ok=True)

    copied_book = None
    if args.book and not args.no_copy:
        src = Path(args.book).expanduser().resolve()
        if not src.exists():
            raise SystemExit(f"book not found: {src}")
        dst = other_dir / "book" / src.name
        if not dst.exists() or args.force:
            shutil.copy2(src, dst)
        copied_book = str(dst)

    style = STYLE_SCIFI if args.profile == "scifi" else STYLE_ACADEMIC if args.profile == "academic" else STYLE_SCIFI
    glossary = GLOSSARY_SCIFI if args.profile == "scifi" else GLOSSARY_ACADEMIC if args.profile == "academic" else ""
    qa_terms = QA_SCIFI if args.profile == "scifi" else QA_ACADEMIC if args.profile == "academic" else QA_SCIFI

    write_once(other_dir / ".gitignore", GITIGNORE, args.force)
    write_once(other_dir / "references" / "style_profile.md", style, args.force)
    write_once(other_dir / "references" / "glossary_seed.md", glossary, args.force)
    write_once(other_dir / "references" / "character_names.md", NAMES, args.force)
    write_once(other_dir / "references" / "translation_rules.md", RULES, args.force)
    write_once(other_dir / "references" / "qa_terms.yaml", qa_terms, args.force)

    config = {
        "profile": args.profile,
        "target_lang": args.target_lang,
        "book": copied_book,
    }
    write_once(other_dir / "work" / "project_config.json", json.dumps(config, ensure_ascii=False, indent=2), args.force)
    print(project)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
