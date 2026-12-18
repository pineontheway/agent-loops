/** Zero-dependency progressive-disclosure loader for custom TypeScript/Node agent SDKs. */
import fs from "node:fs";
import path from "node:path";

export type LoopFamily = "F1" | "F2" | "F3" | "F4" | "F5" | "HYBRID";

const FAMILY_FILES: Record<LoopFamily, string> = {
  F1: "01-reasoning-search.md",
  F2: "02-optimization-discovery.md",
  F3: "03-adversarial-simulation.md",
  F4: "04-compounding-self-improving.md",
  F5: "05-industrial-fleet.md",
  HYBRID: "90-hybrid-and-degradation.md",
};

export class AgentLoopsLoader {
  readonly skillDir: string;

  constructor(skillDir: string) {
    this.skillDir = path.resolve(skillDir);
    if (!fs.existsSync(path.join(this.skillDir, "SKILL.md"))) {
      throw new Error(`SKILL.md not found in ${this.skillDir}`);
    }
  }

  /** Tier 1: Load only the <=1,200-token SKILL.md router. */
  loadRouter(): string {
    return fs.readFileSync(path.join(this.skillDir, "SKILL.md"), "utf8");
  }

  /** Tier 2: Lazy-load ONLY the chosen loop family playbook after HITL approval. */
  loadPlaybook(family: LoopFamily, includeDegradation = false): string {
    const base = fs.readFileSync(
      path.join(this.skillDir, "references", FAMILY_FILES[family]),
      "utf8"
    );
    if (includeDegradation && family !== "HYBRID") {
      const deg = fs.readFileSync(
        path.join(this.skillDir, "references", FAMILY_FILES.HYBRID),
        "utf8"
      );
      return `${base}\n\n---\n\n${deg}`;
    }
    return base;
  }

  scriptPath(scriptName: string): string {
    const p = path.join(this.skillDir, "scripts", scriptName);
    if (!fs.existsSync(p)) {
      throw new Error(`Script not found: ${p}`);
    }
    return p;
  }
}
