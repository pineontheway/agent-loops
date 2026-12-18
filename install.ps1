<#
.SYNOPSIS
  Universal Windows PowerShell installer for agent-loops (agentskills.io/v1).
  Uses canonical store + safe NTFS Directory Junctions (non-recursive removal)
  with automatic copy fallback and unmanaged-directory protection.
#>
param(
  [switch]$Global,
  [switch]$Auto,
  [string]$Harnesses = "",
  [ValidateSet("junction", "copy")] [string]$Mode = "junction",
  [string]$Source = "",
  [switch]$Doctor,
  [switch]$Uninstall,
  [switch]$Force
)

$ErrorActionPreference = "Stop"
$SkillName = "agent-loops"
$Scope = if ($Global) { "global" } else { "project" }
$Canonical = if ($Global) { Join-Path $HOME ".agents\skills\$SkillName" } else { Join-Path (Get-Location) ".agents\skills\$SkillName" }
$Manifest = Join-Path $Canonical ".install-manifest.json"

function Remove-LinkSafely([string]$PathToRemove) {
  if (-not (Test-Path -LiteralPath $PathToRemove)) { return }
  $item = Get-Item -LiteralPath $PathToRemove -Force
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    # Never recurse into NTFS junction target in PowerShell 5.1!
    [IO.Directory]::Delete($PathToRemove, $false)
  } else {
    Remove-Item -LiteralPath $PathToRemove -Recurse -Force
  }
}

if ($Doctor) {
  if (Test-Path -LiteralPath (Join-Path $Canonical "SKILL.md")) { Write-Host "[OK] Canonical SKILL.md: $Canonical\SKILL.md" } else { throw "Missing SKILL.md at $Canonical" }
  $py = Get-Command python -ErrorAction SilentlyContinue
  if ($py) { Write-Host "[OK] Python: $(& python --version)" } else { Write-Warning "Python 3.9+ not found on PATH." }
  exit 0
}

if ($Uninstall) {
  if (Test-Path -LiteralPath $Manifest) {
    $m = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
    foreach ($lnk in $m.links) {
      if (Test-Path -LiteralPath $lnk) { Remove-LinkSafely $lnk; Write-Host "Removed: $lnk" }
    }
    Remove-Item -LiteralPath $Canonical -Recurse -Force
    Write-Host "Uninstalled $SkillName ($Scope)."
  }
  exit 0
}

$RepoRoot = ""
if (-not $Source) {
  $ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
  $Source = Join-Path $ScriptDir "skills\$SkillName"
  $RepoRoot = $ScriptDir
} elseif (Test-Path -LiteralPath (Join-Path $Source "skills\$SkillName\SKILL.md")) {
  $RepoRoot = $Source
  $Source = Join-Path $Source "skills\$SkillName"
} elseif (-not (Test-Path -LiteralPath (Join-Path $Source "SKILL.md"))) {
  throw "Could not find SKILL.md in $Source"
}

if ((Test-Path -LiteralPath $Canonical) -and (-not (Test-Path -LiteralPath $Manifest)) -and (-not $Force)) {
  throw "$Canonical exists and is unmanaged. Re-run with -Force."
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Canonical) | Out-Null
if (Test-Path -LiteralPath $Canonical) { Remove-Item -LiteralPath $Canonical -Recurse -Force }
Copy-Item -Recurse -Force -LiteralPath $Source -Destination $Canonical

if ($RepoRoot -and (Test-Path -LiteralPath (Join-Path $RepoRoot "adapters\runners.json"))) {
  Copy-Item -Force -LiteralPath (Join-Path $RepoRoot "adapters\runners.json") -Destination (Join-Path $Canonical ".adapters-runners.json")
}

$TargetList = @()
if ($Harnesses) {
  $TargetList = $Harnesses.Split(",") | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ }
} elseif ($Auto) {
  if ($Global) {
    if ((Test-Path "$HOME\.claude") -or (Get-Command claude -ErrorAction SilentlyContinue)) { $TargetList += "claude" }
    if ((Test-Path "$HOME\.codex") -or (Get-Command codex -ErrorAction SilentlyContinue)) { $TargetList += "codex" }
    if ((Test-Path "$HOME\.gemini") -or (Get-Command agy -ErrorAction SilentlyContinue)) { $TargetList += "antigravity" }
    if ((Test-Path "$HOME\.grok") -or (Get-Command grok -ErrorAction SilentlyContinue)) { $TargetList += "grok" }
    if (Test-Path "$HOME\.cursor") { $TargetList += "cursor" }
  } else {
    if ((Test-Path ".claude") -or (Get-Command claude -ErrorAction SilentlyContinue)) { $TargetList += "claude" }
    if (Test-Path ".cursor") { $TargetList += "cursor" }
    if (Test-Path ".github") { $TargetList += "copilot" }
  }
}

$Links = @()
foreach ($h in $TargetList) {
  $t = switch ($h) {
    "claude"      { if ($Global) { "$HOME\.claude\skills\$SkillName" } else { Join-Path (Get-Location) ".claude\skills\$SkillName" } }
    "codex"       { if ($Global) { "$HOME\.codex\skills\$SkillName" } else { "" } }
    "antigravity" { if ($Global) { "$HOME\.gemini\config\skills\$SkillName" } else { "" } }
    "grok"        { if ($Global) { "$HOME\.grok\skills\$SkillName" } else { "" } }
    "cursor"      { if ($Global) { "$HOME\.cursor\skills\$SkillName" } else { Join-Path (Get-Location) ".cursor\skills\$SkillName" } }
    "copilot"     { if ($Global) { "$HOME\.copilot\skills\$SkillName" } else { Join-Path (Get-Location) ".github\skills\$SkillName" } }
    default       { "" }
  }
  if (-not $t) { continue }
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $t) | Out-Null
  if (Test-Path -LiteralPath $t) {
    $existing = Get-Item -LiteralPath $t -Force
    $isReparse = [bool]($existing.Attributes -band [IO.FileAttributes]::ReparsePoint)
    if ($isReparse -or $Force) {
      Remove-LinkSafely $t
    } else {
      Write-Warning "Skipping unmanaged existing directory: $t (use -Force)"
      continue
    }
  }
  if ($Mode -eq "junction") {
    try {
      New-Item -ItemType Junction -Path $t -Target $Canonical | Out-Null
    } catch {
      Copy-Item -Recurse -Force -LiteralPath $Canonical -Destination $t
    }
  } else {
    Copy-Item -Recurse -Force -LiteralPath $Canonical -Destination $t
  }
  $Links += $t
  Write-Host "Linked ($h): $t -> $Canonical"
}

@{ name = $SkillName; version = "1.0.0"; scope = $Scope; mode = $Mode; canonical = $Canonical; links = $Links } |
  ConvertTo-Json | Set-Content -Encoding UTF8 $Manifest

Write-Host "Installed $SkillName ($Scope) -> $Canonical"
