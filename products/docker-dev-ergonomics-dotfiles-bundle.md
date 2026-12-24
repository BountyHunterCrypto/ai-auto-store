# Docker & Compose Ergonomics Dotfiles Bundle (Single-File .sh)

## Idempotent Single-File Installer (--dry-run, Backup & --uninstall)

Save all code blocks from this document in order into `install-docker-ergonomics.sh` (`chmod +x`), then run:

- Preview changes: `./install-docker-ergonomics.sh --dry-run`
- Install / re-run idempotently: `./install-docker-ergonomics.sh`
- Uninstall & restore backups: `./install-docker-ergonomics.sh --uninstall`
- Flags: `--dry-run`, `--uninstall`, `--config-dir PATH` (default `~/.config/docker-ergonomics`), `--docker-config PATH` (default `${DOCKER_CONFIG:-$HOME/.docker}/config.json`), `--rc FILE` (repeatable), `--no-rc`, `--no-config`, `-h|--help`

```bash
#!/usr/bin/env bash
set -euo pipefail

APP_NAME="docker-ergonomics"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/${APP_NAME}"
DOCKER_CONFIG_FILE="${DOCKER_CONFIG:-$HOME/.docker}/config.json"
MANIFEST_FILE=""
BACKUP_ROOT=""
DRY_RUN=0
UNINSTALL=0
MANAGE_RC=1
MANAGE_DOCKER_CONFIG=1
CUSTOM_RC_FILES=()

MARKER_BEGIN="# >>> docker-ergonomics >>>"
MARKER_END="# <<< docker-ergonomics <<<"
TIMESTAMP="$(date +%Y%m%dT%H%M%S)"

usage() {
  cat <<'EOF'
Usage: install-docker-ergonomics.sh [options]
  --dry-run               Show planned changes without modifying files
  --uninstall             Remove managed files, rc blocks, and restore backups
  --config-dir PATH       Install bundle directory (default: ~/.config/docker-ergonomics)
  --docker-config PATH    Docker config.json path (default: ${DOCKER_CONFIG:-~/.docker}/config.json)
  --rc FILE               Target shell rc file (repeatable; overrides auto-detection)
  --no-rc                 Skip shell rc sourcing block management
  --no-config             Skip ~/.docker/config.json updates
  -h, --help              Show this help
EOF
}

log()  { printf '[%s] %s\n' "$APP_NAME" "$*"; }
warn() { printf '[%s] WARN: %s\n' "$APP_NAME" "$*" >&2; }
die()  { printf '[%s] ERROR: %s\n' "$APP_NAME" "$*" >&2; exit 1; }

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --uninstall) UNINSTALL=1 ;;
    --config-dir) shift; [ "$#" -gt 0 ] || die "--config-dir requires a path"; CONFIG_DIR="$1" ;;
    --docker-config) shift; [ "$#" -gt 0 ] || die "--docker-config requires a path"; DOCKER_CONFIG_FILE="$1" ;;
    --rc) shift; [ "$#" -gt 0 ] || die "--rc requires a path"; CUSTOM_RC_FILES+=("$1") ;;
    --no-rc) MANAGE_RC=0 ;;
    --no-config) MANAGE_DOCKER_CONFIG=0 ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown flag: $1" ;;
  esac
  shift
done

MANIFEST_FILE="${CONFIG_DIR}/manifest"
BACKUP_ROOT="${CONFIG_DIR}/backups/${TIMESTAMP}"

run_cmd() {
  if [ "$DRY_RUN" -eq 1 ]; then
    log "[dry-run] $*"
    return 0
  fi
  "$@"
}

record_manifest() {
  local entry="$1"
  [ "$DRY_RUN" -eq 1 ] && return 0
  mkdir -p "$CONFIG_DIR"
  touch "$MANIFEST_FILE"
  if ! grep -Fxq "$entry" "$MANIFEST_FILE"; then
    printf '%s\n' "$entry" >> "$MANIFEST_FILE"
  fi
}

backup_once_for_target() {
  local target="$1"
  if [ -f "$MANIFEST_FILE" ] && grep -q "^BACKUP:${target}:" "$MANIFEST_FILE"; then
    return 0
  fi
  if [ ! -e "$target" ]; then
    record_manifest "BACKUP:${target}:NONE"
    return 0
  fi
  local safe_name
  safe_name="$(printf '%s' "$target" | tr '/:' '__')"
  local dst="${BACKUP_ROOT}/${safe_name}"
  if [ "$DRY_RUN" -eq 1 ]; then
    log "[dry-run] backup $target -> $dst"
    return 0
  fi
  mkdir -p "$BACKUP_ROOT"
  cp -p "$target" "$dst"
  record_manifest "BACKUP:${target}:${dst}"
  log "backed up $target -> $dst"
}

write_managed_file() {
  local target="$1"
  local mode="$2"
  local tmp
  tmp="$(mktemp)"
  cat > "$tmp"

  if [ -f "$target" ] && cmp -s "$tmp" "$target"; then
    rm -f "$tmp"
    record_manifest "FILE:${target}"
    log "unchanged $target"
    return 0
  fi

  if [ "$DRY_RUN" -eq 1 ]; then
    log "[dry-run] write $target (mode $mode)"
    rm -f "$tmp"
    return 0
  fi

  mkdir -p "$(dirname "$target")"
  if [ -e "$target" ]; then
    backup_once_for_target "$target"
  fi
  mv "$tmp" "$target"
  chmod "$mode" "$target"
  record_manifest "FILE:${target}"
  log "wrote $target"
}

strip_marker_block() {
  local file="$1"
  [ -f "$file" ] || return 0
  grep -Fq "$MARKER_BEGIN" "$file" || return 0

  if [ "$DRY_RUN" -eq 1 ]; then
    log "[dry-run] remove marker block from $file"
    return 0
  fi

  local tmp
  tmp="$(mktemp)"
  awk -v b="$MARKER_BEGIN" -v e="$MARKER_END" '
    $0 == b { skip=1; next }
    $0 == e { skip=0; next }
    !skip { print }
  ' "$file" > "$tmp"
  cp -p "$file" "${file}.${APP_NAME}.pre-uninstall"
  mv "$tmp" "$file"
  log "removed marker block from $file (copy: ${file}.${APP_NAME}.pre-uninstall)"
}

detect_rc_files() {
  if [ "${#CUSTOM_RC_FILES[@]}" -gt 0 ]; then
    printf '%s\n' "${CUSTOM_RC_FILES[@]}"
    return 0
  fi
  local found=0
  for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
    if [ -f "$rc" ]; then
      printf '%s\n' "$rc"
      found=1
    fi
  done
  if [ "$found" -eq 0 ]; then
    case "${SHELL:-/bin/bash}" in
      *zsh) printf '%s\n' "$HOME/.zshrc" ;;
      *)    printf '%s\n' "$HOME/.bashrc" ;;
    esac
  fi
}

do_uninstall() {
  if [ ! -f "$MANIFEST_FILE" ]; then
    warn "No manifest at $MANIFEST_FILE; nothing to uninstall."
    return 0
  fi

  while IFS= read -r line; do
    case "$line" in
      RC:*)
        strip_marker_block "${line#RC:}"
        ;;
    esac
  done < "$MANIFEST_FILE"

  while IFS= read -r line; do
    case "$line" in
      FILE:*)
        local f="${line#FILE:}"
        if [ -e "$f" ]; then
          run_cmd rm -f "$f"
          log "removed $f"
        fi
        ;;
    esac
  done < "$MANIFEST_FILE"

  while IFS= read -r line; do
    case "$line" in
      BACKUP:*)
        local rest="${line#BACKUP:}"
        local target="${rest%%:*}"
        local bkp="${rest#*:}"
        if [ "$target" = "$DOCKER_CONFIG_FILE" ] || [ ! -e "$target" ]; then
          if [ "$bkp" = "NONE" ]; then
            if [ -e "$target" ]; then
              run_cmd mv "$target" "${target}.${APP_NAME}.pre-uninstall"
              log "moved created file $target -> ${target}.${APP_NAME}.pre-uninstall"
            fi
          elif [ -f "$bkp" ]; then
            if [ "$DRY_RUN" -eq 1 ]; then
              log "[dry-run] restore $bkp -> $target"
            else
              [ -e "$target" ] && cp -p "$target" "${target}.${APP_NAME}.pre-uninstall"
              cp -p "$bkp" "$target"
              log "restored $target from $bkp"
            fi
          fi
        fi
        ;;
    esac
  done < "$MANIFEST_FILE"

  run_cmd rm -f "$MANIFEST_FILE"
  if [ "$DRY_RUN" -eq 0 ]; then
    log "backups retained at ${CONFIG_DIR}/backups (remove manually if no longer needed)"
    rmdir "$CONFIG_DIR" 2>/dev/null || true
  fi
  log "uninstall complete"
}
```

## Custom ~/.docker/config.json Formats & Detach Keys (ctrl-q,q)

Merges only formatting and `detachKeys` into `${DOCKER_CONFIG:-~/.docker}/config.json` while preserving `auths`, `credsStore`, `credHelpers`, `currentContext`, and CLI plugin settings. Uses `jq` first, `python3` fallback, and skips cleanly with a warning if neither exists.

**Managed JSON keys:**
```json
{
  "detachKeys": "ctrl-q,q",
  "psFormat": "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}",
  "imagesFormat": "table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.CreatedSince}}\t{{.Size}}",
  "statsFormat": "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}",
  "networksFormat": "table {{.ID}}\t{{.Name}}\t{{.Driver}}\t{{.Scope}}",
  "volumesFormat": "table {{.Driver}}\t{{.Name}}\t{{.Scope}}"
}
```

**Installer function (`install_docker_config`):**
```bash
install_docker_config() {
  [ "$MANAGE_DOCKER_CONFIG" -eq 1 ] || return 0

  local patch_json
  read -r -d '' patch_json <<'EOF' || true
{
  "detachKeys": "ctrl-q,q",
  "psFormat": "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}",
  "imagesFormat": "table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.CreatedSince}}\t{{.Size}}",
  "statsFormat": "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}",
  "networksFormat": "table {{.ID}}\t{{.Name}}\t{{.Driver}}\t{{.Scope}}",
  "volumesFormat": "table {{.Driver}}\t{{.Name}}\t{{.Scope}}"
}
EOF

  local src tmp
  tmp="$(mktemp)"
  src="$DOCKER_CONFIG_FILE"
  [ -s "$src" ] || src="/dev/null"

  if command -v jq >/dev/null 2>&1; then
    if [ "$src" = "/dev/null" ]; then
      printf '{}\n' | jq --argjson p "$patch_json" '. + $p' > "$tmp"
    else
      jq --argjson p "$patch_json" '. + $p' "$src" > "$tmp" || { rm -f "$tmp"; die "Invalid JSON in $DOCKER_CONFIG_FILE"; }
    fi
  elif command -v python3 >/dev/null 2>&1; then
    python3 - "$src" "$patch_json" > "$tmp" <<'PYEOF'
import json, sys
src, patch = sys.argv[1], json.loads(sys.argv[2])
if src == "/dev/null":
    data = {}
else:
    with open(src, "r", encoding="utf-8") as f
