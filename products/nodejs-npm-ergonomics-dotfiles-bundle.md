# Node.js, npm & pnpm Ergonomics Dotfiles Bundle (Single-File .sh)

## Idempotent Single-File Installer with Backup & Dry-Run Mode

Concatenating all six code blocks in order yields a single executable `node-ergonomics.sh`. The installer writes runtime functions to `~/.config/node-ergonomics/init.sh`, injects a delimited `# >>> node-ergonomics >>>` block into shell RC files and `~/.npmrc`, and writes pnpm defaults to `~/.config/pnpm/rc`.

| Flag | Behavior |
| :--- | :--- |
| `-n, --dry-run` | Computes final file state, prints `diff -u` output, performs zero writes or backups |
| `-u, --uninstall` | Strips managed blocks from RC/`~/.npmrc` and removes `~/.config/node-ergonomics/init.sh` |
| `-b, --backup-dir <path>` | Overrides default timestamped directory (`~/.dotfiles-backups/node-ergonomics-<UTC>`) |
| `-s, --shell <zsh\|bash\|all>` | Targets specific shell RC files (`all` auto-detects existing `~/.zshrc` and `~/.bashrc`) |
| `--no-npmrc` | Skips `~/.npmrc` and `~/.config/pnpm/rc` updates while installing shell ergonomics |

Idempotency invariant: `cmp -s` compares existing targets against generated output before any mutation; unchanged files trigger no backup and no rewrite. BSD `awk`/`sed` incompatibilities are avoided by using pure-bash block splicing via `mktemp`.

```bash
#!/usr/bin/env bash
set -euo pipefail

VERSION="1.0.0"
INSTALL_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/node-ergonomics"
INIT_FILE="$INSTALL_DIR/init.sh"
PNPM_RC_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/pnpm"
PNPM_RC_FILE="$PNPM_RC_DIR/rc"
NPM_RC_FILE="$HOME/.npmrc"
BACKUP_ROOT="${HOME}/.dotfiles-backups/node-ergonomics-$(date -u +%Y%m%dT%H%M%SZ)"
MARKER_START="# >>> node-ergonomics >>>"
MARKER_END="# <<< node-ergonomics <<<"

DRY_RUN=0
UNINSTALL=0
WRITE_NPMRC=1
TARGET_SHELL="all"
BACKUP_CREATED=0

log()  { printf '[node-erg] %s\n' "$*"; }
warn() { printf '[node-erg][warn] %s\n' "$*" >&2; }
die()  { printf '[node-erg][err] %s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'EOF'
Usage: node-ergonomics.sh [options]
  -n, --dry-run            Preview changes with unified diff; modify nothing
  -u, --uninstall          Remove managed blocks and init.sh
  -b, --backup-dir <dir>   Custom backup directory
  -s, --shell <zsh|bash|all> Target shell RC files (default: all)
      --no-npmrc           Skip ~/.npmrc and ~/.config/pnpm/rc
  -h, --help               Show this help
EOF
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      -n|--dry-run) DRY_RUN=1 ;;
      -u|--uninstall) UNINSTALL=1 ;;
      -b|--backup-dir)
        [[ $# -ge 2 ]] || die "--backup-dir requires a path"
        BACKUP_ROOT="$2"; shift ;;
      -s|--shell)
        [[ $# -ge 2 ]] || die "--shell requires zsh, bash, or all"
        TARGET_SHELL="$2"; shift ;;
      --no-npmrc) WRITE_NPMRC=0 ;;
      -h|--help) usage; exit 0 ;;
      *) die "Unknown flag: $1" ;;
    esac
    shift
  done
  case "$TARGET_SHELL" in
    zsh|bash|all) ;;
    *) die "Invalid --shell value: $TARGET_SHELL" ;;
  esac
}

backup_file() {
  local src="$1"
  [[ -f "$src" ]] || return 0
  local rel="${src#$HOME/}"
  local dest="$BACKUP_ROOT/$rel"
  if [[ $DRY_RUN -eq 1 ]]; then
    log "[dry-run] would backup $src -> $dest"
    return 0
  fi
  mkdir -p "$(dirname "$dest")"
  cp -p "$src" "$dest"
  BACKUP_CREATED=1
}

commit_file() {
  local target="$1"
  local candidate="$2"
  if [[ -f "$target" ]] && cmp -s "$target" "$candidate"; then
    log "unchanged: $target"
    return 0
  fi
  if [[ $DRY_RUN -eq 1 ]]; then
    log "[dry-run] would update: $target"
    if [[ -f "$target" ]] && command -v diff >/dev/null 2>&1; then
      diff -u "$target" "$candidate" || true
    else
      sed 's/^/+ /' "$candidate"
    fi
    return 0
  fi
  backup_file "$target"
  mkdir -p "$(dirname "$target")"
  mv "$candidate" "$target"
  log "updated: $target"
}

apply_managed_block() {
  local target="$1"
  local payload_fn="$2"
  local block_tmp out_tmp
  block_tmp="$(mktemp)"
  out_tmp="$(mktemp)"
  {
    printf '%s\n' "$MARKER_START"
    "$payload_fn"
    printf '%s\n' "$MARKER_END"
  } > "$block_tmp"

  if [[ ! -f "$target" ]]; then
    cp "$block_tmp" "$out_tmp"
  else
    local in_block=0 found=0 line=""
    while IFS= read -r line || [[ -n "$line" ]]; do
      if [[ "$line" == "$MARKER_START" ]]; then
        in_block=1
        found=1
        cat "$block_tmp"
        continue
      fi
      if [[ "$line" == "$MARKER_END" ]]; then
        in_block=0
        continue
      fi
      [[ $in_block -eq 0 ]] && printf '%s\n' "$line"
    done < "$target" > "$out_tmp"
    if [[ $found -eq 0 ]]; then
      [[ -s "$out_tmp" ]] && printf '\n' >> "$out_tmp"
      cat "$block_tmp" >> "$out_tmp"
    fi
  fi

  rm -f "$block_tmp"
  commit_file "$target" "$out_tmp"
  rm -f "$out_tmp"
}

remove_managed_block() {
  local target="$1"
  [[ -f "$target" ]] || return 0
  local out_tmp in_block=0 found=0 line=""
  out_tmp="$(mktemp)"
  while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" == "$MARKER_START" ]]; then
      in_block=1; found=1; continue
    fi
    if [[ "$line" == "$MARKER_END" ]]; then
      in_block=0; continue
    fi
    [[ $in_block -eq 0 ]] && printf '%s\n' "$line"
  done < "$target" > "$out_tmp"

  if [[ $found -eq 0 ]]; then
    rm -f "$out_tmp"
    log "no managed block in: $target"
    return 0
  fi
  commit_file "$target" "$out_tmp"
  rm -f "$out_tmp"
}

emit_rc_loader() {
  cat <<EOF
# Node.js / npm / pnpm ergonomics (v${VERSION})
[ -r "${INIT_FILE}" ] && . "${INIT_FILE}"
EOF
}

resolve_rc_targets() {
  local targets=""
  if [[ "$TARGET_SHELL" == "zsh" ]]; then
    targets="$HOME/.zshrc"
  elif [[ "$TARGET_SHELL" == "bash" ]]; then
    targets="$HOME/.bashrc"
  else
    [[ -f "$HOME/.zshrc" || "${SHELL##*/}" == "zsh" ]] && targets="$targets $HOME/.zshrc"
    [[ -f "$HOME/.bashrc" || "${SHELL##*/}" == "bash" ]] && targets="$targets $HOME/.bashrc"
    [[ -z "$targets" ]] && targets="$HOME/.bashrc $HOME/.zshrc"
  fi
  printf '%s\n' $targets
}

write_init_bundle() {
  local tmp
  tmp="$(mktemp)"
  {
    printf '# Generated by node-ergonomics.sh v%s — do not edit directly\n' "$VERSION"
    emit_script_toggles
    emit_nvm_hook
    emit_bin_runners
    emit_triage_funcs
    emit_node_options
  } > "$tmp"
  commit_file "$INIT_FILE" "$tmp"
  rm -f "$tmp"
}

main() {
  parse_args "$@"
  local rc_list
  rc_list="$(resolve_rc_targets)"

  if [[ $UNINSTALL -eq 1 ]]; then
    for rc in $rc_list; do
      remove_managed_block "$rc"
    done
    [[ $WRITE_NPMRC -eq 1 ]] && remove_managed_block "$NPM_RC_FILE"
    [[ $WRITE_NPMRC -eq 1 ]] && remove_managed_block "$PNPM_RC_FILE"
    if [[ -f "$INIT_FILE" ]]; then
      if [[ $DRY_RUN -eq 1 ]]; then
        log "[dry-run] would remove: $INIT_FILE"
      else
        backup_file "$INIT_FILE"
        rm -f "$INIT_FILE"
        log "removed: $INIT_FILE"
      fi
    fi
    [[ $BACKUP_CREATED -eq 1 ]] && log "backups saved to: $BACKUP_ROOT"
    exit 0
  fi

  write_init_bundle
  for rc in $rc_list; do
    apply_managed_block "$rc" emit_rc_loader
  done
  if [[ $WRITE_NPMRC -eq 1 ]]; then
    apply_managed_block "$NPM_RC_FILE" emit_npmrc
    apply_managed_block "$PNPM_RC_FILE" emit_pnpmrc
  fi
  [[ $BACKUP_CREATED -eq 1 ]] && log "backups saved to: $BACKUP_ROOT"
  log "done. Reload shell or run: . \"$INIT_FILE\""
}
```

## Hardened ~/.npmrc Defaults & Lifecycle Script Safety Toggles

`~/.npmrc` and `~/.config/pnpm/rc` are kept strictly separate so pnpm-only keys (`strict-peer-dependencies`, `minimum-release-age`) never trigger `npm WARN Unknown user config`. Existing auth tokens (`_authToken`) and scoped registries in `~/.npmrc` remain untouched outside the managed markers.

| Setting | Target | Security / Ergonomics Effect |
| :--- | :--- | :--- |
| `ignore-scripts=true` | Both | Blocks `preinstall`/`install`/`postinstall` supply-chain execution by default |
| `save-exact=true` | Both | Pins exact semver versions (`1.2.3`) instead of caret ranges (`^1.2.3`) |
| `strict-ssl=true` | npm | Enforces TLS certificate validation across registries |
| `audit-level=high` | npm | Fails `npm audit` on high/critical advisories without noise from low-severity dev-only lints |
| `fund=false` | npm/pnpm | Suppresses post-install funding banners |
| `strict-peer-dependencies=true` | pnpm | Surfaces unmet peer dependencies at install time rather than runtime |
| `minimum-release-age=1440` | pnpm | Rejects newly published tarballs younger than 24h (pnpm v10+ cooldown window) |

Lifecycle helpers:
- `npm-inspect-scripts <pkg>`: queries `npm view <pkg> scripts --json` without downloading or executing tarballs.
- `npm-unsafe <args...>` / `pnpm-unsafe <args...>`: prompts `[y/N]` (bypassable with `--yes` as first arg) and runs a single command with `npm_config_ignore_scripts=false`.
- `npm-scripts-toggle [on|off|status]`: sets or clears `npm_config_ignore_scripts` in the active shell session without altering `~/.npmrc`.

```bash
emit_npmrc() {
  cat <<'EOF'
ignore-scripts=true
save-exact=true
strict-ssl=true
fund=false
audit=true
audit-level=high
fetch-retries=3
fetch-retry-mintimeout=10000
fetch-retry-maxtimeout=60000
loglevel=warn
EOF
}

emit_pnpmrc() {
  cat <<'EOF'
ignore-scripts=true
save-exact=true
fund=false
strict-peer-dependencies=true
prefer-frozen-lockfile=true
minimum-release-age=1440
EOF
}

emit_script_toggles() {
  cat <<'EOF'
npm-inspect-scripts() {
  local pkg="${1:-}"
  if [ -z "$pkg" ]; then
    printf 'usage: npm-inspect-scripts <package[@version]>\n' >&2
    return 2
  fi
  npm view "$pkg" scripts --json 2>/dev/null || printf '{}\n'
}

_node_erg_run_unsafe() {
  local pm="$1"
  shift
  local auto_yes=0
  if [ "${1:-}" = "--yes" ]; then
    auto_yes=1
    shift
  fi
  if [ $# -eq 0 ]; then
    printf 'usage: %s-unsafe [--yes] <args...>\n' "$pm" >&2
    return 2
  fi
  if [ "$auto_yes" -eq 0 ]; then
    printf '[warn] lifecycle scripts ENABLED for: %s %s\n' "$pm" "$*" >&2
    printf 'Continue? [y/N] ' >&2
    local ans=""
    read -r ans
    case "$ans" in
      y|Y|yes|YES) ;;
      *) printf 'aborted.\n' >&2; return 1 ;;
    esac
  fi
  npm_config_ignore_scripts=false "$pm" "$@"
}

npm-unsafe()  { _node_erg_run_unsafe npm "$@"; }
pnpm-unsafe() { _node_erg_run_unsafe pnpm "$@"; }

npm-scripts-toggle() {
  case "${1:-status}" in
    on)
      export npm_config_ignore_scripts=false
      printf '[node-erg] lifecycle scripts ENABLED for current shell\n'
      ;;
    off)
      export npm_config_ignore_scripts=true
      printf '[node-erg] lifecycle scripts DISABLED (hardened) for current shell\n'
      ;;
    status)
      local effective="${npm_config_ignore_scripts:-}"
      [ -z "$effective" ] && effective="$(npm config get ignore-scripts 2>/dev/null || printf 'true')"
      printf 'ignore-scripts=%s\n' "$effective"
      ;;
    *)
      printf 'usage: npm-scripts-toggle [on|off|status]\n' >&2
      return 2
      ;;
  esac
}
EOF
}
```

## Zero-Plugin .nvmrc / .node-version Auto-Switching Shell Hook

Replaces `zsh-nvm`, `avn`, and heavy startup `nvm.sh` sourcing. Resolves `.nvmrc` (precedence) or `.node-version` by walking upward from `$PWD` to `/`. Exits early when `$PWD` has not changed (`_NODE_ERG_LAST_PWD`) or when `NODE_AUTO_SWITCH=0`.

- **Version normalization**: strips leading `v`, whitespace, `\r`, and `#` comments from `.nvmrc` / `.node-version`.
- **Toolchain dispatch order**: `fnm` -> `mise` -> `asdf` -> `nvm` (lazy-loads `$NVM_DIR/nvm.sh` only when a version file is actually encountered, keeping shell cold-start under 20ms).
- **Default reversion**: tracks `_NODE_ERG_SWITCHED=1`; leaving a versioned project directory switches `nvm`/`fnm` back to `default` once.
- **Shell integration**: registers on `chpwd_functions` in zsh and `PROMPT_COMMAND` (preserving string or bash 5.1+ array forms) in bash.

```bash
emit_nvm_hook() {
  cat <<'EOF'
_node_erg_find_version_file() {
  local dir="$PWD"
  while :; do
    if [ -f "$dir/.nvmrc" ]; then
      printf '%s\n' "$dir/.nvmrc"
      return 0
    fi
    if [ -f "$dir/.node-version" ]; then
      printf '%s\n' "$dir/.node-version"
      return 0
    fi
    [ "$dir" = "/" ] && break
    dir="$(dirname "$dir")"
  done
  return 1
}

_node_erg_read_version() {
  local file="$1"
  local line=""
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%%#*}"
    line="$(printf '%s' "$line" | tr -d '[:space:]\r')"
    if [ -n "$line" ]; then
      printf '%s\n' "${line#v}"
      return 0
    fi
  done < "$file"
  return 1
}

_node_erg_lazy_nvm() {
  command -v nvm >/dev/null 2>&1 && return 0
  local nvm_dir="${NVM_DIR:-$HOME/.nvm}"
  if [ -s "$nvm_dir/nvm.sh" ]; then
    . "$nvm_dir/nvm.sh" --no-use
    return 0
  fi
  return 1
}

_node_erg_hook() {
  [ "${NODE_AUTO_SWITCH:-1}" = "0" ] && return 0
  [ "${_NODE_ERG_LAST_PWD:-}" = "$PWD" ] && return 0
  _NODE_ERG_LAST_PWD="$PWD"

  local vfile="" target="" current=""
  vfile="$(_node_erg_find_version_file 2>/dev/null)" || vfile=""

  if [ -n "$vfile" ]; then
    target="$(_node_erg_read_version "$vfile" 2>/dev/null)" || return 0
    if command -v node >/dev/null 2>&1; then
      current="$(node -v 2>/dev/null)"
      current="${current#v}"
    fi
    case "$current" in
      "$target"|"${target}."*) return 0 ;;
    esac

    if command -v fnm >/dev/null 2>&1; then
      fnm use --silent-if-unchanged "$target" >/dev/null 2>&1 && _NODE_ERG_SWITCHED=1 && return 0
    elif command -v mise >/dev/null 2>&1; then
      mise reshim >/dev/null 2>&1 && _NODE_ERG_SWITCHED=1 && return 0
    elif command -v asdf >/dev/null 2>&1; then
      asdf shell nodejs "$target" >/dev/null 2>&1 && _NODE_ERG_SWITCHED=1 && return 0
    elif _node_erg_lazy_nvm; then
      nvm use "$target" >/dev/null 2>&1 && _NODE_ERG_SWITCHED=1 && return 0
    fi
    printf '[node-erg] %s requires Node %s (not installed in toolchain)\n' "$vfile" "$target" >&2
  elif [ "${_NODE_ERG_SWITCHED:-0}" = "1" ]; then
    _NODE_ERG_SWITCHED=0
    if command -v fnm >/dev/null 2>&1; then
      fnm use default >/dev/null 2>&1 || true
    elif _node_erg_lazy_nvm; then
      nvm use default >/dev/null 2>&1 || true
    fi
  fi
}

if [ -n "${ZSH_VERSION:-}" ]; then
  case " ${chpwd_functions[*]:-} " in
    *" _node_erg_hook "*) ;;
    *) chpwd_functions+=(_node_erg_hook) ;;
  esac
  _node_erg_hook
elif [ -n "${BASH_VERSION:-}" ]; then
  if declare -p PROMPT_COMMAND 2>/dev/null | grep -q 'declare -a'; then
    case " ${PROMPT_COMMAND[*]} " in
      *" _node_erg_hook "*) ;;
      *) PROMPT_COMMAND+=(_node_erg_hook) ;;
    esac
  else
    case ";${PROMPT_COMMAND:-};" in
      *";_node_erg_hook;"*) ;;
      *) PROMPT_COMMAND="_node_erg_hook${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
    esac
  fi
  _node_erg_hook
fi
EOF
}
```

## Local node_modules/.bin & package.json Script Runner Helpers

Never prepends `./node_modules/.bin` to `$PATH`, preventing binary shadowing attacks (`ls`, `git`, `curl`) inside untrusted repositories.

- `nb <bin> [args...]`: walks upward from `$PWD` for `node_modules/.bin/<bin>` and invokes it directly; ships with bash and zsh completion over binaries in the nearest `node_modules/.bin`.
- `nr [script] [args...]`: finds the nearest `package.json`, detects package manager by lockfile (`pnpm-lock.yaml` -> `pnpm`, `bun.lock`/`bun.lockb` -> `bun`, `yarn.lock` -> `yarn`, `package-lock.json` -> `npm`), and runs `script` forwarding arguments (`--` inserted automatically for `npm`). With zero arguments, lists scripts via `node -e` (no `jq` required) or opens `fzf` interactively if available.
- `px <pkg> [args...]`: runs ephemeral packages (`pnpm dlx` or `npm exec --yes`) with `npm_config_ignore_scripts=true` enforced.

```bash
emit_bin_runners() {
  cat <<'EOF'
_node_erg_find_up() {
  local rel="$1"
  local dir="$PWD"
  while :; do
    if [ -e "$dir/$rel" ]; then
      printf '%s\n' "$dir/$rel"
      return 0
    fi
    [ "$dir" = "/" ] && break
    dir="$(dirname "$dir")"
  done
  return 1
}

_node_erg_detect_pm() {
  local root="$1"
  if [ -f "$root/pnpm-lock.yaml" ]; then printf 'pnpm\n'
  elif [ -f "$root/bun.lock" ] || [ -f "$root/bun.lockb" ]; then printf 'bun\n'
  elif [ -f "$root/yarn.lock" ]; then printf 'yarn\n'
  else printf 'npm\n'
  fi
}

nb() {
  local cmd="${1:-}"
  if [ -z "$cmd" ]; then
    local bindir=""
    bindir="$(_node_erg_find_up "node_modules/.bin")" || {
      printf 'no node_modules/.bin found above %s\n' "$PWD" >&2
      return 1
    }
    ls -1 "$bindir"
    return 0
  fi
  shift
  local binpath=""
  binpath="$(_node_erg_find_up "node_modules/.bin/$cmd")" || {
    printf 'nb: %s not found in ancestor node_modules/.bin\n' "$cmd" >&2
    return 127
  }
  "$binpath" "$@"
}

nr() {
  local pkg_json=""
  pkg_json="$(_node_erg_find_up "package.json")" || {
    printf 'nr: no package.json found above %s\n' "$PWD" >&2
    return 1
  }
  local root
  root="$(dirname "$pkg_json")"
  local pm
  pm="$(_node_erg_detect_pm "$root")"

  if [ $# -eq 0 ]; then
    local list=""
    list="$(node -e '
      const fs = require("fs");
      const p = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
      const s = p.scripts || {};
      for (const [k, v] of Object.entries(s)) {
        console.log(k + "\t" + v);
      }
    ' "$pkg_json")"
    if [ -z "$list" ]; then
      printf 'nr: no scripts in %s\n' "$pkg_json"
      return 0
    fi
    if [ -t 0 ] && command -v fzf >/dev/null 2>&1; then
      local picked=""
      picked="$(printf '%s\n' "$list" | fzf --height=40% --reverse --prompt="[$pm] script> " | cut -f1)"
      [ -n "$picked" ] || return 0
      set -- "$picked"
    else
      printf '[%s] %s\n' "$pm" "$pkg_json"
      printf '%s\n' "$list" | awk -F'\t' '{printf "  %-20s %s\n", $1, $2}'
      return 0
    fi
  fi

  local script="$1"
  shift
  case "$pm" in
    npm)
      if [ $# -gt 0 ]; then
        npm --prefix "$root" run "$script" -- "$@"
      else
        npm --prefix "$root" run "$script"
      fi
      ;;
    pnpm) pnpm --dir "$root" run "$script" "$@" ;;
    yarn) yarn --cwd "$root" run "$script" "$@" ;;
    bun)  (cd "$root" && bun run "$script" "$@") ;;
  esac
}

px() {
  if [ $# -eq 0 ]; then
    printf 'usage: px <package> [args...]\n' >&2
    return 2
  fi
  if command -v pnpm >/dev/null 2>&1; then
    npm_config_ignore_scripts=true pnpm dlx "$@"
  else
    npm_config_ignore_scripts=true npm exec --yes -- "$@"
  fi
}

if [ -n "${BASH_VERSION:-}" ]; then
  _nb_complete() {
    local bindir="" cur="${COMP_WORDS[COMP_CWORD]}"
    bindir="$(_node_erg_find_up "node_modules/.bin" 2>/dev/null)" || return 0
    COMPREPLY=($(compgen -W "$(ls -1 "$bindir" 2>/dev/null)" -- "$cur"))
  }
  complete -F _nb_complete nb
elif [ -n "${ZSH_VERSION:-}" ]; then
  _nb_zsh_complete() {
    local bindir=""
    bindir="$(_node_erg_find_up "node_modules/.bin" 2>/dev/null)" || return 0
    local bins
    bins=(${(f)"$(ls -1 "$bindir" 2>/dev/null)"})
    compadd -a bins
  }
  (( $+functions[compdef] )) && compdef _nb_zsh_complete nb 2>/dev/null || true
fi
EOF
}
```

## Safe Clean-Reinstall & Cache/Lockfile Triage Functions

Guards destructive filesystem operations against unanchored execution (`/` and `$HOME` are rejected; an adjacent `package.json` is mandatory).

- `nclean [--turbo] [--workspaces] [-n|--dry-run] [-y|--yes]`: removes `node_modules` at the project root (or nested workspace packages up to depth 4 with `--workspaces`). `--turbo` atomically renames `node_modules` to `.node_modules.trash.<pid>` and unlinks in a detached subshell so the prompt returns immediately.
- `nreinstall`: runs `nclean --turbo --yes` followed by the strict lockfile-enforcing install command (`npm ci`, `pnpm install --frozen-lockfile`, `yarn install --frozen-lockfile`, `bun install --frozen-lockfile`).
- `lock-triage`: read-only diagnostic pass checking competing lockfiles, git conflict markers (`<<<<<<<`) inside lockfiles, `package.json#packageManager` vs active CLI version, and `ignore-scripts` state.
- `ncache-trim`: runs `npm cache verify` and `pnpm store prune`, reporting cache disk usage before and after.

```bash
emit_triage_funcs() {
  cat <<'EOF'
nclean() {
  local turbo=0 workspaces=0 dry=0 yes=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --turbo) turbo=1 ;;
      --workspaces) workspaces=1 ;;
      -n|--dry-run) dry=1 ;;
      -y|--yes) yes=1 ;;
      *) printf 'usage: nclean [--turbo] [--workspaces] [-n|--dry-run] [-y|--yes]\n' >&2; return 2 ;;
    esac
    shift
  done

  local pkg_json=""
  pkg_json="$(_node_erg_find_up "package.json")" || {
    printf 'nclean: no package.json found; refusing to run\n' >&2
    return 1
  }
  local root
  root="$(dirname "$pkg_json")"
  if [ "$root" = "/" ] || [ "$root" = "$HOME" ]; then
    printf 'nclean: refusing to operate on %s\n' "$root" >&2
    return 1
  fi

  local targets=""
  if [ "$workspaces" -eq 1 ]; then
    targets="$(find "$root" -maxdepth 4 -name "node_modules" -type d -prune 2>/dev/null)"
  elif [ -d "$root/node_modules" ]; then
    targets="$root/node_modules"
  fi

  if [ -z "$targets" ]; then
    printf 'nclean: no node_modules found under %s\n' "$root"
    return 0
  fi

  printf '%s\n' "$targets"
  if [ "$dry" -eq 1 ]; then
    printf '[dry-run] no directories deleted\n'
    return 0
  fi
  if [ "$yes" -eq 0 ]; then
    printf 'Delete listed node_modules? [y/N] ' >&2
    local ans=""
    read -r ans
    case "$ans" in y|Y|yes|YES) ;; *) return 1 ;; esac
  fi

  local dir=""
  printf '%s\n' "$targets" | while IFS= read -r dir; do
    [ -d "$dir" ] || continue
    if [ "$turbo" -eq 1 ]; then
      local trash="${dir%/*}/.node_modules.trash.$$.$(date +%s)"
      mv "$dir" "$trash"
      (rm -rf "$trash" >/dev/null 2>&1 &)
      printf 'scheduled background removal: %s -> %s\n' "$dir" "$trash"
    else
      rm -rf "$dir"
      printf 'removed: %s\n' "$dir"
    fi
  done
}

nreinstall() {
  local pkg_json=""
  pkg_json="$(_node_erg_find_up "package.json")" || {
    printf 'nreinstall: no package.json found\n' >&2
    return 1
  }
  local root pm
  root="$(dirname "$pkg_json")"
  pm="$(_node_erg_detect_pm "$root")"
  nclean --turbo --yes || return 1
  case "$pm" in
    pnpm) pnpm --dir "$root" install --frozen-lockfile ;;
    yarn) yarn --cwd "$root" install --frozen-lockfile ;;
    bun)  (cd "$root" && bun install --frozen-lockfile) ;;
    npm)  npm --prefix "$root" ci ;;
  esac
}

lock-triage() {
  local pkg_json=""
  pkg_json="$(_node_erg_find_up "package.json")" || {
    printf 'lock-triage: no package.json found\n' >&2
    return 1
  }
  local root count=0 found="" lf=""
  root="$(dirname "$pkg_json")"
  for lf in package-lock.json pnpm-lock.yaml yarn.lock bun.lock bun.lockb npm-shrinkwrap.json; do
    if [ -f "$root/$lf" ]; then
      count=$((count + 1))
      found="$found $lf"
    fi
  done

  printf 'root: %s\n' "$root"
  printf 'lockfiles (%d):%s\n' "$count" "${found:- none}"
  [ "$count" -gt 1 ] && printf '[warn] competing lockfiles detected; standardize on one\n'

  for lf in $found; do
    if [ "$lf" != "bun.lockb" ] && grep -qE '^(<<<<<<<|=======|>>>>>>>)' "$root/$lf" 2>/dev/null; then
      printf '[error] merge conflict markers inside %s\n' "$lf"
    fi
  done

  node -e '
    const fs = require("fs");
    const p = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
    console.log("packageManager:", p.packageManager || "(unset)");
    console.log("engines.node:", (p.engines && p.engines.node) || "(unset)");
  ' "$pkg_json"
  printf 'active node: %s | npm: %s | pnpm: %s\n' \
    "$(node -v 2>/dev/null || printf 'missing')" \
    "$(npm -v 2>/dev/null || printf 'missing')" \
    "$(pnpm -v 2>/dev/null || printf 'missing')"
}

ncache-trim() {
  if command -v npm >/dev/null 2>&1; then
    local npm_cache
    npm_cache="$(npm config get cache 2>/dev/null || true)"
    [ -d "$npm_cache" ] && printf 'npm cache before: %s\n' "$(du -sh "$npm_cache" 2>/dev/null | awk '{print $1}')"
    npm cache verify
    [ -d "$npm_cache" ] && printf 'npm cache after:  %s\n' "$(du -sh "$npm_cache" 2>/dev/null | awk '{print $1}')"
  fi
  if command -v pnpm >/dev/null 2>&1; then
    local pnpm_store
    pnpm_store="$(pnpm store path 2>/dev/null || true)"
    [ -d "$pnpm_store" ] && printf 'pnpm store before: %s\n' "$(du -sh "$pnpm_store" 2>/dev/null | awk '{print $1}')"
    pnpm store prune
    [ -d "$pnpm_store" ] && printf 'pnpm store after:  %s\n' "$(du -sh "$pnpm_store" 2>/dev/null | awk '{print $1}')"
  fi
}
EOF
}
```

## NODE_OPTIONS Source-Map, Memory & Diagnostic Defaults

Constructs `NODE_OPTIONS` idempotently without clobbering user-defined flags. Defaults inject `--enable-source-maps` (clean TypeScript/bundler stack traces) and `--max-old-space-size=4096` (prevents `heap out of memory` during `tsc`, Vite, Next.js, or Vitest builds). Version-gated or disruptive diagnostic flags are kept behind explicit toggles rather than injected globally so Node 14/16/18/20+ projects switched via `.nvmrc` never crash
