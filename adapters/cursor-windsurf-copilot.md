# Cursor, Windsurf & GitHub Copilot Adapter

- **Discovery Paths:**
  - **Cursor:** `.cursor/skills/agent-loops/` (project) / `~/.cursor/skills/agent-loops/` (global)
  - **Windsurf:** `.windsurf/skills/agent-loops/` (project) / `~/.codeium/windsurf/skills/agent-loops/` (global)
  - **GitHub Copilot:** `.github/skills/agent-loops/` (project) / `~/.copilot/skills/agent-loops/` (global)
- **Install:** `./install.sh --project --harnesses=cursor,windsurf,copilot`
- **Capability Mapping:**
  - Typically operates at Harness Tier `T1` (`C_SHELL=true`, `C_SUBAGENT=none`).
  - Use `C2` (`CRITIC_BRIEF.md` fresh-session handoff) for `F3` Adversarial review, full in-session parity for `F2` (`hill-climb.py`) and `F4` Compounding, and checkpointed 1-story sprints + Fresh-Session Handoff Prompts for `F5`.
