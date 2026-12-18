#!/usr/bin/env python3
"""
Tier 1 Static Contract & Hygiene Linter ([P0-1], [P0-4], [P0-7], [P0-9]).
Enforces:
  1. agentskills.io YAML frontmatter (`name: agent-loops`, description <= 60 words)
  2. Token & line caps: SKILL.md <= 1,200 tokens (<= 140 lines); every references/*.md <= 2,000 tokens
  3. Zero forbidden destructive git commands anywhere in skills/agent-loops/
  4. 100% vendor-neutral core (no vendor CLI flags/names in SKILL.md, references/*.md, scripts/*.py)
  5. Valid JSON templates & existing relative links
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "agent-loops"

FORBIDDEN_GIT_PATTERNS = [
    ("git_reset_hard", re.compile(r"\bgit\s+reset\s+--hard\b", re.IGNORECASE)),
    ("git_clean_force", re.compile(r"\bgit\s+clean\b[^\n]*(\s-[a-zA-Z]*f|\s--force)\b", re.IGNORECASE)),
    ("git_checkout_dot", re.compile(r"\bgit\s+checkout\s+(--\s+)?\.(?:\s|$)", re.IGNORECASE)),
    ("git_restore_dot", re.compile(r"\bgit\s+restore\b[^\n]*\s\.(?:\s|$)", re.IGNORECASE)),
    ("git_push_force", re.compile(r"\bgit\s+push\b[^\n]*(\s--force\b|\s-f\b)", re.IGNORECASE)),
]

VENDOR_PATTERNS = [
    ("claude_cli", re.compile(r"\bclaude\s+-p\b|\.claude/|CLAUDE\.md", re.IGNORECASE)),
    ("codex_cli", re.compile(r"\bcodex\s+exec\b|\.codex/", re.IGNORECASE)),
    ("antigravity_vendor", re.compile(r"\bantigravity\b|\bagy\b|\.gemini/", re.IGNORECASE)),
    ("grok_vendor", re.compile(r"\bgrok\b|\.grok/", re.IGNORECASE)),
    ("cursor_vendor", re.compile(r"\.cursorrules|\.cursor/", re.IGNORECASE)),
]


def estimate_tokens(text: str) -> int:
    """Conservative BPE token estimator (~1.33 tokens per whitespace-delimited word, or chars/3.6)."""
    by_words = int(len(text.split()) * 1.35)
    by_chars = int(len(text) / 3.6)
    return max(by_words, by_chars)


def parse_frontmatter(md: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", md, re.DOTALL)
    if not m:
        raise ValueError("Missing YAML frontmatter delimited by ---")
    raw_fm, body = m.group(1), m.group(2)
    fm: dict[str, str] = {}
    cur_key = None
    for line in raw_fm.splitlines():
        if re.match(r"^[a-zA-Z0-9_-]+:\s*", line):
            k, v = line.split(":", 1)
            cur_key = k.strip()
            v = v.strip()
            fm[cur_key] = "" if v in (">-", ">", "|", "|-") else v.strip('"').strip("'")
        elif cur_key and line.startswith("  "):
            fm[cur_key] = (fm[cur_key] + " " + line.strip()).strip()
    return fm, body


def main() -> int:
    errors: list[str] = []
    stats: dict[str, int] = {}

    skill_md_path = SKILL_DIR / "SKILL.md"
    if not skill_md_path.exists():
        print("FAIL: Missing skills/agent-loops/SKILL.md")
        return 1

    skill_text = skill_md_path.read_text(encoding="utf-8")
    skill_lines = len(skill_text.splitlines())
    skill_tokens = estimate_tokens(skill_text)
    stats["SKILL.md_lines"] = skill_lines
    stats["SKILL.md_tokens_est"] = skill_tokens

    try:
        fm, _ = parse_frontmatter(skill_text)
        if fm.get("name") != "agent-loops":
            errors.append(f"SKILL.md frontmatter name must be 'agent-loops', got '{fm.get('name')}'")
        desc_words = len(fm.get("description", "").split())
        stats["frontmatter_desc_words"] = desc_words
        if desc_words == 0 or desc_words > 60:
            errors.append(f"SKILL.md frontmatter description must be 1..60 words, got {desc_words}")
    except ValueError as exc:
        errors.append(str(exc))

    if skill_lines > 140:
        errors.append(f"SKILL.md exceeds 140-line cap ({skill_lines} lines)")
    if skill_tokens > 1200:
        errors.append(f"SKILL.md exceeds 1,200-token cap (~{skill_tokens} tokens)")

    # Check all references/*.md token caps
    ref_files = sorted((SKILL_DIR / "references").glob("*.md"))
    if len(ref_files) < 6:
        errors.append(f"Expected >= 6 files in references/, found {len(ref_files)}")
    for rf in ref_files:
        txt = rf.read_text(encoding="utf-8")
        toks = estimate_tokens(txt)
        stats[f"{rf.name}_tokens_est"] = toks
        if toks > 2000:
            errors.append(f"{rf.name} exceeds 2,000-token cap (~{toks} tokens)")

    # Verify ALL relative links inside SKILL.md and references/*.md exist
    link_re = re.compile(r"(references/[a-zA-Z0-9._-]+\.md|scripts/[a-zA-Z0-9._-]+\.py|assets/[a-zA-Z0-9._-]+)")
    for md_file in [skill_md_path, *ref_files]:
        md_txt = md_file.read_text(encoding="utf-8")
        for link in link_re.findall(md_txt):
            if "*" in link or "<" in link or "0X-" in link:
                continue
            if not (SKILL_DIR / link).exists():
                errors.append(f"Broken reference in {md_file.name}: {link}")

    # Forbidden git commands across ALL files inside skills/agent-loops/
    for p in sorted(SKILL_DIR.rglob("*")):
        if not p.is_file() or p.suffix not in (".md", ".py", ".sh", ".json"):
            continue
        rel = p.relative_to(ROOT).as_posix()
        txt = p.read_text(encoding="utf-8")
        for gname, grex in FORBIDDEN_GIT_PATTERNS:
            if grex.search(txt):
                errors.append(f"Forbidden destructive git command ({gname}) in {rel}")
        # Vendor neutrality inside SKILL.md, references/*.md, and core scripts/*.py
        if p == skill_md_path or p.parent == SKILL_DIR / "references":
            for vname, vrex in VENDOR_PATTERNS:
                if vrex.search(txt):
                    errors.append(f"Vendor-specific reference ({vname}) in core file {rel}")
        if p.parent == SKILL_DIR / "scripts":
            # Scripts may reference generic 'adapters/runners.json' or instruction file detection in detect-capabilities.py
            if p.name != "detect-capabilities.py":
                for vname, vrex in VENDOR_PATTERNS:
                    if vrex.search(txt):
                        errors.append(f"Vendor-specific reference ({vname}) in core script {rel}")

    # Validate JSON files across repo
    for jp in list((SKILL_DIR / "assets").glob("*.json")) + [ROOT / "adapters" / "runners.json", ROOT / "evals" / "tier2_routing_eval.json"]:
        if jp.exists():
            try:
                json.loads(jp.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"Invalid JSON in {jp.relative_to(ROOT)}: {exc}")

    # Syntax-compile all Python scripts
    for pyf in sorted((SKILL_DIR / "scripts").glob("*.py")):
        try:
            compile(pyf.read_text(encoding="utf-8"), str(pyf), "exec")
        except SyntaxError as exc:
            errors.append(f"Python syntax error in {pyf.name}: {exc}")

    report = {"status": "PASS" if not errors else "FAIL", "stats": stats, "errors": errors}
    print(json.dumps(report, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
