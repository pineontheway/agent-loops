# Family 5 (`F5`): Industrial & Fleet-Scale Loops

**Use When:** Implementing a well-specified multi-step feature, large migration, or backlog (`N >= 4` items) verified by deterministic binary checks (tests, types, lint, build).  
**Core Mechanics:** Ralph Fresh-Context Outer Loops, Context-Efficient Backpressure, External Worktree Swarms, Event/Cron Automation.

## Execution Protocol

### 1. Decompose Spec Into Atomic Queue (Iter 0)
- Break the goal into small, independently verifiable stories (`S1..Sn`, each <= 15 minutes of agent work) and write `.agent-loops/runs/<run-id>/prd-queue.json` using `assets/prd-queue.json`.
- For each story, declare exact `mutable_scope`, `acceptance_criteria`, and `verify_cmd`.
- Verify all `IMMUTABLE_ORACLE` test/lint/build commands run cleanly at baseline via `python3 scripts/backpressure-run.py`.

### 2. Choose Execution Topology by Harness Tier & Coupling
- **Disjoint File Ownership + `T3` (Native Multi-Agent) + `C_GIT_WT=true` -> Parallel Worktree Swarm:**
  1. Partition stories into disjoint file-ownership shards (zero overlapping files across concurrent workers).
  2. Create external isolated worktrees (`$TMPDIR/agent-loops-wt/<repo-hash>-<shard>`) via `python3 scripts/worktree-fleet.py create`.
  3. Dispatch one clean-context worker per shard; each worker updates `prd-queue.json` atomically via `python3 scripts/loop-state.py` and runs `backpressure-run.py` + `verify-receipt.py`.
  4. Merge each shard ONLY after its `verify-receipt.py` exits `0`, run full integration verification, then clean up worktrees (`worktree-fleet.py cleanup`).
- **Coupled Files OR `T2` (Headless CLI) -> Fresh-Context Outer Loop (Ralph):**
  - Run `python3 scripts/ralph-loop.py --queue <prd-queue.json> --cmd "<headless runner template>" --verify-cmd "python3 scripts/backpressure-run.py ..." --max-iters <N>`.
  - Each iteration starts a **fresh zero-history session**, claims 1 story via `loop-state.py queue-next`, implements + verifies, commits atomically, updates `state.json`, and exits — keeping context permanently in the smart zone.
- **`T1` (Single-Session Shell) -> Checkpointed 1-Story Sprints:**
  - Complete 1 story, verify with `backpressure-run.py` + `verify-receipt.py`, commit atomically, update `state.json`, and emit BOTH a copyable **Fresh-Session Handoff Prompt** for the next story and an optional `ralph-loop.py` CLI command.

### 3. Context-Efficient Backpressure Contract
- Always invoke verification through `python3 scripts/backpressure-run.py`:
  - Full stdout/stderr is archived to `.agent-loops/runs/<id>/logs/`.
  - Only a compact JSON digest (`status`, `exit_code`, `elapsed_ms`, crisp failure tail) enters agent context — green test noise is completely swallowed.
- Never accept a worker's verbal `"DONE"` without `verify-receipt.py` returning exit `0`.

## Hard Guardrails
- **Default Budget:** Max `2` retries per story, hard `max_iterations` cap, `no_progress_limit = 2` (hashes `HEAD` + diff to detect spin loops).
- **Comprehension Debt Gate:** If total merged diff spans `> 10` files or touches public API/auth/schema contracts, stack a final **`F3` Adversarial Critic** pass + **Human Boundary Sign-Off** before pushing or merging to main.

## Mid-Flight Abort & Pivot Matrix

| Observed Condition | Action | Pivot Target |
| :--- | :--- | :--- |
| One story fails twice with the exact same opaque error | Pause story, stop retrying blindly | **`F1` Reasoning & Search** |
| Final merged diff > 10 files or touches security/contracts | Hold final merge, add adversarial diff review | **`F3` Adversarial Critic** |
| Backlog finishes but latency/bundle regressed | Capture benchmark baseline | **`F2` Optimization** |
| Same migration pitfall recurred across >= 2 stories | Codify lint/rule after merge | **`F4` Compounding** |
