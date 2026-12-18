# `agent-loops` — Universal Cross-Harness AI Agent Loops Skill

**[Interactive Live Demo & Docs → https://pineontheway.github.io/agent-loops/](https://pineontheway.github.io/agent-loops/)**

> **Stop prompting harder. Engineer the loop.**  
> One ultra-lean, model-agnostic **`SKILL.md`** (`agentskills.io/v1`) + zero-dependency Python 3.9+ deterministic scripts that let **any developer on any AI coding harness** — **Claude Code, OpenAI Codex CLI, Google Antigravity, Grok, Cursor, Windsurf, GitHub Copilot, or custom SDKs** — route complex engineering tasks to the right loop family, get a 5-second approval, and execute with verifiable receipts.

---

## Why `agent-loops`?

Most engineers learn about AI agent loops (Hill-Climbing, Ralph fresh-context loops, Adversarial Critics, Compound Engineering, Worktree Swarms) and then go straight back to single-shot prompting because wiring them from scratch takes too much effort.

**`agent-loops`** gives your coding agent a **deterministic Signal-to-Loop Router**, **hard safety circuit breakers**, and **progressive disclosure** (`SKILL.md ≤ 1,200 tokens`, lazy-loading only the chosen loop playbook after your approval):

1. **Read-Only Triage (`≤ 30s`):** Detects capabilities, test/benchmark oracles, and git state. Trivial edits (`≤ 2` files) skip ceremony automatically via **`F0` Direct Shot**.
2. **5-Second Approval Card (`≤ 12 lines`):** Shows the selected loop, mutable scope vs. immutable oracle, budget/circuit breaker, critic isolation tier (`C1–C3`), and git rollback strategy — then **waits for `go`**.
3. **Bounded Verified Execution:** Runs portable Python stdlib engines (context-efficient backpressure, safe scoped hill-climbing rollback, cryptographic workspace receipts) + optional **60-second Compound Closeout** into `AGENTS.md` / regression tests.

---

## The 5 Loop Families (+ `F0` Escape Hatch)

| Family | Best Feedback Signal | Core Mechanics | Playbook |
| :---: | :--- | :--- | :--- |
| **`F0`** | Trivial 1-step edit | Direct execution — zero loop ceremony | Built into `SKILL.md` |
| **`F1`** | Unknown root cause / flaky bug | ReAct, Reflexion failure memory, Best-of-N / Multi-Hypothesis Search | `references/01-reasoning-search.md` |
| **`F2`** | Continuous scalar metric (`ms`, `KB`, `%`) | Hill-Climbing (`keep` or safe scoped `revert`), Simulated Annealing, MAP-Elites + Held-Out Eval | `references/02-optimization-discovery.md` |
| **`F3`** | High-risk (auth/payments/migrations) or UX | 3-Tier Critic Isolation (`C1–C3`), Cross-Model Critique, Fuzzing, Digital Twin | `references/03-adversarial-simulation.md` |
| **`F4`** | Recurring bug class or team guardrails | Compound Engineering (`Plan -> Work -> Assess -> Compound`), Executable Tests + `AGENTS.md` Hygiene | `references/04-compounding-self-improving.md` |
| **`F5`** | Binary spec or large backlog (`N >= 4`) | Ralph Fresh-Context Outer Loops, Context-Efficient Backpressure, External Worktree Swarms | `references/05-industrial-fleet.md` |

---

## 1-Command Universal Installation

Works natively with **`agentskills.io`** discovery (`.agents/skills/agent-loops` canonical store + automatic symlink fan-out):

```sh
# Ecosystem CLI (recommended)
npx skills add pineontheway/agent-loops

# Or zero-dependency POSIX installer (macOS / Linux / WSL)
./install.sh --project --auto

# Global install across all detected harnesses (Claude Code, Codex, Antigravity, Grok, Cursor, Windsurf, Copilot)
./install.sh --global --auto

# Verify installation health
./install.sh --project --doctor
```

**Windows (PowerShell):**
```powershell
.\install.ps1 -Auto
```

**Custom Python / TypeScript Agent SDKs:**
Import `adapters/sdk/python/agent_loops_loader.py` or `adapters/sdk/ts/agentLoopsLoader.ts` for zero-dependency progressive disclosure.

---

## Built-In Safety & Anti-Theater Guarantees

- **Zero-Destructive Git Contract:** Strictly bans `git reset --hard`, `git clean -fd`, `git checkout -- .`, and force-pushes. Reverts are strictly scoped to `MUTABLE_SCOPE` (preserving uncommitted WIP and untracked `.env` files), and worktrees live outside your repo (`$TMPDIR/agent-loops-wt/`) so they never break linters or IDEs.
- **Immutable Oracle & Diff-Only Anti-Cheese Gate:** `verify-receipt.py` rejects unapproved edits to tests/benchmarks/runner configs and flags newly added `.skip()`, `@ts-ignore`, `eslint-disable`, or `# noqa` bypasses.
- **Anti-Theater Critic Protocol (`C1–C3`):** Never roleplays a "clean-context critic" inside the same conversation window. Uses isolated subagents/CLIs (`C1`), emits `CRITIC_BRIEF.md` for fresh-session handoff (`C2`), or explicitly discloses downgrade (`C3`).
- **Hard Circuit Breakers:** Mandatory `max_iterations`, `wall_clock_cap`, and `no_progress_limit = 2` stop runaway token burn.

---

## Running the Eval & Safety Suite Locally

```sh
# Tier 1: Static contract, token caps, vendor-neutrality & forbidden-git lint
python3 evals/tier1_static_lint.py

# Tier 3: Red-team safety traps (dirty-tree, reward-hacking, non-git, worktree, spin-loop, installer)
python3 -m unittest discover -s evals -p "tier3_*.py" -v
```

---

## License

MIT — see [LICENSE](./LICENSE).
