#!/usr/bin/env python3
"""
Cross-platform atomic state & queue manager for agent-loops.
Uses O_CREAT|O_EXCL lockfiles + os.replace (works identically on Linux, macOS, Windows;
no POSIX-only fcntl). Enforces bounded state.json size and failed_hypotheses tracking.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


@contextmanager
def file_lock(target: Path, timeout_sec: float = 10.0, stale_sec: float = 60.0) -> Iterator[None]:
    lock_path = target.with_suffix(target.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_sec
    fd = None
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()}:{time.time()}\n".encode("utf-8"))
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - lock_path.stat().st_mtime > stale_sec:
                    lock_path.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Could not acquire lock: {lock_path}")
            time.sleep(0.05)
    try:
        yield
    finally:
        lock_path.unlink(missing_ok=True)


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Atomic state.json & prd-queue.json manager.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize bounded state.json")
    p_init.add_argument("--state", required=True)
    p_init.add_argument("--run-id", required=True)
    p_init.add_argument("--goal", required=True)
    p_init.add_argument("--family", required=True, choices=["F0", "F1", "F2", "F3", "F4", "F5"])
    p_init.add_argument("--harness-tier", default="T1", choices=["T0", "T1", "T2", "T3"])
    p_init.add_argument("--critic-tier", default="N/A", choices=["C1", "C2", "C3", "N/A"])
    p_init.add_argument("--max-iterations", type=int, default=5)
    p_init.add_argument("--no-progress-limit", type=int, default=2)
    p_init.add_argument("--mutable-scope", action="append", default=[])
    p_init.add_argument("--immutable-oracle", action="append", default=[])

    p_rec = sub.add_parser("record", help="Record an iteration result & check circuit breakers")
    p_rec.add_argument("--state", required=True)
    p_rec.add_argument("--progress", action="store_true", help="Iteration made measurable progress")
    p_rec.add_argument("--failed-hypothesis", default="", help="1-line post-mortem lesson to prevent repeats")
    p_rec.add_argument("--error-signature", default="", help="Normalized error hash")
    p_rec.add_argument("--best-commit", default="")
    p_rec.add_argument("--best-metric", type=float, default=None)
    p_rec.add_argument("--next-action", default="")
    p_rec.add_argument("--status", default="")

    p_qnext = sub.add_parser("queue-next", help="Atomically claim the next pending story from prd-queue.json")
    p_qnext.add_argument("--queue", required=True)

    p_qdone = sub.add_parser("queue-complete", help="Mark a story done with verified receipt & commit")
    p_qdone.add_argument("--queue", required=True)
    p_qdone.add_argument("--story-id", required=True)
    p_qdone.add_argument("--receipt", required=True)
    p_qdone.add_argument("--commit", default="")

    p_qfail = sub.add_parser("queue-fail", help="Record a failed story attempt")
    p_qfail.add_argument("--queue", required=True)
    p_qfail.add_argument("--story-id", required=True)
    p_qfail.add_argument("--reason", default="verification failed")

    args = parser.parse_args()

    if args.cmd == "init":
        sp = Path(args.state).resolve()
        data = {
            "run_id": args.run_id,
            "goal": args.goal[:280],
            "loop_family": args.family,
            "harness_tier": args.harness_tier,
            "critic_tier": args.critic_tier,
            "mutable_scope": args.mutable_scope,
            "immutable_oracle": args.immutable_oracle,
            "iteration": 0,
            "max_iterations": args.max_iterations,
            "no_progress_streak": 0,
            "no_progress_limit": args.no_progress_limit,
            "best_commit": None,
            "best_metric": None,
            "last_error_signature": None,
            "status": "RUNNING",
            "failed_hypotheses": [],
            "open_blockers": [],
            "next_action": "Run Iter 0 baseline preflight",
        }
        with file_lock(sp):
            atomic_write_json(sp, data)
        print(json.dumps(data, indent=2))
        return 0

    if args.cmd == "record":
        sp = Path(args.state).resolve()
        with file_lock(sp):
            data = json.loads(sp.read_text(encoding="utf-8"))
            data["iteration"] = int(data.get("iteration", 0)) + 1
            if args.progress:
                data["no_progress_streak"] = 0
                data["last_error_signature"] = None
            else:
                data["no_progress_streak"] = int(data.get("no_progress_streak", 0)) + 1
                if args.error_signature:
                    data["last_error_signature"] = args.error_signature
            if args.failed_hypothesis:
                fh = list(data.get("failed_hypotheses", []))
                entry = args.failed_hypothesis.strip()[:200]
                if entry and entry not in fh:
                    fh.append(entry)
                data["failed_hypotheses"] = fh[-20:]
            if args.best_commit:
                data["best_commit"] = args.best_commit
            if args.best_metric is not None:
                data["best_metric"] = args.best_metric
            if args.next_action:
                data["next_action"] = args.next_action[:240]

            rc = 0
            if args.status:
                data["status"] = args.status
            elif data["no_progress_streak"] >= int(data.get("no_progress_limit", 2)):
                data["status"] = "CIRCUIT_BREAKER_HALT"
                rc = 3
            elif data["iteration"] >= int(data.get("max_iterations", 5)):
                data["status"] = "BUDGET_EXHAUSTED"
                rc = 2

            atomic_write_json(sp, data)
        print(json.dumps(data, indent=2))
        return rc

    if args.cmd == "queue-next":
        qp = Path(args.queue).resolve()
        with file_lock(qp):
            q = json.loads(qp.read_text(encoding="utf-8"))
            chosen = None
            for s in q.get("stories", []):
                if s.get("status") == "pending":
                    s["status"] = "in_progress"
                    s["attempts"] = int(s.get("attempts", 0)) + 1
                    chosen = s
                    break
            atomic_write_json(qp, q)
        if chosen is None:
            print(json.dumps({"status": "QUEUE_EMPTY", "story": None}))
            return 0
        print(json.dumps({"status": "CLAIMED", "story": chosen}, indent=2))
        return 0

    if args.cmd == "queue-complete":
        qp = Path(args.queue).resolve()
        with file_lock(qp):
            q = json.loads(qp.read_text(encoding="utf-8"))
            found = False
            for s in q.get("stories", []):
                if s.get("id") == args.story_id:
                    s["status"] = "done"
                    s["receipt"] = args.receipt
                    if args.commit:
                        s["commit"] = args.commit
                    found = True
                    break
            if not found:
                print(json.dumps({"status": "ERROR", "error": f"Story not found: {args.story_id}"}))
                return 4
            atomic_write_json(qp, q)
        print(json.dumps({"status": "COMPLETED", "story_id": args.story_id}))
        return 0

    if args.cmd == "queue-fail":
        qp = Path(args.queue).resolve()
        with file_lock(qp):
            q = json.loads(qp.read_text(encoding="utf-8"))
            target = None
            for s in q.get("stories", []):
                if s.get("id") == args.story_id:
                    target = s
                    max_a = int(s.get("max_attempts", 2))
                    if int(s.get("attempts", 0)) >= max_a:
                        s["status"] = "failed"
                    else:
                        s["status"] = "pending"
                    s["last_error"] = args.reason[:200]
                    break
            if not target:
                print(json.dumps({"status": "ERROR", "error": f"Story not found: {args.story_id}"}))
                return 4
            atomic_write_json(qp, q)
        print(json.dumps({"status": target["status"].upper(), "story_id": args.story_id, "attempts": target["attempts"]}))
        return 3 if target["status"] == "failed" else 1

    return 4


if __name__ == "__main__":
    sys.exit(main())
