<#
.SYNOPSIS
    一键安装 neu-cn-thesis-skills 到主流 AI Agent / IDE 的 Skills 目录（Windows PowerShell）。

.DESCRIPTION
    支持安装到以下目标：
      - claude       : ~/.claude/skills/
      - codex        : ~/.codex/skills/ (若设置了 $env:CODEX_HOME 则为 $env:CODEX_HOME/skills/)
      - cursor       : ~/.cursor/skills/
      - antigravity  : ~/.gemini/antigravity/skills/
      - project      : 指定论文项目目录下的 .agents/skills/（需配合 -ProjectDir）
      - all-user     : 同时安装到 claude、codex、cursor、antigravity 四个用户级目录

.EXAMPLE
    .\scripts\install.ps1 -Target claude
    .\scripts\install.ps1 -Target codex -Force
    .\scripts\install.ps1 -Target project -ProjectDir "D:\my-thesis"
#>
[CmdletBinding()]
param(
    [ValidateSet("claude", "codex", "cursor", "antigravity", "project", "all-user")]
    [string]$Target = "claude",

    [string]$ProjectDir = "",

    [switch]$Force
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$SkillsSrc = Join-Path $RepoRoot "skills"

if (-not (Test-Path -LiteralPath $SkillsSrc)) {
    Write-Error "未找到源 skills 目录：$SkillsSrc"
    exit 1
}

function Get-TargetDirs {
    param([string]$T, [string]$Proj)
    $homeDir = $env:USERPROFILE
    $codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $homeDir ".codex" }

    switch ($T) {
        "claude"      { return @(Join-Path $homeDir ".claude\skills") }
        "codex"       { return @(Join-Path $codexHome "skills") }
        "cursor"      { return @(Join-Path $homeDir ".cursor\skills") }
        "antigravity" { return @(Join-Path $homeDir ".gemini\antigravity\skills") }
        "project" {
            if (-not $Proj) {
                throw "当 -Target 为 project 时，必须指定 -ProjectDir <论文目录路径>。"
            }
            return @(Join-Path $Proj ".agents\skills")
        }
        "all-user" {
            return @(
                (Join-Path $homeDir ".claude\skills"),
                (Join-Path $codexHome "skills"),
                (Join-Path $homeDir ".cursor\skills"),
                (Join-Path $homeDir ".gemini\antigravity\skills")
            )
        }
    }
}

$skillDirs = Get-ChildItem -LiteralPath $SkillsSrc -Directory | Where-Object {
    Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md")
}

if (-not $skillDirs) {
    Write-Error "未在 $SkillsSrc 下发现包含 SKILL.md 的有效技能目录。"
    exit 1
}

$destRoots = Get-TargetDirs -T $Target -Proj $ProjectDir

foreach ($destRoot in $destRoots) {
    if (-not (Test-Path -LiteralPath $destRoot)) {
        New-Item -ItemType Directory -Path $destRoot -Force | Out-Null
    }
    Write-Host "==> 安装目标：$destRoot" -ForegroundColor Cyan

    foreach ($skill in $skillDirs) {
        $destSkill = Join-Path $destRoot $skill.Name
        if (Test-Path -LiteralPath $destSkill) {
            if (-not $Force) {
                Write-Host "  [跳过] $($skill.Name) 已存在（如需覆盖请加 -Force）" -ForegroundColor Yellow
                continue
            }
            Remove-Item -LiteralPath $destSkill -Recurse -Force
        }
        Copy-Item -LiteralPath $skill.FullName -Destination $destSkill -Recurse -Force
        Write-Host "  [已安装] $($skill.Name) -> $destSkill" -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "安装完成！提示：离线 Python 检测与检索工具位于：$RepoRoot\tools\neu-thesis-toolkit\" -ForegroundColor Cyan
Write-Host "建议将该仓库路径保留在本地，以便在任意论文目录中运行 neu_thesis_check.py / neu_portal_search.py。" -ForegroundColor Gray
