# Zero-Dependency POSIX Git Guardrail Hooks Pack

# install.sh one-command hook installer and per-repo toggle

```sh
#!/bin/sh
# install.sh - POSIX Git Guardrail Hooks Pack installer & per-repo toggle
set -eu

HOOKS_SUBDIR="guardrails.d"
BEGIN_MARKER="# >>> GIT-GUARDRAILS-BEGIN >>>"
END_MARKER="# <<< GIT-GUARDRAILS-END <<<"

usage() {
  cat <<'EOF'
Usage: install.sh [OPTIONS] [REPO_PATH]
  --install     Install/update hooks into REPO_PATH (default: current git repo)
  --uninstall   Remove guardrail hooks and wrapper blocks
  --enable      Enable guardrails in REPO_PATH (git config guardrails.enabled true)
  --disable     Disable guardrails in REPO_PATH (git config guardrails.enabled false)
  --status      Show installation and toggle status
  --global      Install to ~/.config/git/guardrails-hooks and set core.hooksPath
  -h, --help    Show this help
EOF
}

die() { printf 'guardrails: error: %s\n' "$1" >&2; exit 1; }
log() { printf 'guardrails: %s\n' "$1"; }

resolve_repo() {
  target="${1:-.}"
  git -C "$target" rev-parse --show-toplevel 2>/dev/null || die "not a git repository: $target"
}

resolve_hooks_dir() {
  repo="$1"
  custom=$(git -C "$repo" config --path --get core.hooksPath 2>/dev/null || true)
  if [ -n "$custom" ]; then
    case "$custom" in
      /*) printf '%s\n' "$custom" ;;
      *)  printf '%s/%s\n' "$repo" "$custom" ;;
    esac
  else
    git_dir=$(git -C "$repo" rev-parse --git-dir)
    case "$git_dir" in
      /*) printf '%s/hooks\n' "$git_dir" ;;
      *)  printf '%s/%s/hooks\n' "$repo" "$git_dir" ;;
    esac
  fi
}

strip_managed_block() {
  file="$1"
  [ -f "$file" ] || return 0
  tmp="${file}.guardrails.tmp.$$"
  awk -v b="$BEGIN_MARKER" -v e="$END_MARKER" '
    $0 == b { skip=1; next }
    $0 == e { skip=0; next }
    !skip { print }
  ' "$file" > "$tmp"
  mv "$tmp" "$file"
}

write_wrapper() {
  hook_file="$1"
  hook_type="$2"
  hooks_dir="$3"
  [ -f "$hook_file" ] || printf '#!/bin/sh\nset -eu\n' > "$hook_file"
  strip_managed_block "$hook_file"
  {
    printf '%s\n' "$BEGIN_MARKER"
    if [ "$hook_type" = "pre-commit" ]; then
      cat <<EOF
if [ "\${GUARDRAILS_SKIP:-0}" != "1" ] && [ "\$(git config --bool --get guardrails.enabled 2>/dev/null || printf true)" = "true" ]; then
  for _gr_script in "$hooks_dir/$HOOKS_SUBDIR"/pre-commit-*.sh; do
    [ -x "\$_gr_script" ] && "\$_gr_script"
  done
fi
EOF
    else
      cat <<EOF
if [ "\${GUARDRAILS_SKIP:-0}" != "1" ] && [ "\$(git config --bool --get guardrails.enabled 2>/dev/null || printf true)" = "true" ]; then
  if [ -x "$hooks_dir/$HOOKS_SUBDIR/pre-push-guard.sh" ]; then
    "$hooks_dir/$HOOKS_SUBDIR/pre-push-guard.sh" "\$@"
  fi
fi
EOF
    fi
    printf '%s\n' "$END_MARKER"
  } >> "$hook_file"
  chmod +x "$hook_file"
}

cmd_install() {
  src_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
  if [ "$GLOBAL" = "1" ]; then
    hooks_dir="${XDG_CONFIG_HOME:-$HOME/.config}/git/guardrails-hooks"
    mkdir -p "$hooks_dir/$HOOKS_SUBDIR"
    git config --global core.hooksPath "$hooks_dir"
    log "configured global core.hooksPath=$hooks_dir"
  else
    repo=$(resolve_repo "$TARGET")
    hooks_dir=$(resolve_hooks_dir "$repo")
    mkdir -p "$hooks_dir/$HOOKS_SUBDIR"
    git -C "$repo" config --local guardrails.enabled true
  fi

  for script in pre-commit-secrets.sh pre-commit-debug-conflicts.sh pre-commit-size-binary.sh pre-push-guard.sh; do
    [ -f "$src_dir/$script" ] || die "missing pack script: $src_dir/$script"
    cp "$src_dir/$script" "$hooks_dir/$HOOKS_SUBDIR/$script"
    chmod +x "$hooks_dir/$HOOKS_SUBDIR/$script"
  done

  write_wrapper "$hooks_dir/pre-commit" "pre-commit" "$hooks_dir"
  write_wrapper "$hooks_dir/pre-push" "pre-push" "$hooks_dir"
  log "installed hooks into $hooks_dir"
}

cmd_uninstall() {
  if [ "$GLOBAL" = "1" ]; then
    hooks_dir="${XDG_CONFIG_HOME:-$HOME/.config}/git/guardrails-hooks"
    git config --global --unset core.hooksPath 2>/dev/null || true
  else
    repo=$(resolve_repo "$TARGET")
    hooks_dir=$(resolve_hooks_dir "$repo")
    git -C "$repo" config --local --unset guardrails.enabled 2>/dev/null || true
  fi
  strip_managed_block "$hooks_dir/pre-commit"
  strip_managed_block "$hooks_dir/pre-push"
  rm -rf "$hooks_dir/$HOOKS_SUBDIR"
  log "uninstalled guardrails from $hooks_dir"
}

cmd_toggle() {
  val="$1"
  repo=$(resolve_repo "$TARGET")
  git -C "$repo" config --local guardrails.enabled "$val"
  log "repo=$repo guardrails.enabled=$val"
}

cmd_status() {
  repo=$(resolve_repo "$TARGET")
  hooks_dir=$(resolve_hooks_dir "$repo")
  enabled=$(git -C "$repo" config --bool --get guardrails.enabled 2>/dev/null || printf 'true (default)')
  installed="no"
  [ -d "$hooks_dir/$HOOKS_SUBDIR" ] && installed="yes"
  printf 'repo=%s\nhooks_dir=%s\ninstalled=%s\nenabled=%s\n' "$repo" "$hooks_dir" "$installed" "$enabled"
}

ACTION="install"
GLOBAL="0"
TARGET="."

while [ "$#" -gt 0 ]; do
  case "$1" in
    --install)   ACTION="install" ;;
    --uninstall) ACTION="uninstall" ;;
    --enable)    ACTION="enable" ;;
    --disable)   ACTION="disable" ;;
    --status)    ACTION="status" ;;
    --global)    GLOBAL="1" ;;
    -h|--help)   usage; exit 0 ;;
    -*)          die "unknown option: $1" ;;
    *)           TARGET="$1" ;;
  esac
  shift
done

case "$ACTION" in
  install)   cmd_install ;;
  uninstall) cmd_uninstall ;;
  enable)    cmd_toggle true ;;
  disable)   cmd_toggle false ;;
  status)    cmd_status ;;
esac
```

# pre-commit secret, token, and .env file scanner

Save as `pre-commit-secrets.sh`. Inspects staged index blobs (`git show ":$file"`) rather than working tree files to eliminate false positives from unstaged local edits.

```sh
#!/bin/sh
# pre-commit-secrets.sh - POSIX staged secret, private key, and .env blocker
set -eu

[ "${GUARDRAILS_ALLOW_SECRET:-0}" = "1" ] && exit 0

allow_env="${GUARDRAILS_ALLOW_ENV_FILES:-$(git config --bool --get guardrails.allowEnvFiles 2>/dev/null || printf false)}"
custom_regex="${GUARDRAILS_SECRET_REGEX:-$(git config --get guardrails.secretRegex 2>/dev/null || true)}"

# High-confidence provider token & private key patterns (POSIX ERE)
SECRET_ERE='(-----BEGIN (RSA|DSA|EC|OPENSSH|PGP) PRIVATE KEY-----|AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9_]{36,255}|github_pat_[A-Za-z0-9_]{22}_[A-Za-z0-9_]{59}|glpat-[A-Za-z0-9_-]{20,}|xox[baprs]-[0-9]{10,13}-[0-9]{10,13}-[A-Za-z0-9-]{24,}|sk_live_[0-9a-zA-Z]{24,}|rk_live_[0-9a-zA-Z]{24,}|AIza[0-9A-Za-z_-]{35}|ya29\.[0-9A-Za-z_-]+|SG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}|npm_[A-Za-z0-9]{36}|pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50,}|https://hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]+|[a-zA-Z0-9_]*(api_key|apikey|secret_key|access_token|auth_token|private_key|client_secret|db_password)[[:space:]]*[:=][[:space:]]*["'\''][A-Za-z0-9/+=._-]{16,}["'\''])'

if [ -n "$custom_regex" ]; then
  SECRET_ERE="$SECRET_ERE|$custom_regex"
fi

fail=0
staged_files=$(git -c core.quotePath=false diff --cached --name-only --diff-filter=ACM)
[ -z "$staged_files" ] && exit 0

printf '%s\n' "$staged_files" |
