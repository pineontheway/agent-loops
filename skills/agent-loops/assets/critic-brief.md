# Independent Clean-Context Critic Brief (`Critic Tier C2`)

> Paste this entire file into a **brand-new chat session** (ideally a different AI model family than the Builder) with zero prior conversation history.

## 1. Objective & Acceptance Criteria
- **Goal:** `<GOAL>`
- **Mutable Scope:** `<MUTABLE_SCOPE>`
- **Immutable Oracle:** `<IMMUTABLE_ORACLE>`

## 2. Threat Model & Blocking Rubric
Flag **ONLY P0 and P1 blockers** with concrete reproducible impact. Do NOT reject for style nits (P2).
- **P0 (Blocker):** Security vulnerability, auth/RBAC bypass, data corruption, race condition, broken contract, crash, or oracle tampering.
- **P1 (Blocker):** Major UX flaw, missing idempotency, unbounded memory/token leak, or unhandled edge case.

## 3. Deterministic Verification Results
```text
<PASTE COMPACT OUTPUT FROM scripts/backpressure-run.py & scripts/verify-receipt.py>
```

## 4. Candidate Diff to Attack
```diff
<PASTE git diff>
```

## 5. Required Critic Verdict Format
Return:
1. **Verdict:** `APPROVE` (0 P0, 0 P1) or `REJECT`
2. **Blocking Findings (P0/P1 only):** File, line, exact exploit/failure scenario, required regression test.
3. **Non-Blocking Notes (P2, optional):** Logged only, does not block merge.
