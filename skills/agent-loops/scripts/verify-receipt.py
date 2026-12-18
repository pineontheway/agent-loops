#!/usr/bin/env python3
"""
Cryptographic workspace receipt generator & verifier.
Eliminates hallucinated verification, enforces IMMUTABLE_ORACLE integrity across
unstaged, staged, and untracked files (including unborn HEAD), and runs diff-only
anti-cheese checks on newly added tracked + untracked lines.
Works in both Git repos and Non-Git directories (SHA-256 filesystem tree fallback).

Exit codes:
  0 = Receipt generated/verified cleanly
  1 = Verification failed (tree drift, oracle tampering, anti-cheese hit, or failed gate)
  4 = Usage / environment error
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

CHEESE_PATTERNS = [
    ("test_skip", re.compile(r"\b(it|test|describe)\.(skip|only)\s*\(")),
    ("pytest_skip", re.compile(r"@pytest\.mark\.skip")),
    ("ts_ignore", re.compile(r"@ts-(ignore|nocheck)")),
    ("eslint_disable", re.compile(r"eslint-disable")),
    ("noqa_disable", re.compile(r"#\s*noqa\b")),
]

ASSERTION_RE = re.compile(r"\b(assert|expect|assertEqual|assertTrue|assertFalse|assertRaises)\b")


def run_git(args: list[str], cwd: Path) -> tuple[int, str]:
    try:
        res = subprocess.run(
            ["git", "-c", "core.quotepath=false", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=10,
        )
        return res.returncode, res.stdout
    except Exception:
        return 1, ""


def is_git_repo(cwd: Path) -> bool:
    rc, out = run_git(["rev-parse", "--is-inside-work-tree"], cwd)
    return rc == 0 and out.strip() == "true"


def hash_filesystem_tree(cwd: Path, ignore_prefixes: tuple[str, ...] = (".git/", ".agent-loops/", "node_modules/", "__pycache__/")) -> str:
    h = hashlib.sha256()
    for path in sorted(cwd.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(cwd).as_posix()
        if any(rel.startswith(p) for p in ignore_prefixes):
            continue
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(path.read_bytes())
        h.update(b"\x00")
    return h.hexdigest()


def compute_workspace_fingerprint(cwd: Path) -> dict[str, Any]:
    if is_git_repo(cwd):
        rc_h, head = run_git(["rev-parse", "HEAD"], cwd)
        head_sha = head.strip() if rc_h == 0 else "UNBORN"
        _, diff_unstaged = run_git(["diff", "--binary"], cwd)
        _, diff_staged = run_git(["diff", "--cached", "--binary"], cwd)
        _, untracked = run_git(["ls-files", "--others", "--exclude-standard"], cwd)
        untracked_files = sorted(u for u in untracked.splitlines() if u and not u.startswith(".agent-loops/"))
        h = hashlib.sha256()
        h.update(head_sha.encode("utf-8"))
        h.update(b"\x00")
        h.update(diff_staged.encode("utf-8", errors="replace"))
        h.update(b"\x00")
        h.update(diff_unstaged.encode("utf-8", errors="replace"))
        for uf in untracked_files:
            p = cwd / uf
            if p.is_file():
                h.update(b"\x00")
                h.update(uf.encode("utf-8"))
                h.update(b"\x00")
                h.update(p.read_bytes())
        return {
            "mode": "git",
            "git_head": head_sha,
            "tree_hash": h.hexdigest(),
            "untracked_count": len(untracked_files),
        }
    return {
        "mode": "filesystem",
        "git_head": None,
        "tree_hash": hash_filesystem_tree(cwd),
        "untracked_count": 0,
    }


def matches_pattern(rel_path: str, patterns: list[str]) -> bool:
    for pat in patterns:
        norm = pat.strip().rstrip("/")
        if not norm:
            continue
        if rel_path == norm or rel_path.startswith(norm + "/") or fnmatch.fnmatch(rel_path, norm):
            return True
    return False


def scan_added_lines(file_label: str, lines: list[str], cheese_flags: list[dict[str, str]]) -> int:
    added_asserts = 0
    for content in lines:
        if ASSERTION_RE.search(content):
            added_asserts += 1
        for cname, cregex in CHEESE_PATTERNS:
            if cregex.search(content):
                cheese_flags.append({"file": file_label, "rule": cname, "line": content.strip()[:120]})
    return added_asserts


def check_oracle_and_cheese(cwd: Path, base_ref: str, immutable_oracle: list[str]) -> dict[str, Any]:
    if not is_git_repo(cwd):
        return {"changed_files": [], "oracle_violations": [], "cheese_flags": [], "net_assertion_delta": 0}

    rc_b, _ = run_git(["rev-parse", "--verify", base_ref], cwd)
    changed_set: set[str] = set()
    diff_chunks: list[str] = []

    if rc_b == 0:
        for d_args in (["diff", "--name-only", base_ref], ["diff", "--cached", "--name-only", base_ref]):
            _, out = run_git(d_args, cwd)
            for ln in out.splitlines():
                if ln.strip() and not ln.startswith(".agent-loops/"):
                    changed_set.add(ln.strip())
        _, d_wt = run_git(["diff", "-U0", base_ref], cwd)
        _, d_idx = run_git(["diff", "--cached", "-U0", base_ref], cwd)
        diff_chunks.extend([d_wt, d_idx])
    else:
        # Unborn HEAD: strip 3-char porcelain prefix cleanly & inspect staged diff
        _, st_out = run_git(["status", "--porcelain"], cwd)
        for ln in st_out.splitlines():
            if len(ln) > 3:
                rel = ln[3:].strip()
                if " -> " in rel:
                    rel = rel.split(" -> ", 1)[1].strip()
                if rel and not rel.startswith(".agent-loops/"):
                    changed_set.add(rel)
        _, d_idx = run_git(["diff", "--cached", "-U0"], cwd)
        diff_chunks.append(d_idx)

    # Always include untracked files (catches untracked oracle overrides like tests/conftest.py)
    _, u_out = run_git(["ls-files", "--others", "--exclude-standard"], cwd)
    untracked_files = sorted(u for u in u_out.splitlines() if u and not u.startswith(".agent-loops/"))
    changed_set.update(untracked_files)

    changed = sorted(changed_set)
    oracle_violations = [f for f in changed if matches_pattern(f, immutable_oracle)]

    cheese_flags: list[dict[str, str]] = []
    seen_cheese: set[tuple[str, str, str]] = set()
    added_asserts = 0
    removed_asserts = 0

    for diff_text in diff_chunks:
        current_file = ""
        for line in diff_text.splitlines():
            if line.startswith("+++ b/"):
                current_file = line[6:]
                continue
            if line.startswith("+") and not line.startswith("+++"):
                content = line[1:]
                if ASSERTION_RE.search(content):
                    added_asserts += 1
                for cname, cregex in CHEESE_PATTERNS:
                    if cregex.search(content):
                        key = (current_file, cname, content.strip()[:120])
                        if key not in seen_cheese:
                            seen_cheese.add(key)
                            cheese_flags.append({"file": key[0], "rule": key[1], "line": key[2]})
            elif line.startswith("-") and not line.startswith("---"):
                if ASSERTION_RE.search(line[1:]):
                    removed_asserts += 1

    # Also scan newly created untracked text files for anti-cheese patterns
    for uf in untracked_files:
        p = cwd / uf
        if p.is_file() and p.stat().st_size <= 512_000:
            try:
                text = p.read_text(encoding="utf-8")
                before_len = len(cheese_flags)
                added_asserts += scan_added_lines(uf, text.splitlines(), cheese_flags)
                # Deduplicate any overlap
                deduped = []
                for item in cheese_flags[before_len:]:
                    key = (item["file"], item["rule"], item["line"])
                    if key not in seen_cheese:
                        seen_cheese.add(key)
                        deduped.append(item)
                cheese_flags = cheese_flags[:before_len] + deduped
            except UnicodeDecodeError:
                pass

    return {
        "changed_files": changed,
        "oracle_violations": oracle_violations,
        "cheese_flags": cheese_flags,
        "net_assertion_delta": added_asserts - removed_asserts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or verify a cryptographic loop verification receipt.")
    sub = parser.add_subparsers(dest="action", required=True)

    p_gen = sub.add_parser("generate", help="Generate a receipt from backpressure output & workspace state")
    p_gen.add_argument("--cwd", default=".", help="Workspace directory")
    p_gen.add_argument("--out", required=True, help="Output receipt.json path")
    p_gen.add_argument("--backpressure-json", default="", help="Optional path to backpressure-run.py JSON output")
    p_gen.add_argument("--base-ref", default="HEAD", help="Git ref to diff against for oracle/cheese checks")
    p_gen.add_argument("--immutable-oracle", action="append", default=[], help="Immutable oracle path/glob (repeatable)")
    p_gen.add_argument("--allow-cheese", action="store_true", help="Do not fail on anti-cheese flags (still logged)")

    p_ver = sub.add_parser("verify", help="Verify an existing receipt matches current workspace & passed gates")
    p_ver.add_argument("--cwd", default=".", help="Workspace directory")
    p_ver.add_argument("--receipt", required=True, help="Path to receipt.json")

    args = parser.parse_args()
    cwd = Path(args.cwd).resolve()

    if args.action == "generate":
        fp = compute_workspace_fingerprint(cwd)
        audit = check_oracle_and_cheese(cwd, args.base_ref, args.immutable_oracle)

        bp_passed = True
        bp_summary: dict[str, Any] = {}
        if args.backpressure_json:
            bp_path = Path(args.backpressure_json)
            if not bp_path.exists():
                print(json.dumps({"status": "ERROR", "error": f"Missing backpressure file: {bp_path}"}))
                return 4
            bp_summary = json.loads(bp_path.read_text(encoding="utf-8"))
            bp_passed = bp_summary.get("status") == "PASS"

        oracle_ok = len(audit["oracle_violations"]) == 0
        cheese_ok = args.allow_cheese or len(audit["cheese_flags"]) == 0
        overall_ok = bp_passed and oracle_ok and cheese_ok

        receipt = {
            "version": "1.0",
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "PASS" if overall_ok else "FAIL",
            "workspace": fp,
            "base_ref": args.base_ref,
            "immutable_oracle": args.immutable_oracle,
            "audit": audit,
            "backpressure_passed": bp_passed,
            "backpressure_gates": [
                {"name": g["name"], "passed": g["passed"], "exit_code": g["exit_code"], "log_sha256": g["log_sha256"]}
                for g in bp_summary.get("gates", [])
            ],
        }
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(receipt, indent=2))
        return 0 if overall_ok else 1

    if args.action == "verify":
        rpath = Path(args.receipt)
        if not rpath.exists():
            print(json.dumps({"status": "ERROR", "error": f"Missing receipt: {rpath}"}))
            return 4
        receipt = json.loads(rpath.read_text(encoding="utf-8"))
        current_fp = compute_workspace_fingerprint(cwd)
        tree_matches = current_fp["tree_hash"] == receipt.get("workspace", {}).get("tree_hash")
        receipt_passed = receipt.get("status") == "PASS"
        ok = tree_matches and receipt_passed
        print(json.dumps({
            "status": "VERIFIED" if ok else "INVALID",
            "receipt_status": receipt.get("status"),
            "tree_matches": tree_matches,
            "expected_tree_hash": receipt.get("workspace", {}).get("tree_hash"),
            "current_tree_hash": current_fp["tree_hash"],
        }, indent=2))
        return 0 if ok else 1

    return 4


if __name__ == "__main__":
    sys.exit(main())
