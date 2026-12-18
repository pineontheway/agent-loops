# `agent-loops` Repository Engineering Rules (`AGENTS.md`)

1. **Progressive Disclosure Caps (CI-Enforced):** Keep `skills/agent-loops/SKILL.md` <= 140 lines and <= 1,200 estimated tokens; keep every `skills/agent-loops/references/*.md` <= 2,000 tokens.
2. **100% Vendor-Neutral Core:** Never put vendor CLI flags or tool names inside `skills/agent-loops/SKILL.md`, `references/*.md`, or core scripts (`ralph-loop.py`, `hill-climb.py`, `verify-receipt.py`, `backpressure-run.py`, `worktree-fleet.py`, `loop-state.py`). All vendor presets belong strictly in `adapters/`.
3. **Zero-Destructive Git Contract:** Never use `git reset --hard`, `git clean -f`, `git checkout -- .`, or `git push --force` anywhere inside `skills/agent-loops/`. Always use scoped `git restore` + targeted unlinking of newly created files inside `MUTABLE_SCOPE`.
4. **Cross-Platform Stdlib Only:** All 7 core scripts under `skills/agent-loops/scripts/` must run on Python 3.9+ stdlib across Linux, macOS, and Windows (no `fcntl`, no GNU `timeout`, no external `pip` packages).
5. **Pre-Commit Backpressure Gate:** Before committing any change, run `python3 evals/tier1_static_lint.py` and `python3 -m unittest discover -s evals -p "tier3_*.py" -v`.
6. **Compounded Pitfalls (Dogfooding v1.0):** Never put bare `%` inside Python `argparse` `help` strings (crashes Python 3.14+); always check unstaged + staged + untracked files (and pre-iteration `before_head`) for `IMMUTABLE_ORACLE` enforcement; use `[IO.Directory]::Delete($path, $false)` for Windows junctions and `while IFS= read -r` for space-safe shell paths.
