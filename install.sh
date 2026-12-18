#!/bin/sh
# Zero-dependency universal POSIX installer for agent-loops (agentskills.io/v1)
# Single canonical store (.agents/skills/agent-loops or ~/.agents/skills/agent-loops)
# with safe relative project symlinks, space-safe manifest handling, and --auto detection.
set -eu

SKILL_NAME="agent-loops"
SCOPE="project"
MODE="symlink"
AUTO="false"
HARNESSES=""
ACTION="install"
FORCE="false"
SOURCE_DIR=""

usage() {
  cat <<'EOF'
Usage: install.sh [options]
  --project              Install into ./.agents/skills/agent-loops (default)
  --global, -g           Install into ~/.agents/skills/agent-loops
  --auto                 Auto-detect installed harnesses and link only those
  --harnesses=LIST       Comma-separated list: claude,codex,antigravity,grok,cursor,windsurf,copilot
  --mode=symlink|copy    Link mode for harness fan-out (default: symlink)
  --source=DIR           Install from local repo or skill directory
  --doctor               Verify installed skill, symlinks, and Python 3.9+
  --uninstall            Remove managed links and canonical install via manifest
  --force                Overwrite existing unmanaged directory
  -h, --help             Show help
EOF
}

for arg in "$@"; do
  case "$arg" in
    --project) SCOPE="project" ;;
    --global|-g) SCOPE="global" ;;
    --auto) AUTO="true" ;;
    --harnesses=*) HARNESSES="${arg#*=}" ;;
    --mode=*) MODE="${arg#*=}" ;;
    --source=*) SOURCE_DIR="${arg#*=}" ;;
    --doctor) ACTION="doctor" ;;
    --uninstall) ACTION="uninstall" ;;
    --force) FORCE="true" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; usage; exit 2 ;;
  esac
done

if [ "$SCOPE" = "global" ]; then
  CANONICAL="$HOME/.agents/skills/$SKILL_NAME"
else
  CANONICAL="$(pwd)/.agents/skills/$SKILL_NAME"
fi
MANIFEST="$CANONICAL/.install-manifest.json"
LINKS_TXT="$CANONICAL/.install-links.txt"

if [ "$ACTION" = "doctor" ]; then
  echo "Checking agent-loops ($SCOPE)..."
  if [ -f "$CANONICAL/SKILL.md" ]; then
    echo "  [OK] Canonical SKILL.md: $CANONICAL/SKILL.md"
  else
    echo "  [FAIL] Missing $CANONICAL/SKILL.md" >&2
    exit 1
  fi
  if command -v python3 >/dev/null 2>&1; then
    echo "  [OK] Python: $(python3 --version)"
  else
    echo "  [WARN] python3 not found (optional deterministic scripts require Python 3.9+)"
  fi
  if [ -f "$MANIFEST" ]; then
    echo "  [OK] Manifest: $MANIFEST"
  else
    echo "  [WARN] No manifest found"
  fi
  exit 0
fi

if [ "$ACTION" = "uninstall" ]; then
  if [ ! -f "$MANIFEST" ] && [ ! -f "$LINKS_TXT" ]; then
    echo "Nothing managed to uninstall at $CANONICAL"
    exit 0
  fi
  if [ -f "$LINKS_TXT" ]; then
    while IFS= read -r lnk; do
      [ -z "$lnk" ] && continue
      if [ -L "$lnk" ] || [ -d "$lnk" ]; then
        rm -rf "$lnk"
        echo "  Removed link: $lnk"
      fi
    done < "$LINKS_TXT"
  elif [ -f "$MANIFEST" ] && command -v python3 >/dev/null 2>&1; then
    python3 - "$MANIFEST" <<'PY' | while IFS= read -r lnk; do
import json, sys
for p in json.load(open(sys.argv[1], encoding="utf-8")).get("links", []):
    print(p)
PY
      [ -z "$lnk" ] && continue
      if [ -L "$lnk" ] || [ -d "$lnk" ]; then
        rm -rf "$lnk"
        echo "  Removed link: $lnk"
      fi
    done
  fi
  rm -rf "$CANONICAL"
  echo "Uninstalled $SKILL_NAME ($SCOPE)."
  exit 0
fi

# Resolve source skill directory & optional adapters/runners.json (install action only)
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_ROOT=""
if [ -z "$SOURCE_DIR" ]; then
  if [ -f "$SCRIPT_DIR/skills/$SKILL_NAME/SKILL.md" ]; then
    SOURCE_DIR="$SCRIPT_DIR/skills/$SKILL_NAME"
    REPO_ROOT="$SCRIPT_DIR"
  else
    echo "Error: Could not locate skills/$SKILL_NAME/SKILL.md. Pass --source=<dir>." >&2
    exit 1
  fi
else
  # Normalize if user passed repo root instead of skills/agent-loops
  if [ -f "$SOURCE_DIR/skills/$SKILL_NAME/SKILL.md" ]; then
    REPO_ROOT="$SOURCE_DIR"
    SOURCE_DIR="$SOURCE_DIR/skills/$SKILL_NAME"
  elif [ -f "$SOURCE_DIR/SKILL.md" ]; then
    CAND_ROOT=$(CDPATH= cd -- "$SOURCE_DIR/../.." 2>/dev/null && pwd || true)
    [ -f "$CAND_ROOT/adapters/runners.json" ] && REPO_ROOT="$CAND_ROOT"
  else
    echo "Error: Neither $SOURCE_DIR/SKILL.md nor $SOURCE_DIR/skills/$SKILL_NAME/SKILL.md exists." >&2
    exit 1
  fi
fi

detect_harnesses() {
  list=""
  add() {
    case ",$list," in *,"$1",*) ;; *) list="${list:+$list,}$1" ;; esac
  }
  if [ "$SCOPE" = "global" ]; then
    ([ -d "$HOME/.claude" ] || command -v claude >/dev/null 2>&1) && add claude
    ([ -d "$HOME/.codex" ] || command -v codex >/dev/null 2>&1) && add codex
    ([ -d "$HOME/.gemini" ] || command -v agy >/dev/null 2>&1) && add antigravity
    ([ -d "$HOME/.grok" ] || command -v grok >/dev/null 2>&1) && add grok
    [ -d "$HOME/.cursor" ] && add cursor
    [ -d "$HOME/.codeium/windsurf" ] && add windsurf
    [ -d "$HOME/.copilot" ] && add copilot
  else
    ([ -d ".claude" ] || command -v claude >/dev/null 2>&1) && add claude
    [ -d ".cursor" ] && add cursor
    [ -d ".windsurf" ] && add windsurf
    [ -d ".github" ] && add copilot
  fi
  printf '%s' "$list"
}

target_path_for() {
  h="$1"
  if [ "$SCOPE" = "global" ]; then
    case "$h" in
      claude) printf '%s' "$HOME/.claude/skills/$SKILL_NAME" ;;
      codex) printf '%s' "$HOME/.codex/skills/$SKILL_NAME" ;;
      antigravity) printf '%s' "$HOME/.gemini/config/skills/$SKILL_NAME" ;;
      grok) printf '%s' "$HOME/.grok/skills/$SKILL_NAME" ;;
      cursor) printf '%s' "$HOME/.cursor/skills/$SKILL_NAME" ;;
      windsurf) printf '%s' "$HOME/.codeium/windsurf/skills/$SKILL_NAME" ;;
      copilot) printf '%s' "$HOME/.copilot/skills/$SKILL_NAME" ;;
      *) printf '' ;;
    esac
  else
    case "$h" in
      claude) printf '%s' "$(pwd)/.claude/skills/$SKILL_NAME" ;;
      cursor) printf '%s' "$(pwd)/.cursor/skills/$SKILL_NAME" ;;
      windsurf) printf '%s' "$(pwd)/.windsurf/skills/$SKILL_NAME" ;;
      copilot) printf '%s' "$(pwd)/.github/skills/$SKILL_NAME" ;;
      codex|antigravity|grok) printf '' ;;
      *) printf '' ;;
    esac
  fi
}

if [ -e "$CANONICAL" ] && [ ! -f "$MANIFEST" ] && [ "$FORCE" != "true" ]; then
  echo "Error: $CANONICAL exists and is unmanaged. Re-run with --force to overwrite." >&2
  exit 1
fi

mkdir -p "$(dirname "$CANONICAL")"
rm -rf "$CANONICAL"
cp -R "$SOURCE_DIR" "$CANONICAL"
chmod +x "$CANONICAL"/scripts/*.py 2>/dev/null || true

# Copy optional adapters/runners.json alongside installed skill so presets work out-of-the-box
if [ -n "$REPO_ROOT" ] && [ -f "$REPO_ROOT/adapters/runners.json" ]; then
  cp "$REPO_ROOT/adapters/runners.json" "$CANONICAL/.adapters-runners.json"
fi

if [ "$AUTO" = "true" ] && [ -z "$HARNESSES" ]; then
  HARNESSES="$(detect_harnesses)"
fi

: > "$LINKS_TXT"
OLD_IFS="$IFS"
IFS=","
for h in $HARNESSES; do
  [ -z "$h" ] && continue
  tpath="$(target_path_for "$h")"
  [ -z "$tpath" ] && continue
  mkdir -p "$(dirname "$tpath")"
  if [ -e "$tpath" ] || [ -L "$tpath" ]; then
    if [ -L "$tpath" ] || [ "$FORCE" = "true" ]; then
      rm -rf "$tpath"
    else
      echo "  [SKIP] Unmanaged target exists: $tpath (use --force)"
      continue
    fi
  fi
  if [ "$MODE" = "copy" ]; then
    cp -R "$CANONICAL" "$tpath"
  else
    if [ "$SCOPE" = "project" ]; then
      # Portable relative symlink from .<harness>/skills/agent-loops -> ../../.agents/skills/agent-loops
      ln -s "../../.agents/skills/$SKILL_NAME" "$tpath"
    else
      ln -s "$CANONICAL" "$tpath"
    fi
  fi
  echo "  Linked ($h): $tpath"
  printf '%s\n' "$tpath" >> "$LINKS_TXT"
done
IFS="$OLD_IFS"

if command -v python3 >/dev/null 2>&1; then
  python3 - "$MANIFEST" "$SKILL_NAME" "$SCOPE" "$MODE" "$CANONICAL" "$LINKS_TXT" <<'PY'
import json, sys
manifest, name, scope, mode, canonical, links_txt = sys.argv[1:7]
links = [ln for ln in open(links_txt, encoding="utf-8").read().splitlines() if ln]
with open(manifest, "w", encoding="utf-8") as fh:
    json.dump({"name": name, "version": "1.0.0", "scope": scope, "mode": mode, "canonical": canonical, "links": links}, fh, indent=2)
    fh.write("\n")
PY
else
  printf '{"name":"%s","version":"1.0.0","scope":"%s","mode":"%s"}\n' "$SKILL_NAME" "$SCOPE" "$MODE" > "$MANIFEST"
fi

echo "Installed $SKILL_NAME ($SCOPE) -> $CANONICAL"
