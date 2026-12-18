# Family 4 (`F4`): Compounding & Self-Improving Loops

**Use When:** A bug class or setup pitfall keeps recurring, you want to codify a team convention permanently, or you are closing out a complex `F1-F5` run with transferable lessons.  
**Core Mechanics:** Compound Engineering (`Plan -> Work -> Assess -> Compound`), Executable-First Guardrails, Open `AGENTS.md` Memory Hygiene, Reusable Skill Synthesis.

## Leverage Hierarchy (Prefer Executable Over Prose)

Always codify lessons at the **highest deterministic tier possible**:
1. **Tier 1 — Executable Guardrail (Highest Leverage):** Unit/regression test, schema constraint, custom linter rule, CI check, or lifecycle hook. Machines enforce this with 100% reliability forever.
2. **Tier 2 — Structured Repo Memory (`AGENTS.md` / existing rule file):** A crisp **<= 3-line bullet** merged into the repo's existing instruction file (never create competing duplicate rule files).
3. **Tier 3 — Reusable Procedure (`SKILL.md` or Script):** If a multi-step workflow will be repeated >= 3 times, package it as a project skill or runnable script in `scripts/`.

## Execution Protocol

### 1. Signal Filter (Anti-Bloat Gate)
Before writing any permanent rule, ask: *"Would a capable engineer or agent hit this exact trap again in 3 months?"*
- If **NO** (one-off typo or trivial logic bug): skip rule edits and emit `Compound Closeout: No systemic trap discovered — skipped.`
- If **YES**: distill the exact root cause, failure signature, and invariant.

### 2. Codify & Verify
1. **Write Executable Check First:** Add the minimal regression test, static check, or script assertion proving the trap is now caught automatically.
2. **Update Repo Memory Cleanly:** Read the repo's existing instruction file (`AGENTS.md` or equivalent). Merge the new invariant into the matching section in `<= 3` lines. Never append raw incident logs or contradictory rules.
3. **Prune Stale Rules (Mandatory Hygiene Check):** While editing repo instructions, scan for obsolete or duplicate lines and propose pruning them so context stays lean.
4. **Verify:** Run `python3 scripts/backpressure-run.py` + `python3 scripts/verify-receipt.py` to confirm all tests and checks pass.

### 3. 60-Second Closeout Format (When Stacked After `F1/F2/F3/F5`)
Present a <= 6-line summary proposing only concrete, high-signal artifacts:
```markdown
### Optional 60s Compound Closeout
1. **[Test]** Add `tests/webhooks/replay.test.ts` locking atomic idempotency.
2. **[AGENTS.md]** Add 1 invariant under DB Constraints: *"Use ON CONFLICT DO NOTHING inside tx for webhook deduplication."*
> Apply permanent lessons? Reply **`y`**, pick numbers (`1`), or **`skip`**.
```

## Hard Guardrails
- **Default Budget:** `max_iterations = 2` (compounding should stay fast and focused).
- **Anti-Rot Cap:** Never add > 10 lines to repo instruction files in a single task; prefer deleting/tightening over appending.
- **No Unverified Scripts/Tests:** Every newly added test or guardrail MUST be executed and observed passing.

## Mid-Flight Abort & Pivot Matrix

| Observed Condition | Action | Pivot Target |
| :--- | :--- | :--- |
| Proposed lint/test rule breaks 10+ existing legacy files | Scope rule to new files or convert migration into backlog | **`F5` Industrial Fleet** |
| Unsure whether new guardrail catches subtle bypasses | Stress-test the rule with adversarial inputs | **`F3` Adversarial Critic** |
| Root cause of the recurring failure is still unproven | Stop codifying guesses, diagnose first | **`F1` Reasoning & Search** |
