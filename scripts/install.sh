#!/usr/bin/env bash
# 一键安装 neu-cn-thesis-skills 到主流 AI Agent / IDE 的 Skills 目录（macOS / Linux）
#
# 用法：
#   ./scripts/install.sh --target claude
#   ./scripts/install.sh --target codex --force
#   ./scripts/install.sh --target project --project-dir /path/to/my-thesis
#   ./scripts/install.sh --target all-user --force

set -euo pipefail

TARGET="claude"
PROJECT_DIR=""
FORCE=0

usage() {
  cat <<'EOF'
用法: ./scripts/install.sh [选项]

选项:
  --target <claude|codex|cursor|antigravity|project|all-user>  安装目标（默认: claude）
  --project-dir <目录>                                         当 target=project 时指定论文项目目录
  --force                                                      覆盖已存在的同名 Skill
  -h, --help                                                   显示帮助
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      TARGET="${2:-}"
      shift 2
      ;;
    --project-dir)
      PROJECT_DIR="${2:-}"
      shift 2
      ;;
    --force)
      FORCE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "未知参数: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"

if [[ ! -d "${SKILLS_SRC}" ]]; then
  echo "错误: 未找到源 skills 目录: ${SKILLS_SRC}" >&2
  exit 1
fi

CODEX_BASE="${CODEX_HOME:-${HOME}/.codex}"
DEST_ROOTS=()

case "${TARGET}" in
  claude)
    DEST_ROOTS=("${HOME}/.claude/skills")
    ;;
  codex)
    DEST_ROOTS=("${CODEX_BASE}/skills")
    ;;
  cursor)
    DEST_ROOTS=("${HOME}/.cursor/skills")
    ;;
  antigravity)
    DEST_ROOTS=("${HOME}/.gemini/antigravity/skills")
    ;;
  project)
    if [[ -z "${PROJECT_DIR}" ]]; then
      echo "错误: --target project 时必须指定 --project-dir <目录>" >&2
      exit 2
    fi
    DEST_ROOTS=("${PROJECT_DIR}/.agents/skills")
    ;;
  all-user)
    DEST_ROOTS=(
      "${HOME}/.claude/skills"
      "${CODEX_BASE}/skills"
      "${HOME}/.cursor/skills"
      "${HOME}/.gemini/antigravity/skills"
    )
    ;;
  *)
    echo "错误: 不支持的目标 '${TARGET}'" >&2
    usage >&2
    exit 2
    ;;
esac

for dest_root in "${DEST_ROOTS[@]}"; do
  mkdir -p "${dest_root}"
  echo "==> 安装目标: ${dest_root}"
  for skill_dir in "${SKILLS_SRC}"/*; do
    [[ -d "${skill_dir}" && -f "${skill_dir}/SKILL.md" ]] || continue
    skill_name="$(basename "${skill_dir}")"
    dest_skill="${dest_root}/${skill_name}"
    if [[ -e "${dest_skill}" ]]; then
      if [[ "${FORCE}" -ne 1 ]]; then
        echo "  [跳过] ${skill_name} 已存在（如需覆盖请加 --force）"
        continue
      fi
      rm -rf "${dest_skill}"
    fi
    cp -R "${skill_dir}" "${dest_skill}"
    echo "  [已安装] ${skill_name} -> ${dest_skill}"
  done
done

echo ""
echo "安装完成！离线 Python 工具包位于: ${REPO_ROOT}/tools/neu-thesis-toolkit/"
