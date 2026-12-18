# Claude Code Adapter

- **Discovery Paths:** `.claude/skills/agent-loops/SKILL.md` (project) or `~/.claude/skills/agent-loops/SKILL.md` (global).
- **Install:** `./install.sh --project --harnesses=claude` (or `--global --harnesses=claude`).
- **Capability Mapping:**
  - `C_SUBAGENT`: `native` (use `.claude/agents/` or subagent tool for `C1` Critic isolation & parallel `F1`/`F5` workers).
  - `C_OUTER_LOOP`: `ralph-loop.py --preset claude` (`claude -p`).
  - `F4 Compound`: Merge durable rules into existing `CLAUDE.md` (or `@AGENTS.md`) and add deterministic lifecycle hooks where appropriate.
