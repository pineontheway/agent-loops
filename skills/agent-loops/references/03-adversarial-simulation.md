# Family 3 (`F3`): Adversarial & Simulation Loops

**Use When:** The change touches high-risk surfaces (auth, RBAC, payments, webhooks, irreversible DB migrations, public API contracts) or subjective quality (UX/visual layout, architecture) where unit tests alone miss critical failure modes.  
**Core Mechanics:** Generator-Critic (with true isolation), Cross-Model Debate, Red-Team Fuzzing, Digital Twin Simulation.

## 3-Tier Critic Isolation Protocol (`C1-C3` — Non-Negotiable)

Never impersonate a "clean-context critic" inside the same conversation window. Always declare and execute the highest available isolation tier:

- **`C1` — True Isolation (Preferred, `T3` / `T2`):**
  - Spawn a **clean-context read-only Critic subagent** (`C_SUBAGENT=native`) or invoke an **external headless CLI** (`C_SUBAGENT=cli-headless`, ideally a **different model family** to break shared blind spots).
  - Pass ONLY: (1) task acceptance criteria, (2) `git diff` / target files, (3) `backpressure-run.py` logs, and (4) explicit P0/P1 threat rubric. Pass **zero** Builder chat rationale.
- **`C2` — Manual Fresh-Context Handoff (`T1` / `T0`):**
  - Populate `.agent-loops/runs/<run-id>/CRITIC_BRIEF.md` from `assets/critic-brief.md` containing the exact diff, rubric, and test results.
  - Pair with mechanical checks (fuzz tests, static security scans, `backpressure-run.py`), and prompt the user to paste `CRITIC_BRIEF.md` into a fresh chat (ideally a 2nd model) if they want independent review.
- **`C3` — Explicit Downgrade (Anti-Theater Rule):**
  - If neither `C1` nor `C2` is feasible, explicitly state: *"No isolated critic available; running Deterministic Backpressure + Human Review Gate instead."*

## Execution Protocol

### 1. Define Threat Model & Blocking Rubric (Iter 0)
- Declare exact severity thresholds upfront:
  - **P0 (Blocker):** Security flaw, data loss, race condition, broken contract, crash, or failed correctness gate.
  - **P1 (Blocker):** Major UX defect, missing idempotency, unbounded resource leak, or unhandled edge case.
  - **P2 (Non-Blocking):** Style nits, naming preferences -> log only, NEVER trigger another iteration.

### 2. Build -> Attack -> Harden Cycle (`Iter 1..N`)
1. **Builder Pass:** Implement inside isolated worktree/branch and pass `python3 scripts/backpressure-run.py`.
2. **Digital Twin / Live Simulation (when `C_BROWSER=true` or local staging twin exists):** Exercise live flows, malformed inputs, concurrent replays, or migration rollbacks against the local twin before touching production.
3. **Critic / Red-Team Pass (`C1` or `C2`):** Audit strictly for P0/P1 defects.
4. **Regression Shield Rule:** Every confirmed P0/P1 finding MUST be converted into a **permanent automated regression or fuzz test** before re-submitting to the Critic.
5. **Exit:** Approve when `P0 == 0 && P1 == 0` AND `verify-receipt.py` exits `0`.

## Hard Guardrails
- **Default Budget:** `max_iterations = 3` build-critique rounds (prevents endless nitpicking), `no_progress_limit = 2`.
- **Anti-Nitpick Rule:** Critics may ONLY reject on concrete P0/P1 findings with reproducible impact.

## Mid-Flight Abort & Pivot Matrix

| Observed Condition | Action | Pivot Target |
| :--- | :--- | :--- |
| Critic uncovers a deep mysterious race condition or flaky crash | Freeze feature, isolate root cause | **`F1` Reasoning & Search** |
| Hardened fix introduces unacceptable latency regression | Keep regression shields, tune speed | **`F2` Optimization** |
| Same security/auth bug class occurred previously in repo | After Critic approval, codify invariant | **`F4` Compounding** |
| Critic & Builder deadlock on ambiguous product requirement | Halt at `no_progress_limit`, escalate trade-off | **Human Decision Gate** |
