# Power-User direnv Config (~/.config/direnv/direnvrc)


## Core Logging, Warning & Safe-Default Settings

Save global engine defaults in `~/.config/direnv/direnv.toml` (settings that cannot be changed from inside `direnvrc`):

```toml
# ~/.config/direnv/direnv.toml
[global]
strict_env = true                  # enable set -euo pipefail inside .envrc
warn_timeout = "5s"                # warn on slow evaluations
hide_env_diff = false              # set true to hide +VAR/-VAR diff lines
load_dotenv = false                # disable implicit .env loading; use explicit helpers
log_format = "direnv: %s"
# log_filter = "^$"                # uncomment to silence built-in direnv status lines
```

Top of `~/.config/direnv/direnvrc` (safe defaults, color-aware logging, portable hashing/layout dir, command guards):

```bash
# ~/.config/direnv/direnvrc
# Safe for strict_env (set -euo pipefail) and Bash 3.2+ (macOS & Linux).

export DIRENV_CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/direnv"
export DIRENV_CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/direnv"
: "${DIRENV_QUIET:=0}"
: "${DIRENV_PROFILE:=0}"
: "${DIRENV_OFFLINE:=0}"
: "${DIRENV_SKIP_SECRETS:=0}"
: "${DIRENV_ALLOW_PROD:=0}"

_direnv_is_ci() {
  [[ -n "${CI:-}" || -n "${GITHUB_ACTIONS:-}" || -n "${GITLAB_CI:-}" || -n "${BUILDKITE:-}" ]]
}

_direnv_is_quiet() {
  [[ "${DIRENV_QUIET:-0}" == "1" ]]
}

_direnv_color() {
  local code="${1:-}" text="${2:-}"
  if [[ -n "${NO_COLOR:-}" || ! -t 2 ]]; then
    printf '%s' "$text"
  else
    printf '\033[%sm%s\033[0m' "$code" "$text"
  fi
}

log_info() {
  if _direnv_is_quiet; then return 0; fi
  printf '%s %s\n' "$(_direnv_color '36' 'direnv:')" "$*" >&2
}

log_ok() {
  if _direnv_is_quiet; then return 0; fi
  printf '%s %s\n' "$(_direnv_color '32' 'direnv: ✓')" "$*" >&2
}

log_warn() {
  printf '%s %s\n' "$(_direnv_color '33;1' 'direnv: WARN')" "$*" >&2
}

log_die() {
  printf '%s %s\n' "$(_direnv_color '31;1' 'direnv: ERROR')" "$*" >&2
  return 1
}

_direnv_sha1() {
  if has sha1sum; then
    printf '%s' "$1" | sha1sum | awk '{print $1}'
  elif has shasum; then
    printf '%s' "$1" | shasum -a 1 | awk '{print $1}'
  else
    printf '%s' "$1" | cksum | awk '{print $1}'
  fi
}

_direnv_mtime() {
  local file="${1:-}"
  if [[ ! -e "$file" ]]; then
    printf '0'
    return 0
  fi
  if stat -c %Y "$file" >/dev/null 2>&1; then
    stat -c %Y "$file"
  else
    stat -f %m "$file"
  fi
}

_direnv_lower() {
  printf '%s' "${1:-}" | tr '[:upper:]' '[:lower:]'
}

# Store layouts outside repos so docker builds, linters, and git never see them.
# Override per-repo by setting DIRENV_LOCAL_LAYOUT=1 before layout_* calls.
direnv_layout_dir() {
  if [[ "${DIRENV_LOCAL_LAYOUT:-0}" == "1" ]]; then
    printf '%s/.direnv\n' "$PWD"
    return 0
  fi
  local hash base
  hash="$(_direnv_sha1 "$PWD")"
  base="${PWD##*/}"
  base="${base//[^A-Za-z0-9._-]/_}"
  printf '%s/layouts/%s-%s\n' "$DIRENV_CACHE_DIR" "${hash:0:12}" "$base"
}

require_cmd() {
  local missing=() cmd
  for cmd in "$@"; do
    if ! has "$cmd"; then
      missing+=("$cmd")
    fi
  done
  if (( ${#missing[@]} > 0 )); then
    log_die "missing required command(s): ${missing[*]}"
    return 1
  fi
}

env_default() {
  local key="${1:-}" val="${2:-}"
  if [[ -z "${!key:-}" ]]; then
    export "${key}=${val}"
  fi
}

env_unset_empty() {
  local key
  for key in "$@"; do
    if [[ -n "${!key+x}" && -z "${!key}" ]]; then
      unset "$key"
    fi
  done
}
```

* All `log_*` helpers write to `stderr` so command substitutions remain clean; `log_warn` and `log_die` ignore `DIRENV_QUIET=1`.
* `direnv_layout_dir` uses `$XDG_CACHE_HOME/direnv/layouts/<sha1-12>-<dirname>` to keep working trees and Docker contexts clean.
* `strict_env = true` enables `set -euo pipefail`; always expand optional vars as `${VAR:-}` and test existence with `${VAR+x}`.

---

## Layered Dotenv & Required-Variable Guard Helpers

```bash
# Safe dotenv parser that does not invoke eval or watch ephemeral files.
_load_dotenv_content() {
  local content="${1:-}" line key val first last
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    # Skip blanks and comments (leading whitespace allowed).
    case "$line" in
      ''|'#'*) continue ;;
    esac
    if [[ "$line" =~ ^[[:space:]]*(#|$) ]]; then
      continue
    fi
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line#export }"
    line="${line#export	}"
    if [[ "$line" != *=* ]]; then
      continue
    fi
    key="${line%%=*}"
    val="${line#*=}"
    key="${key%"${key##*[![:space:]]}"}"
    if [[ ! "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
      log_warn "skipping invalid env key: $key"
      continue
    fi
    if (( ${#val} >= 2 )); then
      first="${val:0:1}"
      last="${val: -1}"
      if [[ "$first" == '"' && "$last" == '"' ]]; then
        val="${val:1:${#val}-2}"
        val="${val//\\\"/\"}"
        val="${val//\\\\/\\}"
        val="${val//\\n/$'\n'}"
      elif [[ "$first" == "'" && "$last" == "'" ]]; then
        val="${val:1:${#val}-2}"
      fi
    fi
    export "${key}=${val}"
  done <<< "$content"
}

load_dotenv_file() {
  local file="${1:-}"
  watch_file "$file"
  if [[ -f "$file" ]]; then
    dotenv "$file"
    log_info "loaded dotenv: $file"
  fi
}

# Precedence (lowest -> highest):
#   .env -> .env.<env> -> .env.local -> .env.<env>.local
# Argument overrides APP_ENV / NODE_ENV / ENV.
load_dotenv_layered() {
  local env_name="${1:-${APP_ENV:-${NODE_ENV:-${ENV:-}}}}"
  local files=(".env")
  if [[ -n "$env_name" ]]; then
    files+=(".env.${env_name}")
  fi
  files+=(".env.local")
  if [[ -n "$env_name" ]]; then
    files+=(".env.${env_name}.local")
  fi
  local loaded=() f
  for f in "${files[@]}"; do
    watch_file "$f"
    if [[ -f "$f" ]]; then
      dotenv "$f"
      loaded+=("$f")
    fi
  done
  if (( ${#loaded[@]} > 0 )); then
    log_info "dotenv chain: ${loaded[*]}"
  fi
}

# Check all required vars at once (fails cleanly with remediation hint).
require_env_vars() {
  local missing=() key
  for key in "$@"; do
    if [[ -z "${!key:-}" ]]; then
      missing+=("$key")
    fi
  done
  if (( ${#missing[@]} > 0 )); then
    log_die "missing/empty required env var(s): ${missing[*]} (hint: copy .env.example -> .env.local)"
    return 1
  fi
}

# Strip leaked credentials/overrides inherited from parent shell.
forbid_env_vars() {
  local mode="${DIRENV_FORBID_MODE:-unset}" key
  for key in "$@"; do
    if [[ -n "${!key+x}" ]]; then
      if [[ "$mode" == "fail" ]]; then
        log_die "forbidden env var is set: $key"
        return 1
      fi
      unset "$key"
      log_warn "cleared inherited var: $key"
    fi
  done
}

# Export trimmed single-line contents of a version/config file (e.g. .app-env).
export_from_file() {
  local var="${1:-}" file="${2:-}" val
  watch_file "$file"
  if [[ ! -f "$file" ]]; then
    return 0
  fi
  val="$(head -n 1 "$file" | tr -d '\r')"
  val="${val#"${val%%[![:space:]]*}"}"
  val="${val%"${val##*[![:space:]]}"}"
  if [[ -n "$val" ]]; then
    export "${var}=${val}"
  fi
}
```

* `watch_file` is registered on every file in the precedence chain, including missing ones, so creating `.env.local` triggers an immediate reload.
* Use `forbid_env_vars AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY` before loading profile-based auth to prevent silent static-key precedence bugs.
* Set `DIRENV_FORBID_MODE=fail` when you want a hard error instead of silently unsetting inherited variables.

---

## Polyglot Project Layout Helpers (Python uv/venv, Node, Go, Rust)

```bash
# Python via uv: creates venv on first entry (never runs slow sync automatically).
# Set UV_LAYOUT_IN_DIRENV=1 to keep venv inside direnv_layout_dir instead of .venv.
layout_uv() {
  require_cmd uv || return 1
  local py_ver="${1:-}" venv_dir stamp
  if [[ -z "$py_ver" && -f ".python-version" ]]; then
    watch_file ".python-version"
    py_ver="$(head -n 1 .python-version | tr -d '[:space:]')"
  fi
  watch_file "pyproject.toml" "uv.lock"

  if [[ "${UV_LAYOUT_IN_DIRENV:-0}" == "1" ]]; then
    venv_dir="$(direnv_layout_dir)/uv-venv"
    mkdir -p "$(direnv_layout_dir)"
  else
    venv_dir="$PWD/.venv"
  fi

  if [[ ! -d "$venv_dir" ]]; then
    log_info "creating uv virtualenv at $venv_dir${py_ver
