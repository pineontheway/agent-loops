---
name: agent-loops
description: >-
  Route complex software tasks to the right AI agent loop family (Reasoning, Hill-Climbing,
  Adversarial Critic, Compounding, or Industrial Fleet), get user approval, and execute with
  verified receipts. Use for multi-step, ambiguous, high-risk, optimization, or backlog work;
  skip for trivial edits.
license: MIT
compatibility: Model- and harness-agnostic (agentskills.io/v1). Scripts require Python 3.9+ stdlib.
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
---

# Agent Loops — Universal Signal-to-Loop Router

Follow this 3-phase protocol. Never run unguarded loops or preload unused playbooks.

## Phase 1: Diagnose & Route (Read-Only, <= 5 calls / <= 30s)
Zero edits, installs, or checkouts. Let `<SKILL_DIR>` be the directory containing this `SKILL.md`.
1. **Probe Capabilities:** Run `python3 <SKILL_DIR>/scripts/detect-capabilities.py --json` (add `--native-subagent` / `--native-browser` if available) -> Harness Tier (`T3`-`T0`) & Critic Tier (`C1`-`C3`).
2. **Check Oracle & Git:** Inspect repo configs for test/lint/bench cmds & `git status --porcelain`. If read-only preflight fails on broken env (missing binary/auth/dead DB), **ABORT** and report blocker.
3. **Route (`G0 -> G5`):**
   - **`G0` Trivial (<= 2 files, <= ~30 LOC, unambiguous, low risk)?** -> **`F0` Direct Shot.** Emit `[agent-loops: F0 Direct — skipping loop ceremony]` and execute directly.
   - **`G1` Recurring bug class / team guardrails primary?** -> **`F4`** (`references/04-compounding-self-improving.md`). If paired with a fix, route `G2-G5` + stack `+F4 Closeout`.
   - **`G2` Continuous numeric metric (ms, KB, %, cost)?** -> **`F2`** (`references/02-optimization-discovery.md`) + correctness guard + held-out eval.
   - **`G3` Unknown root cause, flaky failure, or competing designs?** -> **`F1`** (`references/01-reasoning-search.md`) + regression test.
   - **`G4` High-risk (auth/payments/data/security) or subjective UX?** -> **`F3`** (`references/03-adversarial-simulation.md`) + verifier.
   - **`G5` Binary spec or backlog (N >= 4)?** -> **`F5`** (`references/05-industrial-fleet.md`) + backpressure. If oracle is unclear, clarify first or route to `F1`.

## Phase 2: Human Approval Gate (<= 12 Lines — HARD STOP)
Before reading any playbook or mutating files, emit this card and **yield the turn**:

```markdown
### Agent Loop Plan — Approve to Execute
- **Loop:** `<F1-F5>` (+ `<Guardrail>`) · *Alt:* `<Runner-Up>` — *Why:* `<1-clause signal>`
- **Scope:** `<mutable paths>` | **Immutable Oracle:** `<locked tests/bench/configs>`
- **Oracle:** `<command & target>` (baseline: `<measured or Iter 0>`)
- **<Held-Out | Critic C1-C3 & Rubric | Hypotheses | Shards>:** `<secondary gate>`
- **Budget:** Max `<N>` iters · `<T>m` cap · Halt on `2` no-progress iters
- **Git Safety:** `<external worktree | branch loop/<slug> | backups>` · Scoped rollback
- **Closeout:** Verified Receipt + optional 60s F4 Compound check

> Reply **`go`**, tweak a knob (`max=5`, `switch to F3`, `run F0`), or **`cancel`**.
```

## Phase 3: Lazy-Load, Execute, Verify & Compound
1. **Lazy-Load:** Read ONLY the chosen `references/0X-*.md` (+ `references/90-hybrid-and-degradation.md` only when stacking or at `T0`/`T1`).
2. **Non-Negotiable Safety Invariants:**
   - **Git & Non-Git Safety:** Never run destructive resets, untracked wipes, or force-pushes. On a dirty tree, ask user to pick: `(a)` commit/stash WIP, `(b)` external `HEAD` worktree, or `(c)` disjoint in-place scope. Non-git uses `.agent-loops/runs/<id>/backups/`.
   - **Immutable Oracle & Anti-Cheese:** Never edit `IMMUTABLE_ORACLE` without explicit approval. Gate passing runs with `python3 <SKILL_DIR>/scripts/verify-receipt.py`.
   - **Anti-Theater Critic:** Never roleplay a "clean critic" in the same chat. Use `C1`, `C2` (`CRITIC_BRIEF.md`), or `C3`.
   - **State & Breakers:** Log state in `.agent-loops/runs/<id>/state.json` (excluded via `git rev-parse --git-path info/exclude`), record `failed_hypotheses[]`, stream 1-line ticks, and halt at caps or `2` no-progress iters with Stall Diagnosis + pivot.
3. **Receipt & 60s Compound:** Emit a verified **Execution Receipt** (metrics, SHAs, undo cmd, gaps) and offer a 60s `F4` Closeout only when reusable lessons emerged.
