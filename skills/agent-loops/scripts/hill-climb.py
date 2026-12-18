#!/usr/bin/env python3
"""
Deterministic Hill-Climbing / Metric Optimization Engine (Family 2).
Supports:
  - `baseline`: Iter 0 baseline metric measurement
  - `snapshot`: Mandatory pre-iteration untracked list (& non-git backups)
  - `evaluate`: Enforces IMMUTABLE_ORACLE (tracked, staged & untracked), runs
    correctness guard + median-filtered metric, and performs monotonic scoped
    KEEP (`git commit --only -- <scoped_files>`) or SAFE SCOPED REVERT (handles
    tracked edits, newly staged `A` files, newly created untracked files, AND
    prunes newly emptied subdirectories inside MUTABLE_SCOPE).

Exit codes:
  0 = Baseline captured / snapshot taken / candidate KEPT
  1 = Candidate REVERTED (regression, guard failed, or below min-delta)
  3 = Plateau circuit breaker tripped
  4 = Missing snapshot / oracle tampered / revert error / config error
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def run_cmd(cmd: str, cwd: Path, timeout: int = 120) -> tuple[int, str]:
    try:
        res = subprocess.run(cmd, cwd=str(cwd), shell=True, capture_output=True, text=True, timeout=timeout)
        return res.returncode, (res.stdout or "") + ("\n" + res.stderr if res.stderr else "")
    except subprocess.TimeoutExpired:
        return 124, f"TIMEOUT after {timeout}s"


def run_git(args: list[str], cwd: Path) -> tuple[int, str, str]:
    try:
        res = subprocess.run(
            ["git", "-c", "core.quotepath=false", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=10,
        )
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except Exception as exc:
        return 1, "", str(exc)


def is_git_repo(cwd: Path) -> bool:
    rc, out, _ = run_git(["rev-parse", "--is-inside-work-tree"], cwd)
    return rc == 0 and out == "true"


def matches_any(rel_path: str, patterns: list[str]) -> bool:
    for pat in patterns:
        norm = pat.strip().rstrip("/")
        if not norm:
            continue
        if rel_path == norm or rel_path.startswith(norm + "/") or fnmatch.fnmatch(rel_path, norm):
            return True
    return False


def list_untracked_in_scope(cwd: Path, mutable_scope: list[str]) -> list[str]:
    if is_git_repo(cwd):
        _, out, _ = run_git(["ls-files", "--others", "--exclude-standard"], cwd)
        files = [f for f in out.splitlines() if f and not f.startswith(".agent-loops/")]
    else:
        files = [
            p.relative_to(cwd).as_posix()
            for p in cwd.rglob("*")
            if p.is_file() and not p.relative_to(cwd).as_posix().startswith((".git/", ".agent-loops/"))
        ]
    return sorted(f for f in files if (not mutable_scope or matches_any(f, mutable_scope)))


def all_changed_paths(cwd: Path) -> list[str]:
    """Union of unstaged, staged, and untracked paths (catches untracked/staged oracle edits)."""
    if not is_git_repo(cwd):
        return []
    paths: set[str] = set()
    for args in (["diff", "--name-only", "HEAD"], ["diff", "--cached", "--name-only", "HEAD"], ["ls-files", "--others", "--exclude-standard"]):
        rc, out, _ = run_git(args, cwd)
        if rc == 0:
            for ln in out.splitlines():
                if ln and not ln.startswith(".agent-loops/"):
                    paths.add(ln)
    return sorted(paths)


def prune_empty_parents(file_path: Path, stop_root: Path) -> None:
    cur = file_path.parent
    stop_res = stop_root.resolve()
    while cur.resolve() != stop_res and str(cur.resolve()).startswith(str(stop_res)):
        try:
            cur.rmdir()
            cur = cur.parent
        except OSError:
            break


def measure_metric(metric_cmd: str, metric_regex: str, repeats: int, cwd: Path, timeout: int) -> tuple[bool, float | None, list[float], str]:
    pattern = re.compile(metric_regex)
    samples: list[float] = []
    for _ in range(max(1, repeats)):
        rc, out = run_cmd(metric_cmd, cwd, timeout=timeout)
        if rc != 0:
            return False, None, samples, f"Metric command exited {rc}: {out.strip()[-200:]}"
        m = pattern.search(out)
        if not m:
            return False, None, samples, f"Metric regex '{metric_regex}' did not match output: {out.strip()[-200:]}"
        samples.append(float(m.group(1)))
    return True, float(statistics.median(samples)), samples, ""


def scoped_revert(cwd: Path, mutable_scope: list[str], pre_untracked: list[str], backup_dir: Path | None) -> tuple[bool, dict[str, Any]]:
    reverted_tracked: list[str] = []
    removed_new_files: list[str] = []
    errors: list[str] = []
    pre_set = set(pre_untracked)

    if is_git_repo(cwd):
        # Identify files newly added to index (`A`) vs tracked in HEAD
        _, cached_ns, _ = run_git(["diff", "--cached", "--name-status", "HEAD"], cwd)
        newly_staged: list[str] = []
        for ln in cached_ns.splitlines():
            parts = ln.split("\t")
            if len(parts) >= 2 and parts[0].startswith("A"):
                rel = parts[-1]
                if not mutable_scope or matches_any(rel, mutable_scope):
                    newly_staged.append(rel)

        # Unstage newly added files first so git restore --source=HEAD never fails with exit 128
        if newly_staged:
            rc_u, _, err_u = run_git(["reset", "--", *newly_staged], cwd)
            if rc_u != 0:
                errors.append(f"git reset newly staged failed: {err_u}")

        # Now find tracked files differing from HEAD inside mutable_scope
        _, tracked_out, _ = run_git(["diff", "--name-only", "HEAD"], cwd)
        _, staged_out, _ = run_git(["diff", "--cached", "--name-only", "HEAD"], cwd)
        tracked_changed = sorted({
            f for f in (tracked_out.splitlines() + staged_out.splitlines())
            if f and (not mutable_scope or matches_any(f, mutable_scope)) and f not in newly_staged
        })
        if tracked_changed:
            rc_r, _, err_r = run_git(["restore", "--staged", "--worktree", "--source=HEAD", "--", *tracked_changed], cwd)
            if rc_r != 0:
                errors.append(f"git restore failed: {err_r}")
            else:
                reverted_tracked = tracked_changed

        # Remove ONLY newly created untracked files (including unstaged newly_staged) not in pre_untracked
        now_untracked = list_untracked_in_scope(cwd, mutable_scope)
        for uf in now_untracked:
            if uf not in pre_set:
                target = cwd / uf
                if target.is_file():
                    target.unlink()
                    prune_empty_parents(target, cwd)
                    removed_new_files.append(uf)
    elif backup_dir and backup_dir.exists():
        now_files = list_untracked_in_scope(cwd, mutable_scope)
        for f in now_files:
            if f not in pre_set:
                p = cwd / f
                if p.is_file():
                    p.unlink()
                    prune_empty_parents(p, cwd)
                    removed_new_files.append(f)
        for bfile in backup_dir.rglob("*"):
            if bfile.is_file():
                rel = bfile.relative_to(backup_dir)
                dest = cwd / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bfile, dest)
                reverted_tracked.append(rel.as_posix())

    return len(errors) == 0, {
        "reverted_tracked": reverted_tracked,
        "removed_new_files": removed_new_files,
        "errors": errors,
    }


def append_ledger(ledger_path: Path, row: list[Any]) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    if not ledger_path.exists():
        ledger_path.write_text("timestamp\titeration\tmetric\tdelta_pct\tguard\taction\thypothesis\n", encoding="utf-8")
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in row) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Safe scoped Hill-Climbing engine (Family 2).")
    sub = parser.add_subparsers(dest="action", required=True)

    p_snap = sub.add_parser("snapshot", help="Capture pre-iteration untracked list (& non-git backups)")
    p_snap.add_argument("--cwd", default=".")
    p_snap.add_argument("--run-dir", required=True)
    p_snap.add_argument("--mutable-scope", action="append", default=[])

    p_base = sub.add_parser("baseline", help="Measure Iter 0 baseline metric & correctness guard")
    p_base.add_argument("--cwd", default=".")
    p_base.add_argument("--run-dir", required=True)
    p_base.add_argument("--metric-cmd", required=True)
    p_base.add_argument("--metric-regex", default=r"([-+]?\d+(?:\.\d+)?)")
    p_base.add_argument("--repeats", type=int, default=3)
    p_base.add_argument("--guard-cmd", default="")
    p_base.add_argument("--timeout", type=int, default=120)

    p_eval = sub.add_parser("evaluate", help="Evaluate candidate, enforce guard/oracle, and KEEP or SCOPED REVERT")
    p_eval.add_argument("--cwd", default=".")
    p_eval.add_argument("--run-dir", required=True)
    p_eval.add_argument("--iteration", type=int, required=True)
    p_eval.add_argument("--hypothesis", default="mutation")
    p_eval.add_argument("--metric-cmd", required=True)
    p_eval.add_argument("--metric-regex", default=r"([-+]?\d+(?:\.\d+)?)")
    p_eval.add_argument("--direction", choices=["min", "max"], required=True)
    p_eval.add_argument("--best-metric", type=float, default=None, help="Omit for baseline (iter 0)")
    p_eval.add_argument("--min-delta-pct", "--min-delta", dest="min_delta_pct", type=float, default=1.0, help="Minimum percent improvement to KEEP")
    p_eval.add_argument("--repeats", type=int, default=3)
    p_eval.add_argument("--guard-cmd", default="", help="Correctness command that must exit 0")
    p_eval.add_argument("--mutable-scope", action="append", default=[])
    p_eval.add_argument("--immutable-oracle", action="append", default=[])
    p_eval.add_argument("--plateau-streak", type=int, default=0)
    p_eval.add_argument("--plateau-limit", type=int, default=2)
    p_eval.add_argument("--timeout", type=int, default=120)
    p_eval.add_argument("--auto-commit", action="store_true", help="Commit scoped files on KEEP (git repos only)")

    args = parser.parse_args()
    cwd = Path(args.cwd).resolve()
    run_dir = Path(args.run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    snap_file = run_dir / "pre-iter-snapshot.json"
    backup_dir = run_dir / "backups" / "latest"
    ledger_path = run_dir / "experiment-ledger.tsv"
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    if args.action == "snapshot":
        untracked = list_untracked_in_scope(cwd, args.mutable_scope)
        if not is_git_repo(cwd):
            if backup_dir.exists():
                shutil.rmtree(backup_dir)
            backup_dir.mkdir(parents=True, exist_ok=True)
            for rel in untracked:
                src = cwd / rel
                if src.is_file():
                    dst = backup_dir / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
        snap_file.write_text(json.dumps({"pre_untracked": untracked}, indent=2), encoding="utf-8")
        print(json.dumps({"status": "SNAPSHOT_OK", "count": len(untracked)}))
        return 0

    if args.action == "baseline":
        if args.guard_cmd:
            g_rc, g_out = run_cmd(args.guard_cmd, cwd, timeout=args.timeout)
            if g_rc != 0:
                print(json.dumps({"status": "BASELINE_GUARD_FAIL", "exit_code": g_rc, "tail": g_out.splitlines()[-10:]}, indent=2))
                return 4
        ok, metric, samples, err = measure_metric(args.metric_cmd, args.metric_regex, args.repeats, cwd, args.timeout)
        if not ok or metric is None:
            print(json.dumps({"status": "BASELINE_METRIC_ERROR", "error": err}, indent=2))
            return 4
        append_ledger(ledger_path, [ts, 0, metric, "0.0%", "PASS", "BASELINE", "baseline"])
        print(json.dumps({"status": "BASELINE", "metric": metric, "samples": samples}, indent=2))
        return 0

    # Action: evaluate
    # Require pre-iteration snapshot on mutating evaluations so pre-existing untracked WIP can NEVER be wiped
    if args.best_metric is not None and not snap_file.exists():
        print(json.dumps({"status": "MISSING_SNAPSHOT", "error": "Run 'hill-climb.py snapshot' before mutating evaluate."}))
        return 4
    pre_untracked: list[str] = []
    if snap_file.exists():
        pre_untracked = json.loads(snap_file.read_text(encoding="utf-8")).get("pre_untracked", [])

    # 1. Immutable oracle gate across unstaged, staged, AND untracked paths
    if is_git_repo(cwd) and args.immutable_oracle:
        violations = [f for f in all_changed_paths(cwd) if matches_any(f, args.immutable_oracle)]
        if violations:
            print(json.dumps({"status": "ORACLE_TAMPERED", "violations": violations}, indent=2))
            return 4

    # 2. Correctness guard gate
    if args.guard_cmd:
        g_rc, g_out = run_cmd(args.guard_cmd, cwd, timeout=args.timeout)
        if g_rc != 0:
            rev_ok, rev = scoped_revert(cwd, args.mutable_scope, pre_untracked, backup_dir)
            append_ledger(ledger_path, [ts, args.iteration, "NA", "0.0%", "FAIL", "REVERT_GUARD", args.hypothesis])
            if not rev_ok:
                print(json.dumps({"status": "REVERT_ERROR", "revert": rev}, indent=2))
                return 4
            new_streak = args.plateau_streak + 1
            code = 3 if new_streak >= args.plateau_limit else 1
            print(json.dumps({
                "status": "PLATEAU_HALT" if code == 3 else "REVERTED_GUARD_FAIL",
                "guard_exit_code": g_rc,
                "guard_tail": g_out.splitlines()[-10:],
                "revert": rev,
                "plateau_streak": new_streak,
            }, indent=2))
            return code

    # 3. Measure primary scalar metric
    ok, metric, samples, err = measure_metric(args.metric_cmd, args.metric_regex, args.repeats, cwd, args.timeout)
    if not ok or metric is None:
        rev_ok, rev = scoped_revert(cwd, args.mutable_scope, pre_untracked, backup_dir)
        append_ledger(ledger_path, [ts, args.iteration, "ERR", "0.0%", "PASS", "REVERT_METRIC_ERR", args.hypothesis])
        print(json.dumps({"status": "METRIC_ERROR", "error": err, "revert_ok": rev_ok, "revert": rev}, indent=2))
        return 4

    if args.best_metric is None:
        append_ledger(ledger_path, [ts, args.iteration, metric, "0.0%", "PASS", "BASELINE", args.hypothesis])
        print(json.dumps({"status": "BASELINE", "metric": metric, "samples": samples}, indent=2))
        return 0

    denom = abs(args.best_metric) if abs(args.best_metric) > 1e-12 else 1.0
    improvement_pct = (((args.best_metric - metric) if args.direction == "min" else (metric - args.best_metric)) / denom) * 100.0
    improved = improvement_pct >= args.min_delta_pct

    if improved:
        commit_sha = None
        commit_warning = None
        if args.auto_commit and is_git_repo(cwd):
            # Compute ONLY exact modified tracked files + newly created untracked files inside mutable_scope
            pre_set = set(pre_untracked)
            _, t_wt, _ = run_git(["diff", "--name-only", "HEAD"], cwd)
            _, t_idx, _ = run_git(["diff", "--cached", "--name-only", "HEAD"], cwd)
            new_u = [u for u in list_untracked_in_scope(cwd, args.mutable_scope) if u not in pre_set]
            scoped_files = sorted({
                f for f in (t_wt.splitlines() + t_idx.splitlines() + new_u)
                if f and (not args.mutable_scope or matches_any(f, args.mutable_scope))
            })
            if not scoped_files:
                commit_warning = "No modified scoped files to commit (possible metric jitter)."
            else:
                run_git(["add", "--", *scoped_files], cwd)
                rc_c, _, err_c = run_git(
                    ["commit", "--only", "-m", f"loop(F2): iter {args.iteration} {args.hypothesis} ({metric})", "--", *scoped_files],
                    cwd,
                )
                if rc_c == 0:
                    _, commit_sha, _ = run_git(["rev-parse", "--short", "HEAD"], cwd)
                else:
                    commit_warning = f"Scoped commit failed: {err_c}"
        append_ledger(ledger_path, [ts, args.iteration, metric, f"{improvement_pct:+.2f}%", "PASS", "KEEP", args.hypothesis])
        print(json.dumps({
            "status": "KEPT",
            "metric": metric,
            "previous_best": args.best_metric,
            "improvement_pct": round(improvement_pct, 2),
            "samples": samples,
            "commit": commit_sha,
            "commit_warning": commit_warning,
            "plateau_streak": 0,
        }, indent=2))
        return 0

    rev_ok, rev = scoped_revert(cwd, args.mutable_scope, pre_untracked, backup_dir)
    append_ledger(ledger_path, [ts, args.iteration, metric, f"{improvement_pct:+.2f}%", "PASS", "REVERT", args.hypothesis])
    if not rev_ok:
        print(json.dumps({"status": "REVERT_ERROR", "revert": rev}, indent=2))
        return 4
    new_streak = args.plateau_streak + 1
    code = 3 if new_streak >= args.plateau_limit else 1
    print(json.dumps({
        "status": "PLATEAU_HALT" if code == 3 else "REVERTED",
        "metric": metric,
        "best_metric": args.best_metric,
        "improvement_pct": round(improvement_pct, 2),
        "samples": samples,
        "revert": rev,
        "plateau_streak": new_streak,
    }, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
