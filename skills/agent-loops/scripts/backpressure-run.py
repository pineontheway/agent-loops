#!/usr/bin/env python3
"""
Context-efficient deterministic backpressure verifier.
Runs ordered verification gates with cross-platform subprocess timeouts,
archives full raw logs to .agent-loops/runs/<run-id>/logs/, swallows green noise,
and emits ONLY a compact JSON digest on stdout.

Exit codes:
  0 = All gates passed
  1 = One or more gates failed
  4 = Configuration / environment error
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def ensure_local_git_exclude(cwd: Path) -> None:
    """Safely exclude .agent-loops/ using git rev-parse --git-path info/exclude (worktree-safe)."""
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--git-path", "info/exclude"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return
        exclude_path = Path(res.stdout.strip())
        if not exclude_path.is_absolute():
            exclude_path = cwd / exclude_path
        exclude_path.parent.mkdir(parents=True, exist_ok=True)
        existing = exclude_path.read_text(encoding="utf-8") if exclude_path.exists() else ""
        if ".agent-loops/" not in existing.splitlines():
            sep = "" if (not existing or existing.endswith("\n")) else "\n"
            exclude_path.write_text(f"{existing}{sep}.agent-loops/\n", encoding="utf-8")
    except Exception:
        pass


def parse_gate(raw: str) -> tuple[str, str]:
    if "=" not in raw:
        raise ValueError(f"Gate must be formatted as name=command, got: {raw}")
    name, cmd = raw.split("=", 1)
    name = name.strip()
    cmd = cmd.strip()
    if not name or not cmd:
        raise ValueError(f"Invalid empty gate name or command: {raw}")
    if not SAFE_ID_RE.match(name):
        raise ValueError(f"Unsafe gate name '{name}': must match {SAFE_ID_RE.pattern}")
    return name, cmd


def run_gate(name: str, cmd: str, cwd: Path, timeout_sec: int, log_dir: Path, tail_lines: int) -> dict[str, Any]:
    start = time.monotonic()
    log_file = log_dir / f"{name}.log"
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        exit_code = proc.returncode
        combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        exit_code = 124
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        combined = f"[TIMEOUT after {timeout_sec}s]\n{out}\n{err}"
    except Exception as exc:
        exit_code = 127
        combined = f"[EXEC ERROR] {exc}"

    elapsed_ms = int((time.monotonic() - start) * 1000)
    log_file.write_text(combined, encoding="utf-8")
    log_sha = hashlib.sha256(combined.encode("utf-8")).hexdigest()[:16]

    passed = exit_code == 0 and not timed_out
    lines = [ln for ln in combined.splitlines() if ln.strip()]
    tail = [] if passed else lines[-tail_lines:]
    err_sig = None if passed else hashlib.sha256("\n".join(tail).encode("utf-8")).hexdigest()[:12]

    return {
        "name": name,
        "command": cmd,
        "passed": passed,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "elapsed_ms": elapsed_ms,
        "log_file": str(log_file),
        "log_sha256": log_sha,
        "error_signature": err_sig,
        "failure_tail": tail,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run timeout-bounded backpressure gates with concise JSON output.")
    parser.add_argument("--gate", action="append", required=True, help="Gate in form name=\"command\" (repeatable)")
    parser.add_argument("--cwd", default=".", help="Working directory")
    parser.add_argument("--run-id", default="latest", help="Run identifier for log directory")
    parser.add_argument("--timeout", type=int, default=120, help="Per-gate timeout in seconds")
    parser.add_argument("--tail-lines", type=int, default=15, help="Max failure tail lines emitted per failed gate")
    parser.add_argument("--fail-fast", action="store_true", help="Stop on first failed gate")
    parser.add_argument("--dry-run", action="store_true", help="Print planned gates without executing")
    parser.add_argument("--json", action="store_true", help="Emit JSON output (default)")
    args = parser.parse_args()

    cwd = Path(args.cwd).resolve()
    if not SAFE_ID_RE.match(args.run_id):
        print(json.dumps({"status": "CONFIG_ERROR", "error": f"Unsafe --run-id '{args.run_id}'"}, indent=2))
        return 4
    try:
        gates = [parse_gate(g) for g in args.gate]
    except ValueError as exc:
        print(json.dumps({"status": "CONFIG_ERROR", "error": str(exc)}, indent=2))
        return 4

    if args.dry_run:
        print(json.dumps({"status": "DRY_RUN", "cwd": str(cwd), "gates": [{"name": n, "command": c} for n, c in gates]}, indent=2))
        return 0

    ensure_local_git_exclude(cwd)
    log_dir = cwd / ".agent-loops" / "runs" / args.run_id / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    results = []
    all_passed = True
    for name, cmd in gates:
        res = run_gate(name, cmd, cwd, args.timeout, log_dir, args.tail_lines)
        results.append(res)
        if not res["passed"]:
            all_passed = False
            if args.fail_fast:
                break

    payload = {
        "status": "PASS" if all_passed else "FAIL",
        "run_id": args.run_id,
        "passed_count": sum(1 for r in results if r["passed"]),
        "total_count": len(results),
        "gates": results,
    }
    print(json.dumps(payload, indent=2))
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
