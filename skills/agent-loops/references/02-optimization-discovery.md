# Family 2 (`F2`): Optimization & Discovery Loops

**Use When:** Success is a continuous numeric metric (latency ms, bundle KB, memory MB, eval accuracy %, throughput) measurable via an automated benchmark.  
**Core Mechanics:** Hill-Climbing (`mutate -> benchmark -> keep or scoped revert`) + Simulated Annealing / Evolutionary escape + Held-Out Eval guardrail.

## Execution Protocol

### 1. Lock Oracle, Correctness Guard & Held-Out Check (Iter 0)
- Confirm three distinct checks before Iteration 1:
  1. **Primary Metric Command (`--metric-cmd`):** Deterministic command outputting one numeric value (e.g., `p95_ms=420.4`).
  2. **Non-Regression Correctness Guard (`--guard-cmd`):** Unit tests + typecheck. Faster + broken is ALWAYS rejected.
  3. **Held-Out Evaluation (`--held-out-cmd`):** Secondary dataset, cold profile, or locked suite run on the final winner to defeat Goodhart's Law.
- Lock benchmark scripts, test suites, and runner configs inside `IMMUTABLE_ORACLE`.
- Record baseline across `--repeats 3` (median filter against benchmark noise) using `python3 scripts/hill-climb.py baseline`.

### 2. Monotonic Hill-Climbing Loop (`Iter 1..N`)
For each iteration:
1. Run `python3 <SKILL_DIR>/scripts/hill-climb.py snapshot --cwd . --run-dir <run-dir> --mutable-scope <scope>` BEFORE editing (mandatory safety gate so pre-existing untracked WIP can never be deleted on revert).
2. Review `experiment-ledger.tsv` and `state.json.failed_hypotheses[]` to propose **one focused, non-duplicate mutation** inside `MUTABLE_SCOPE`.
3. Apply the edit cleanly.
4. Run `python3 <SKILL_DIR>/scripts/hill-climb.py evaluate`:
   - Verifies `IMMUTABLE_ORACLE` was untouched (tracked, staged, and untracked).
   - Runs `--guard-cmd` first (auto-rejects if correctness fails).
   - Runs `--metric-cmd` (`--repeats K` median) and compares against `best_metric` with `--min-delta` / `--min-delta-pct` (default `1.0%`, preventing code bloat for sub-noise bumps).
   - **KEEP:** Commits ONLY modified scoped files (`git commit --only`) on the isolated loop branch/worktree and updates `best_metric`.
   - **REVERT (Safe Scoped Rollback):** Unstages newly added files, restores tracked files inside `MUTABLE_SCOPE` to `HEAD`, unlinks *only* newly created untracked files inside `MUTABLE_SCOPE`, and prunes newly emptied subdirectories. Appends the failure reason to `experiment-ledger.tsv` and `failed_hypotheses[]`.

### 3. Escaping Local Optima (Optional Escalation)
- If greedy local tweaks stall after 2 runs (`exit 3`), propose **one structural jump** (algorithm/data-structure/index change) — or at `T3`, spawn 2–3 parallel worktree branches exploring distinct algorithmic families (MAP-Elites / Pareto trade-off of speed vs. simplicity) and promote the Pareto-dominant winner.

### 4. Final Held-Out Promotion Gate
- Run `--held-out-cmd` + full `--guard-cmd` + `python3 scripts/verify-receipt.py`.
- If the held-out score regresses vs. baseline, flag **Overfitting Detected** and do not promote without user approval.

## Hard Guardrails
- **Default Budget:** `max_iterations = 6` (hard max `10` without re-approval), `plateau_limit = 2`.
- **Simplicity Threshold:** Reject complex diffs that yield `< --min-delta` (default `1.0%` improvement) unless they simplify code at equal score.
- **No Metric Noise Chasing:** Require `--repeats >= 3` whenever variance exceeds `0.5%`.

## Mid-Flight Abort & Pivot Matrix

| Observed Condition | Action | Pivot Target |
| :--- | :--- | :--- |
| No runnable benchmark exists yet | Pause `F2`, write & verify minimal bench script first | **`F5` Setup -> `F2`** |
| Benchmark variance > expected gain | Halt, report noisy oracle, request isolated fixture | **Human Escalation** |
| Metric hits target, diff introduces complex caching/concurrency | Hold promotion, audit edge cases | **`F3` Adversarial Critic** |
| Optimization uncovers a fundamental correctness bug | Revert experiment, reproduce bug cleanly | **`F1` Reasoning** |
