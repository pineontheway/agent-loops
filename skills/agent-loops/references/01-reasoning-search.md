# Family 1 (`F1`): Reasoning & Search Loops

**Use When:** Root cause is unknown, behavior is flaky, or >= 2 competing architectural fixes exist and linear trial-and-error is guessing.  
**Core Mechanics:** ReAct (`Think -> Act -> Observe`) + Reflexion (episodic failure log) + Best-of-N / Multi-Hypothesis Tree Search.

## Execution Protocol

### 1. Baseline & Reproduction Lock (Iter 0)
- Initialize `.agent-loops/runs/<run-id>/state.json` via `python3 scripts/loop-state.py init`.
- Capture the exact failing symptom, stack trace, or reproduction command.
- If no failing test reproduces the bug yet, **write a minimal failing reproduction test first** before touching implementation code.

### 2. Hypothesis Generation (Before Editing)
- List **2 to 4 falsifiable hypotheses** (`H1..H4`), ranked by likelihood and diagnostic speed.
- Record each hypothesis in `state.json` so you never test the same dead end twice.

### 3. Search Mode by Harness Tier
- **`T3` (Native Subagents + `C_GIT_WT=true`):**
  - Spawn up to 3 parallel branch workers using `python3 scripts/worktree-fleet.py create` to test competing fixes independently.
  - Score each candidate on: (1) `backpressure-run.py` pass rate, (2) minimal diff footprint, (3) zero regressions.
  - Merge ONLY the highest-scoring candidate whose `verify-receipt.py` exits `0`; clean up losing worktrees immediately.
- **`T2` / `T1` (Single-Session Shell):**
  - Run **time-boxed sequential probes**: test one hypothesis with read-only diagnostics or a minimal reversible patch.
  - On failure, record a 1-line Reflexion post-mortem (`"H1 disproved: token expiry happens in middleware, not parser"`) in `state.json.failed_hypotheses[]` before moving to `H2`.
- **`T0` (Chat-Only):**
  - Emit a ranked diagnostic checklist (commands/logs for the user to inspect) to falsify `H1..H3` before proposing a patch.

### 4. Convergence & Verification Gate
- Run `python3 scripts/backpressure-run.py` against all repo gates (types, lint, unit tests, new regression test).
- Generate and validate a signed workspace receipt via `python3 scripts/verify-receipt.py`.
- Confirm zero stray debug logs or temporary probes remain in the diff.

## Hard Guardrails
- **Default Budget:** `max_iterations = 4`, `no_progress_limit = 2`, max `3` parallel branches (prevents token explosion).
- **Reflexion Rule:** Every failed attempt MUST log *why* it failed before starting the next attempt.
- **Immutable Oracle:** Never weaken pre-existing assertions to make a hypothesis appear to pass.

## Mid-Flight Abort & Pivot Matrix

| Observed Condition | Action | Pivot Target |
| :--- | :--- | :--- |
| Root cause proven, fix requires updating >= 4 files/modules | Lock regression test, close `F1` | **`F5` Industrial Fleet** |
| Fix passes tests, but touches auth/payments/security/UX | Hold merge, add review pass | **`F3` Adversarial Critic** |
| Bug fixed, now performance/latency is the bottleneck | Capture baseline metric | **`F2` Optimization** |
| `2` hypotheses fail with identical unexplained infra error | Halt loop, emit Stall Diagnosis | **Human Escalation** |
