# Git Ergonomics & Safe Defaults Dotfiles Bundle (Single-File .sh)


Save as `git-ergonomics.sh` and execute with `bash git-ergonomics.sh --dry-run` before running `bash git-ergonomics.sh`.

```bash
#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=0
VERIFY_ONLY=0
RUN_VERIFY=1
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="${HOME}/.git-ergonomics-backups/${TIMESTAMP}"
BACKUP_CREATED=0

usage() {
  cat <<'EOF'
Usage: git-ergonomics.sh [OPTIONS]

Options:
  -n, --dry-run         Preview backups, version gates, and file writes without modifying $HOME
  -v, --verify          Run verification checks against the active Git configuration only
      --no-verify       Skip post-install verification
      --backup-dir DIR  Override backup destination directory
  -h, --help            Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -n|--dry-run) DRY_RUN=1; shift ;;
    -v|--verify) VERIFY_ONLY=1; shift ;;
    --no-verify) RUN_VERIFY=0; shift ;;
    --backup-dir)
      [[ $# -ge 2 ]] || { echo "Error: --backup-dir requires a path" >&2; exit 2; }
      BACKUP_DIR="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

log()  { printf '[git-ergonomics] %s\n' "$*"; }
warn() { printf '[git-ergonomics] WARN: %s\n' "$*" >&2; }
die()  { printf '[git-ergonomics] ERROR: %s\n' "$*" >&2; exit 1; }

command -v git >/dev/null 2>&1 || die "git binary not found in PATH"

GIT_VER_RAW="$(git --version | awk '{print $3}' | grep -oE '^[0-9]+\.[0-9]+(\.[0-9]+)?' || true)"
[[ -n "${GIT_VER_RAW}" ]] || die "Unable to parse git version from: $(git --version)"

git_version_ge() {
  local required="$1"
  printf '%s\n%s\n' "$required" "$GIT_VER_RAW" | awk -F.
