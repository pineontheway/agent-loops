#!/usr/bin/env python3
"""
Deterministic Static UI & Frontend Hygiene Preflight (Python 3.9+ stdlib only).

Catches common web/UI traps that screenshots alone frequently miss before human review:
  1. svg_missing_dimensions : Inline <svg> inside interactive/nav elements (<button>, <a>, <header>)
                              without explicit width & height attributes (explodes if CSS is cached/delayed).
  2. uncached_local_asset   : Local stylesheet/script references lacking a cache-bust query (?v=...)
                              or content hash in filename (causes stale CSS/HTML mismatch on static hosts).
  3. overflow_x_hidden_root : `overflow-x: hidden` on html/body (masks mobile scrollWidth blowouts and
                              breaks position: sticky; prefer `overflow-x: clip`).
  4. responsive_bare_1fr    : Bare `grid-template-columns: 1fr` inside `@media (max-width: ...)` rules
                              (expands mobile track min-content width; prefer `minmax(0, 1fr)`).

Also emits a ready-to-run headless browser Computed-DOM Telemetry probe via `--emit-dom-probe`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


HASHED_NAME_RE = re.compile(r"[.-][0-9a-f]{6,}\.(?:css|js)$", re.IGNORECASE)
CACHE_QUERY_RE = re.compile(r"[?&](?:v|ver|version|hash|cb)=[^&\s]+", re.IGNORECASE)
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
ROOT_OVERFLOW_RE = re.compile(
    r"(?:^|[},;\s])(?:html|body)(?:\s*,\s*(?:html|body))*\s*\{[^}]*?\boverflow-x\s*:\s*hidden\b",
    re.IGNORECASE | re.DOTALL,
)
MEDIA_MAX_RE = re.compile(r"@media\s*[^{]*max-width[^{]*\{", re.IGNORECASE)
BARE_1FR_RE = re.compile(r"\bgrid-template-columns\s*:\s*1fr\s*(?:;|!important|\})", re.IGNORECASE)


PLAYWRIGHT_DOM_PROBE = r"""// Paste into Playwright/CDP evaluation across 1440x900 (Dark+Light) and 390x844 (Mobile):
const h1 = document.querySelector('h1');
const h1Style = h1 ? getComputedStyle(h1) : null;
const codeEl = document.querySelector('pre code, .term-body, code');
const sections = Array.from(document.querySelectorAll('main > section, section[id]'));
const adjSameBg = [];
for (let i = 0; i + 1 < sections.length; i++) {
  const a = getComputedStyle(sections[i]).backgroundColor;
  const b = getComputedStyle(sections[i + 1]).backgroundColor;
  if (a === b) adjSameBg.push([sections[i].id || i, sections[i + 1].id || (i + 1)]);
}
const maxRightPx = Math.round(
  Math.max(...Array.from(document.querySelectorAll('header, section, footer, main > *'))
    .map(el => el.getBoundingClientRect().right)) * 10
) / 10;
return {
  viewportW: window.innerWidth,
  maxRightPx,
  trueHorizontalOverflow: maxRightPx > window.innerWidth + 1,
  h1FontSizePx: h1Style ? parseFloat(h1Style.fontSize) : null,
  h1LinesApprox: h1 && h1Style ? Math.round(h1.getBoundingClientRect().height / parseFloat(h1Style.lineHeight)) : null,
  codeFontSizePx: codeEl ? parseFloat(getComputedStyle(codeEl).fontSize) : null,
  adjacentSameBgPairs: adjSameBg,
  imagesAllLoaded: Array.from(document.images).every(img => img.complete && img.naturalWidth > 0),
};
"""


class StaticHtmlAuditor(HTMLParser):
    """Inspect inline interactive <svg> dimensions and local CSS/JS cache-busting."""

    def __init__(self, rel_path: str, require_cache_bust: bool) -> None:
        super().__init__(convert_charrefs=True)
        self.rel_path = rel_path
        self.require_cache_bust = require_cache_bust
        self.stack: list[str] = []
        self.findings: list[dict[str, Any]] = []

    def _is_local_asset(self, ref: str) -> bool:
        ref = ref.strip()
        if not ref or ref.startswith(("#", "data:", "mailto:", "tel:", "javascript:")):
            return False
        if re.match(r"^(?:https?:)?//", ref, re.IGNORECASE):
            return False
        return True

    def _has_cache_bust(self, ref: str) -> bool:
        if CACHE_QUERY_RE.search(ref):
            return True
        path_only = ref.split("?", 1)[0].split("#", 1)[0]
        return bool(HASHED_NAME_RE.search(path_only))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        line, _ = self.getpos()

        if t == "svg":
            inside_interactive = any(p in ("button", "a", "header", "nav") for p in self.stack)
            if inside_interactive and not (attr_map.get("width") and attr_map.get("height")):
                cls = attr_map.get("class", "")
                if not re.search(r"\b(overlay|canvas|chart|bg|stage)\b", cls, re.IGNORECASE):
                    self.findings.append({
                        "file": self.rel_path,
                        "line": line,
                        "rule": "svg_missing_dimensions",
                        "severity": "P1",
                        "message": "Inline <svg> inside interactive/nav element lacks explicit width and height attributes.",
                    })

        if self.require_cache_bust:
            if t == "link" and "stylesheet" in attr_map.get("rel", "").lower():
                href = attr_map.get("href", "")
                if self._is_local_asset(href) and not self._has_cache_bust(href):
                    self.findings.append({
                        "file": self.rel_path,
                        "line": line,
                        "rule": "uncached_local_asset",
                        "severity": "P1",
                        "message": f"Local stylesheet '{href}' lacks a cache-bust query (?v=...) or content hash.",
                    })
            elif t == "script" and attr_map.get("src"):
                src = attr_map.get("src", "")
                if self._is_local_asset(src) and not self._has_cache_bust(src):
                    self.findings.append({
                        "file": self.rel_path,
                        "line": line,
                        "rule": "uncached_local_asset",
                        "severity": "P1",
                        "message": f"Local script '{src}' lacks a cache-bust query (?v=...) or content hash.",
                    })

        if t not in ("meta", "link", "img", "br", "hr", "input", "source", "area", "base", "col", "embed", "param", "track", "wbr"):
            self.stack.append(t)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] == t:
                del self.stack[i:]
                break


def _extract_media_blocks(css: str) -> list[tuple[int, str]]:
    """Return list of (start_line, block_body) for @media (...max-width...) blocks."""
    blocks: list[tuple[int, str]] = []
    for m in MEDIA_MAX_RE.finditer(css):
        start_idx = m.end()
        depth = 1
        i = start_idx
        n = len(css)
        while i < n and depth > 0:
            ch = css[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            i += 1
        start_line = css.count("\n", 0, m.start()) + 1
        blocks.append((start_line, css[start_idx : max(start_idx, i - 1)]))
    return blocks


def audit_css(path: Path, rel_path: str) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    cleaned = CSS_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), raw)
    findings: list[dict[str, Any]] = []

    for m in ROOT_OVERFLOW_RE.finditer(cleaned):
        line = cleaned.count("\n", 0, m.start()) + 1
        findings.append({
            "file": rel_path,
            "line": line,
            "rule": "overflow_x_hidden_root",
            "severity": "P1",
            "message": "Avoid `overflow-x: hidden` on html/body (masks mobile scrollWidth blowouts); use `overflow-x: clip`.",
        })

    for block_line, body in _extract_media_blocks(cleaned):
        for m in BARE_1FR_RE.finditer(body):
            rel_line = body.count("\n", 0, m.start())
            findings.append({
                "file": rel_path,
                "line": block_line + rel_line,
                "rule": "responsive_bare_1fr",
                "severity": "P1",
                "message": "Bare `grid-template-columns: 1fr` inside max-width media query can blow out mobile width; use `minmax(0, 1fr)`.",
            })

    return findings


def audit_directory(target_dir: Path, require_cache_bust: bool) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    html_files = sorted(target_dir.rglob("*.html"))
    css_files = sorted(target_dir.rglob("*.css"))

    for hf in html_files:
        rel = hf.relative_to(target_dir).as_posix()
        parser = StaticHtmlAuditor(rel, require_cache_bust=require_cache_bust)
        parser.feed(hf.read_text(encoding="utf-8", errors="replace"))
        findings.extend(parser.findings)

    for cf in css_files:
        rel = cf.relative_to(target_dir).as_posix()
        findings.extend(audit_css(cf, rel))

    return {
        "status": "PASS" if not findings else "FAIL",
        "directory": str(target_dir),
        "scanned": {"html": len(html_files), "css": len(css_files)},
        "finding_count": len(findings),
        "findings": findings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Static HTML/CSS hygiene gate and browser computed-DOM probe for UI Critic loops."
    )
    ap.add_argument("--dir", help="Target directory containing HTML/CSS assets (e.g. docs or dist)")
    ap.add_argument("--no-cache-bust-check", action="store_true", help="Skip checking local CSS/JS links for cache-busting query or hash")
    ap.add_argument("--emit-dom-probe", action="store_true", help="Print the ready-to-run browser Computed-DOM probe snippet and exit 0")
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    args = ap.parse_args()

    if args.emit_dom_probe:
        print(PLAYWRIGHT_DOM_PROBE)
        return 0

    if not args.dir:
        ap.error("--dir is required unless --emit-dom-probe is set")

    target = Path(args.dir).resolve()
    if not target.is_dir():
        print(json.dumps({"status": "ERROR", "message": f"Directory not found: {target}"}))
        return 2

    result = audit_directory(target, require_cache_bust=not args.no_cache_bust_check)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"ui-audit-check: {result['status']} ({result['finding_count']} findings across {result['scanned']['html']} HTML, {result['scanned']['css']} CSS)")
        for f in result["findings"]:
            print(f"  [{f['severity']}] {f['file']}:{f['line']} ({f['rule']}): {f['message']}")

    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
