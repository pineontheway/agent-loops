# OpenAI Codex CLI Adapter

- **Discovery Paths:** `.agents/skills/agent-loops/SKILL.md` (project, native) or `~/.codex/skills/agent-loops/SKILL.md` (global).
- **Install:** `./install.sh --project` (or `--global --harnesses=codex`).
- **Capability Mapping:**
  - `C_SUBAGENT`: `cli-headless` (`codex exec` for isolated `C1` Critic or worker runs).
  - `C_OUTER_LOOP`: `ralph-loop.py --preset codex` (`codex exec`).
  - `F4 Compound`: Merge durable rules into root `AGENTS.md`.
