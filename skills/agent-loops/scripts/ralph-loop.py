#!/usr/bin/env python3
"""
100% vendor-neutral Fresh-Context Outer Loop runner (Family 5 / Ralph pattern).
Spawns a clean zero-history session per iteration via a generic --cmd template
(with safely shlex-quoted {prompt_file} + AGENT_LOOPS_PROMPT_FILE env var) or
optional preset loaded from adapters/runners.json.
Enforces max iterations, wall-clock cap, full workspace-fingerprint spin-loop
detection, pre-iteration base-ref oracle checks (even when workers commit), and
timeout-guarded deterministic verification.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def load_verify_module():
    vpath = Path(__file__).resolve().parent / "verify-receipt.py"
    spec = importlib.util.spec_from_file_location("verify_receipt_mod", vpath)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sanitize_id(raw: str) -> str:
    if SAFE_ID_RE.match(raw):
        return raw
    raise ValueError(f"Unsafe story ID '{raw}': must match {SAFE_ID_RE.pattern}")


def substitute_prompt_file(cmd_template: str, prompt_file: Path) -> str:
    quoted = shlex.quote(str(prompt_file))
    out = cmd_template.replace('"{prompt_file}"', quoted).replace("'{prompt_file}'", quoted)
    return out.replace("{prompt_file}", quoted)


def resolve_runner_cmd(cmd_template: str, preset: str, runners_file: str) -> str:
    if cmd_template:
        return cmd_template
    if not preset:
        raise ValueError("Provide either --cmd \"<template with {prompt_file}>\" or --preset <name>.")
    candidates = []
    if runners_file:
        candidates.append(Path(runners_file).resolve())
    else:
        skill_root = Path(__file__).resolve().parent.parent
        candidates.append(skill_root / ".adapters-runners.json")
        candidates.append(skill_root.parent.parent / "adapters" / "runners.json")
    rf = next((p for p in candidates if p.exists()), None)
    if not rf:
        raise ValueError(f"Runners preset file not found (searched: {[str(c) for c in candidates]})")
    data = json.loads(rf.read_text(encoding="utf-8"))
    entry = data.get("runners", {}).get(preset)
    if not entry or not entry.get("cmd_template"):
        raise ValueError(f"Preset '{preset}' not found in {rf}")
    return str(entry["cmd_template"])


def get_git_head(cwd: Path) -> str | None:
    try:
        res = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(cwd), capture_output=True, text=True, timeout=5)
        return res.stdout.strip() if res.returncode == 0 and res.stdout.strip() else None
    except Exception:
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Vendor-neutral fresh-context outer loop driver (Family 5).")
    parser.add_argument("--cwd", default=".", help="Workspace directory")
    parser.add_argument("--queue", required=True, help="Path to prd-queue.json")
    parser.add_argument("--cmd", default="", help="Headless agent command template containing {prompt_file}")
    parser.add_argument("--preset", default="", help="Optional named runner preset from adapters/runners.json")
    parser.add_argument("--runners-file", default="", help="Optional path to adapters/runners.json")
    parser.add_argument("--verify-cmd", default="", help="Override verification command (defaults to queue verify_cmd)")
    parser.add_argument("--max-iters", type=int, default=10)
    parser.add_argument("--max-wall-secs", type=int, default=1800)
    parser.add_argument("--no-progress-limit", type=int, default=2)
    parser.add_argument("--iter-timeout", type=int, default=600)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cwd = Path(args.cwd).resolve()
    queue_path = Path(args.queue).resolve()
    if not queue_path.exists():
        print(json.dumps({"status": "ERROR", "error": f"Missing queue file: {queue_path}"}))
        return 4

    try:
        cmd_template = resolve_runner_cmd(args.cmd, args.preset, args.runners_file)
    except ValueError as exc:
        print(json.dumps({"status": "CONFIG_ERROR", "error": str(exc)}))
        return 4

    if "{prompt_file}" not in cmd_template:
        print(json.dumps({"status": "CONFIG_ERROR", "error": "--cmd template must contain {prompt_file} placeholder."}))
        return 4

    scripts_dir = Path(__file__).resolve().parent
    state_cli = scripts_dir / "loop-state.py"
    receipt_cli = scripts_dir / "verify-receipt.py"
    verify_mod = load_verify_module()
    run_dir = queue_path.parent

    if args.dry_run:
        print(json.dumps({
            "status": "DRY_RUN",
            "cwd": str(cwd),
            "queue": str(queue_path),
            "cmd_template": cmd_template,
            "max_iters": args.max_iters,
            "max_wall_secs": args.max_wall_secs,
        }, indent=2))
        return 0

    start_wall = time.monotonic()
    no_progress_streak = 0
    history: list[dict[str, Any]] = []

    for it in range(1, args.max_iters + 1):
        if time.monotonic() - start_wall > args.max_wall_secs:
            print(json.dumps({"status": "BUDGET_EXHAUSTED_WALL_CLOCK", "iterations": it - 1, "history": history}, indent=2))
            return 2

        claim = subprocess.run(
            [sys.executable, str(state_cli), "queue-next", "--queue", str(queue_path)],
            capture_output=True, text=True, check=True,
        )
        claim_data = json.loads(claim.stdout)
        if claim_data.get("status") == "QUEUE_EMPTY":
            print(json.dumps({"status": "ALL_STORIES_COMPLETE", "iterations": it - 1, "history": history}, indent=2))
            return 0

        story = claim_data["story"]
        try:
            safe_story_id = sanitize_id(str(story["id"]))
        except ValueError as exc:
            print(json.dumps({"status": "CONFIG_ERROR", "error": str(exc)}))
            return 4

        q_data = json.loads(queue_path.read_text(encoding="utf-8"))
        verify_cmd = args.verify_cmd or q_data.get("verify_cmd", "")
        oracle = q_data.get("immutable_oracle", [])

        prompt_file = run_dir / f"iter-{it}-{safe_story_id}.prompt.md"
        prompt_file.write_text(
            f"# Fresh-Context Story Execution ({safe_story_id})\n\n"
            f"- **Goal:** {q_data.get('goal', '')}\n"
            f"- **Story:** {story['title']}\n"
            f"- **Mutable Scope:** {', '.join(story.get('mutable_scope', []))}\n"
            f"- **Immutable Oracle (DO NOT EDIT):** {', '.join(oracle)}\n"
            f"- **Acceptance Criteria:**\n"
            + "\n".join(f"  - {c}" for c in story.get("acceptance_criteria", []))
            + f"\n\nImplement ONLY `{safe_story_id}`, run `{verify_cmd}`, and exit cleanly.\n",
            encoding="utf-8",
        )

        # Capture full workspace fingerprint AND pre-iteration git HEAD (so atomic worker commits cannot bypass oracle checks!)
        before_hash = verify_mod.compute_workspace_fingerprint(cwd)["tree_hash"]
        before_head = get_git_head(cwd)

        runner_cmd = substitute_prompt_file(cmd_template, prompt_file)
        env = dict(os.environ)
        env["AGENT_LOOPS_PROMPT_FILE"] = str(prompt_file)
        try:
            proc = subprocess.run(runner_cmd, cwd=str(cwd), shell=True, env=env, capture_output=True, text=True, timeout=args.iter_timeout)
            runner_rc = proc.returncode
        except subprocess.TimeoutExpired:
            runner_rc = 124

        after_hash = verify_mod.compute_workspace_fingerprint(cwd)["tree_hash"]
        if after_hash == before_hash:
            no_progress_streak += 1
            subprocess.run(
                [sys.executable, str(state_cli), "queue-fail", "--queue", str(queue_path), "--story-id", story["id"], "--reason", "no workspace delta"],
                capture_output=True, text=True,
            )
            history.append({"iter": it, "story": safe_story_id, "result": "NO_PROGRESS", "runner_rc": runner_rc})
            if no_progress_streak >= args.no_progress_limit:
                print(json.dumps({"status": "CIRCUIT_BREAKER_HALT", "reason": "no_progress_streak", "history": history}, indent=2))
                return 3
            continue

        # Run timeout-guarded deterministic verification
        bp_json = run_dir / f"iter-{it}-bp.json"
        v_passed = True
        if verify_cmd:
            try:
                v_res = subprocess.run(verify_cmd, cwd=str(cwd), shell=True, capture_output=True, text=True, timeout=args.iter_timeout)
                v_passed = v_res.returncode == 0
                parsed_bp = None
                try:
                    cand = json.loads(v_res.stdout)
                    if isinstance(cand, dict) and cand.get("status") in ("PASS", "FAIL") and isinstance(cand.get("gates"), list):
                        parsed_bp = cand
                except Exception:
                    parsed_bp = None
                if parsed_bp is not None:
                    bp_json.write_text(json.dumps(parsed_bp, indent=2), encoding="utf-8")
                else:
                    bp_json.write_text(json.dumps({"status": "PASS" if v_passed else "FAIL", "gates": []}), encoding="utf-8")
            except subprocess.TimeoutExpired:
                v_passed = False
                bp_json.write_text(json.dumps({"status": "FAIL", "gates": [], "error": "verify_cmd timeout"}), encoding="utf-8")

        receipt_path = run_dir / f"iter-{it}-{safe_story_id}.receipt.json"
        r_cmd = [sys.executable, str(receipt_cli), "generate", "--cwd", str(cwd), "--out", str(receipt_path)]
        if before_head:
            r_cmd.extend(["--base-ref", before_head])
        if verify_cmd and bp_json.exists():
            r_cmd.extend(["--backpressure-json", str(bp_json)])
        for o in oracle:
            r_cmd.extend(["--immutable-oracle", o])
        r_res = subprocess.run(r_cmd, capture_output=True, text=True)

        if v_passed and r_res.returncode == 0:
            no_progress_streak = 0
            after_head = get_git_head(cwd) or ""
            subprocess.run(
                [sys.executable, str(state_cli), "queue-complete", "--queue", str(queue_path), "--story-id", story["id"], "--receipt", str(receipt_path), "--commit", after_head],
                capture_output=True, text=True, check=True,
            )
            history.append({"iter": it, "story": safe_story_id, "result": "VERIFIED", "receipt": str(receipt_path)})
        else:
            no_progress_streak += 1
            subprocess.run(
                [sys.executable, str(state_cli), "queue-fail", "--queue", str(queue_path), "--story-id", story["id"], "--reason", "verification or receipt failed"],
                capture_output=True, text=True,
            )
            history.append({"iter": it, "story": safe_story_id, "result": "FAILED_VERIFY"})
            if no_progress_streak >= args.no_progress_limit:
                print(json.dumps({"status": "CIRCUIT_BREAKER_HALT", "reason": "consecutive_verify_failures", "history": history}, indent=2))
                return 3

    print(json.dumps({"status": "BUDGET_EXHAUSTED_ITERS", "max_iters": args.max_iters, "history": history}, indent=2))
    return 2


if __name__ == "__main__":
    sys.exit(main())
