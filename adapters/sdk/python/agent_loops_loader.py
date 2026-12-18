"""Zero-dependency progressive-disclosure loader for custom Python LLM/Agent SDKs."""
from __future__ import annotations

from pathlib import Path

FAMILY_FILES = {
    "F1": "01-reasoning-search.md",
    "F2": "02-optimization-discovery.md",
    "F3": "03-adversarial-simulation.md",
    "F4": "04-compounding-self-improving.md",
    "F5": "05-industrial-fleet.md",
    "HYBRID": "90-hybrid-and-degradation.md",
}


class AgentLoopsLoader:
    def __init__(self, skill_dir: str | Path):
        self.skill_dir = Path(skill_dir).resolve()
        if not (self.skill_dir / "SKILL.md").exists():
            raise FileNotFoundError(f"SKILL.md not found in {self.skill_dir}")

    def load_router(self) -> str:
        """Tier 1: Load only the <=1,200-token SKILL.md router."""
        return (self.skill_dir / "SKILL.md").read_text(encoding="utf-8")

    def load_playbook(self, family: str, include_degradation: bool = False) -> str:
        """Tier 2: Lazy-load ONLY the chosen loop family playbook after HITL approval."""
        key = family.upper()
        if key not in FAMILY_FILES:
            raise ValueError(f"Unknown family '{family}'. Expected one of {sorted(FAMILY_FILES)}")
        text = (self.skill_dir / "references" / FAMILY_FILES[key]).read_text(encoding="utf-8")
        if include_degradation and key != "HYBRID":
            deg = (self.skill_dir / "references" / FAMILY_FILES["HYBRID"]).read_text(encoding="utf-8")
            text = f"{text}\n\n---\n\n{deg}"
        return text

    def script_path(self, script_name: str) -> Path:
        path = self.skill_dir / "scripts" / script_name
        if not path.exists():
            raise FileNotFoundError(f"Script not found: {path}")
        return path
