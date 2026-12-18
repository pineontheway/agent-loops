# Hybrid Composition & Graceful Degradation Reference

Load this file ONLY when stacking multiple loop families or running at Harness Tier `T0` / `T1` or in a non-Git workspace.

## 1. Canonical Hybrid Stack Recipes

| Scenario | Primary Loop | Stacked Guardrails | Execution Order |
| :--- | :---: | :--- | :--- |
| **Performance Optimization** | `F2` | `+F5` Backpressure Guard + Held-Out Eval + Optional `+F4` | Baseline -> Hill-Climb (`F2`) with correctness guard -> Held-Out -> Optional `F4` |
| **High-Risk Payment / Auth Feature** | `F3` | `+F5` Binary Verifier + Mandatory `+F4` | Build + `backpressure-run.py` -> `C1`/`C2` Critic -> Regression shields -> `F4` Compound |
| **Large Migration (> 10 files)** | `F5` | `+F3` Final Diff Critic + Optional `+F4` | Parallel/Ralph `F5` shards -> Integration verify -> Final `F3` Critic -> Optional `F4` |
| **Mysterious Prod Bug -> Permanent Fix** | `F1` | `+F5` Regression Test + `+F4` Guardrail | `F1` Hypotheses -> Failing test -> Patch -> `F4` Compound invariant |

## 2. 4-Tier Harness Degradation Matrix (`T3 -> T0`)

Detect tier via `python3 scripts/detect-capabilities.py --json` + active runtime tools:
- **`T3` (Full Native Orchestrator):** `C_SHELL=true`, `C_GIT_WT=true`, `C_SUBAGENT=native`. Full parallel subagents, external worktrees, `C1` Critic isolation, optional native `C_BROWSER`.
- **`T2` (Headless CLI + Shell):** `C_SHELL=true`, `C_GIT_WT=true`, `C_SUBAGENT=cli-headless`. External worktrees, `ralph-loop.py --cmd <template>`, `C1` Critic via headless CLI invocation.
- **`T1` (Single-Session Shell):** `C_SHELL=true`, `C_SUBAGENT=none`.
  - `F1`: Sequential time-boxed hypothesis probes logged to `state.json`.
  - `F2`: **Full parity** via `hill-climb.py` in-session step mode.
  - `F3`: **Honest `C2`/`C3` degradation** — generate `.agent-loops/runs/<id>/CRITIC_BRIEF.md` for optional paste into a fresh session (ideally a 2nd model) + run deterministic security/fuzz checks. NEVER roleplay an isolated critic in the same thread.
  - `F4`: **Full parity** via local shell test verification.
  - `F5`: Complete 1 atomic story per turn, verify via `verify-receipt.py`, update `state.json`, and emit a copyable **Fresh-Session Handoff Prompt**.
- **`T0` (Chat-Only / No Shell):** `C_SHELL=false`.
  - Never claim to have run commands or tests. Output concrete commands/patches, a `CRITIC_BRIEF.md` or `prd-queue.json`, and ask the user to paste back real execution output for the next iteration.

## 3. Non-Git Workspace Fallback (`C_GIT_WT=false`)

When no `.git` repository exists:
1. Warn explicitly in the Phase 2 Approval Card (`Git Safety: Non-git workspace — using per-iteration file backups`).
2. Disable `worktree-fleet.py` and branch creation.
3. Before each mutating iteration, snapshot every file inside `MUTABLE_SCOPE` into `.agent-loops/runs/<run-id>/backups/iter-<N>/`.
4. On `F2` revert or abort, restore modified files from `backups/iter-<N>/` and unlink *only* newly created files inside `MUTABLE_SCOPE`.
5. `verify-receipt.py` automatically falls back to deterministic SHA-256 filesystem tree hashing over `MUTABLE_SCOPE` and `IMMUTABLE_ORACLE`.
