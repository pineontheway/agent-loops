# Google Antigravity Adapter (IDE, `agy` CLI, Antigravity 2.0)

- **Discovery Paths:** `.agents/skills/agent-loops/SKILL.md` (project, native) or `~/.gemini/config/skills/agent-loops/SKILL.md` (global).
- **Install:** `./install.sh --project` (or `--global --harnesses=antigravity`).
- **Capability Mapping:**
  - `C_SUBAGENT`: `native` (`invoke_subagent` with `workspace="branch"` for isolated `F1`/`F5` workers and read-only `research` subagent for `C1` Critic isolation).
  - `C_BROWSER`: `native` (Antigravity browser automation for `F3` Digital Twin UI verification).
  - `C_OUTER_LOOP`: Native `/goal`, `/teamwork`, `/schedule` (Antigravity 2.0), or `ralph-loop.py --preset antigravity`.
  - `F4 Compound`: Use `/learn` or merge crisp invariants into `AGENTS.md` / `.agents/rules/`.
