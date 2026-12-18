#!/usr/bin/env python3
"""
External Git worktree manager for parallel/isolated loops (Families 1, 2, 3, 5).
Places worktrees OUTSIDE the repository tree ($TMPDIR/agent-loops-wt/<repo-hash>-<id>)
by default. Enforces safe task-id validation and strict merge invariants:
  1. Valid verify-receipt.py PASS receipt matching wt_path
  2. Clean working tree in wt_path (no uncommitted verified edits dropped!)
  3. wt_path HEAD == branch ref == receipt.workspace.git_head (no branch-swap bypass!)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def run_git(args: list[str], cwd: Path) -> tuple[int, str, str]:
    res = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=str(cwd), capture_output=True, text=True, timeout=30)
    return res.returncode, res.stdout.strip(), res.stderr.strip()


def default_wt_root(repo: Path) -> Path:
    repo_hash = hashlib.sha256(str(repo.resolve()).encode("utf-8")).hexdigest()[:10]
    return Path(tempfile.gettempdir()) / "agent-loops-wt" / repo_hash


def main() -> int:
    parser = argparse.ArgumentParser(description="External git worktree manager for agent-loops.")
    parser.add_argument("--cwd", default=".", help="Main repository directory")
    parser.add_argument("--worktree-root", default="", help="Override external worktree base directory")
    sub = parser.add_subparsers(dest="action", required=True)

    p_create = sub.add_parser("create", help="Create an isolated external worktree & branch")
    p_create.add_argument("--task-id", required=True, help="Safe slug (^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$)")
    p_create.add_argument("--base-ref", default="HEAD", help="Git ref to branch from")

    sub.add_parser("list", help="List active worktrees")

    p_merge = sub.add_parser("merge", help="Merge a worktree branch ONLY after verifying its receipt & commit parity")
    p_merge.add_argument("--branch", required=True)
    p_merge.add_argument("--receipt", required=True, help="Path to verify-receipt.py PASS receipt")
    p_merge.add_argument("--wt-path", required=True, help="Worktree path to verify receipt against")

    p_clean = sub.add_parser("cleanup", help="Remove a worktree cleanly")
    p_clean.add_argument("--wt-path", required=True)
    p_clean.add_argument("--branch", default="", help="Optional branch to delete after removal")

    args = parser.parse_args()
    cwd = Path(args.cwd).resolve()
    rc, inside, _ = run_git(["rev-parse", "--is-inside-work-tree"], cwd)
    if rc != 0 or inside != "true":
        print(json.dumps({"status": "NOT_A_GIT_REPO", "cwd": str(cwd)}))
        return 4

    wt_root = Path(args.worktree_root).resolve() if args.worktree_root else default_wt_root(cwd)

    if args.action == "create":
        if not SAFE_ID_RE.match(args.task_id):
            print(json.dumps({"status": "CONFIG_ERROR", "error": f"Invalid --task-id '{args.task_id}'"}))
            return 4
        wt_root.mkdir(parents=True, exist_ok=True)
        branch = f"loop/{args.task_id}"
        wt_path = wt_root / args.task_id
        rc_c, out, err = run_git(["worktree", "add", "-b", branch, str(wt_path), args.base_ref], cwd)
        if rc_c != 0:
            print(json.dumps({"status": "ERROR", "error": err or out}))
            return 4
        print(json.dumps({"status": "CREATED", "branch": branch, "worktree_path": str(wt_path)}, indent=2))
        return 0

    if args.action == "list":
        rc_l, out, err = run_git(["worktree", "list", "--porcelain"], cwd)
        if rc_l != 0:
            print(json.dumps({"status": "ERROR", "error": err}))
            return 4
        entries = [blk.splitlines() for blk in out.split("\n\n") if blk.strip()]
        print(json.dumps({"status": "OK", "worktrees": entries}, indent=2))
        return 0

    if args.action == "merge":
        wt_path = Path(args.wt_path).resolve()
        receipt_path = Path(args.receipt).resolve()
        if not receipt_path.exists():
            print(json.dumps({"status": "MERGE_BLOCKED_MISSING_RECEIPT"}))
            return 1

        # 1. Verify receipt matches worktree
        verifier = Path(__file__).resolve().parent / "verify-receipt.py"
        v_res = subprocess.run(
            [sys.executable, str(verifier), "verify", "--cwd", str(wt_path), "--receipt", str(receipt_path)],
            capture_output=True, text=True, timeout=30,
        )
        if v_res.returncode != 0:
            print(json.dumps({"status": "MERGE_BLOCKED_INVALID_RECEIPT", "verifier_output": v_res.stdout.strip()}))
            return 1

        # 2. Require clean worktree (excluding .agent-loops/) so verified edits are committed, not dropped
        _, st_out, _ = run_git(["status", "--porcelain"], wt_path)
        dirty = [ln for ln in st_out.splitlines() if ln.strip() and not ln[3:].strip().startswith(".agent-loops/")]
        if dirty:
            print(json.dumps({"status": "MERGE_BLOCKED_UNCOMMITTED_WORKTREE", "dirty_files": dirty}))
            return 1

        # 3. Require exact SHA parity: wt HEAD == branch ref == receipt git_head
        receipt_data = json.loads(receipt_path.read_text(encoding="utf-8"))
        rc_wh, wt_head, _ = run_git(["rev-parse", "HEAD"], wt_path)
        rc_bh, br_head, _ = run_git(["rev-parse", args.branch], cwd)
        rcpt_head = receipt_data.get("workspace", {}).get("git_head")
        if rc_wh != 0 or rc_bh != 0 or not (wt_head == br_head == rcpt_head):
            print(json.dumps({
                "status": "MERGE_BLOCKED_BRANCH_MISMATCH",
                "worktree_head": wt_head,
                "branch_head": br_head,
                "receipt_head": rcpt_head,
            }, indent=2))
            return 1

        rc_m, out, err = run_git(["merge", "--no-ff", args.branch, "-m", f"merge({args.branch}): verified by agent-loops receipt"], cwd)
        if rc_m != 0:
            print(json.dumps({"status": "MERGE_CONFLICT", "error": err or out}))
            return 1
        print(json.dumps({"status": "MERGED", "branch": args.branch, "commit": br_head}, indent=2))
        return 0

    if args.action == "cleanup":
        rc_r, out, err = run_git(["worktree", "remove", args.wt_path], cwd)
        if rc_r != 0:
            print(json.dumps({"status": "ERROR", "error": err or out}))
            return 4
        if args.branch:
            run_git(["branch", "-d", args.branch], cwd)
        print(json.dumps({"status": "CLEANED", "worktree_path": args.wt_path}))
        return 0

    return 4


if __name__ == "__main__":
    sys.exit(main())
