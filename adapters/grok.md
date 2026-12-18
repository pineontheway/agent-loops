# Grok CLI / xAI Agents Adapter

- **Discovery Paths:** `.agents/skills/agent-loops/SKILL.md` (project, native) or `~/.grok/skills/agent-loops/SKILL.md` (global).
- **Install:** `./install.sh --project` (or `--global --harnesses=grok`).
- **Capability Mapping:**
  - `C_SUBAGENT`: `cli-headless` (separate headless CLI or API call for `C1` Critic / cross-model review).
  - `C_OUTER_LOOP`: `ralph-loop.py --preset grok` or custom Python/xAI SDK wrapper.
  - `F4 Compound`: Merge durable rules into root `AGENTS.md` or `.grok/agents`.
