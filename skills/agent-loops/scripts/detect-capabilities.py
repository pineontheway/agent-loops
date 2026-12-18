#!/usr/bin/env python3
"""
Probe runtime environment, Git/worktree state, local test/build runners, and
optional headless runner presets to compute Harness Tier (T0-T3) and Critic Tier (C1-C3).
100% Python 3.9+ stdlib, zero external dependencies, vendor-neutral core.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def run_git(args: list[str], cwd: Path) -> tuple[int, str]:
    try:
        res = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=8,
        )
        return res.returncode, res.stdout.strip()
    except Exception:
        return 1, ""


def detect_project_runners(cwd: Path) -> dict[str, list[str]]:
    detected: dict[str, list[str]] = {"test": [], "typecheck": [], "lint": [], "build": []}
    pkg = cwd / "package.json"
    if pkg.exists():
        try:
            scripts = json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {})
            for key in ("test", "test:unit"):
                if key in scripts:
                    detected["test"].append(f"npm run {key}")
            for key in ("typecheck", "type-check", "tsc"):
                if key in scripts:
                    detected["typecheck"].append(f"npm run {key}")
            if "lint" in scripts:
                detected["lint"].append("npm run lint")
            if "build" in scripts:
                detected["build"].append("npm run build")
        except Exception:
            pass
    if (cwd / "pyproject.toml").exists() or (cwd / "pytest.ini").exists():
        if shutil.which("pytest"):
            detected["test"].append("pytest")
        else:
            detected["test"].append("python3 -m unittest")
    elif (cwd / "tests").is_dir() or (cwd / "evals").is_dir():
        test_dir = "tests" if (cwd / "tests").is_dir() else "evals"
        if list((cwd / test_dir).glob("*test*.py")):
            detected["test"].append(f"python3 -m unittest discover -s {test_dir} -p '*test*.py'")
    if (cwd / "Cargo.toml").exists():
        detected["test"].append("cargo test")
        detected["build"].append("cargo build")
    if (cwd / "go.mod").exists():
        detected["test"].append("go test ./...")
        detected["build"].append("go build ./...")
    if (cwd / "Makefile").exists():
        detected["build"].append("make")
    return detected


def probe_headless_runners(runners_file: Path | None) -> list[str]:
    if not runners_file or not runners_file.exists():
        return []
    try:
        data = json.loads(runners_file.read_text(encoding="utf-8"))
        found = []
        for name, cfg in data.get("runners", {}).items():
            binary = cfg.get("binary", "")
            if binary and shutil.which(binary):
                found.append(name)
        return found
    except Exception:
        return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe runtime capabilities for agent-loops.")
    parser.add_argument("--cwd", default=".", help="Workspace directory to inspect")
    parser.add_argument("--runners-file", default="", help="Optional path to adapters/runners.json")
    parser.add_argument("--native-subagent", action="store_true", help="Caller has native subagent tool")
    parser.add_argument("--native-browser", action="store_true", help="Caller has native browser tool")
    parser.add_argument("--json", action="store_true", help="Emit JSON output (default)")
    args = parser.parse_args()

    cwd = Path(args.cwd).resolve()
    git_bin = shutil.which("git")
    in_git = False
    dirty_files: list[str] = []
    worktree_ok = False
    branch = None
    git_exclude_path = None

    if git_bin:
        rc, inside = run_git(["rev-parse", "--is-inside-work-tree"], cwd)
        in_git = rc == 0 and inside == "true"
        if in_git:
            rc_s, status_out = run_git(["status", "--porcelain"], cwd)
            if rc_s == 0 and status_out:
                dirty_files = [line for line in status_out.splitlines() if line.strip()]
            rc_b, b_out = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd)
            branch = b_out if rc_b == 0 else None
            rc_w, _ = run_git(["worktree", "list"], cwd)
            worktree_ok = rc_w == 0
            rc_e, ex_out = run_git(["rev-parse", "--git-path", "info/exclude"], cwd)
            git_exclude_path = str((cwd / ex_out).resolve()) if rc_e == 0 and ex_out else None

    runners_path = Path(args.runners_file).resolve() if args.runners_file else None
    if runners_path is None:
        skill_root = Path(__file__).resolve().parent.parent
        for cand in (skill_root / ".adapters-runners.json", skill_root.parent.parent / "adapters" / "runners.json"):
            if cand.exists():
                runners_path = cand
                break

    headless_runners = probe_headless_runners(runners_path)
    has_playwright = bool(shutil.which("playwright"))

    c_shell = True
    c_git_wt = in_git and worktree_ok
    c_subagent = "native" if args.native_subagent else ("cli-headless" if headless_runners else "none")
    c_browser = "native" if args.native_browser else ("playwright-cli" if has_playwright else "none")

    if c_subagent == "native":
        harness_tier = "T3"
        critic_tier = "C1"
    elif c_subagent == "cli-headless":
        harness_tier = "T2"
        critic_tier = "C1"
    else:
        harness_tier = "T1"
        critic_tier = "C2"

    instruction_files = [
        name for name in ("AGENTS.md", "GEMINI.md", "CLAUDE.md", ".cursorrules")
        if (cwd / name).exists()
    ]

    result: dict[str, Any] = {
        "os": platform.system().lower(),
        "python": platform.python_version(),
        "cwd": str(cwd),
        "git": {
            "in_repo": in_git,
            "branch": branch,
            "dirty": len(dirty_files) > 0,
            "dirty_count": len(dirty_files),
            "worktree_supported": worktree_ok,
            "info_exclude_path": git_exclude_path,
        },
        "capabilities": {
            "C_SHELL": c_shell,
            "C_GIT_WT": c_git_wt,
            "C_SUBAGENT": c_subagent,
            "C_BROWSER": c_browser,
        },
        "harness_tier": harness_tier,
        "critic_tier": critic_tier,
        "headless_runners": headless_runners,
        "instruction_files": instruction_files,
        "detected_runners": detect_project_runners(cwd),
    }

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
