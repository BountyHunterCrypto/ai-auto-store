# Minimalist Developer Dotfiles Bundle (Single-File .sh Installer)

## Safe Idempotent Backup & Install Runner

Concatenate all six code blocks sequentially into `dotfiles.sh` (`chmod +x dotfiles.sh`). Runs under Bash 3.2+ (macOS default) and GNU/Linux with zero external dependencies. Uses `cmp -s` checksum-equivalent byte comparison to skip unchanged files so repeated runs never pollute backups or break rollback state.

```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_ROOT="${HOME}/.dotfiles_backup"
RUN_ID="$(date +%Y%m%d_%H%M%S)"
BACKUP_DIR="${BACKUP_ROOT}/${RUN_ID}"
MANIFEST="${BACKUP_DIR}/manifest.tsv"
LATEST_LINK="${BACKUP_ROOT}/latest"
CHANGES_MADE=0
SEEN_TARGETS=""

log()  { printf '[dotfiles] %s\n' "$*"; }
warn() { printf '[dotfiles] WARN: %s\n' "$*" >&2; }
has_cmd() { command -v "$1" >/dev/null 2>&1; }

ensure_backup_dir() {
  if [ ! -d "${BACKUP_DIR}/files" ]; then
    mkdir -p "${BACKUP_DIR}/files"
    : > "$MANIFEST"
  fi
}

backup_target() {
  local target="$1"
  case "$SEEN_TARGETS" in
    *"|${target}|"*) return 0 ;;
  esac
  SEEN_TARGETS="${SEEN_TARGETS}|${target}|"
  ensure_backup_dir

  if [ -e "$target" ] || [ -L "$target" ]; then
    local rel="${target#"${HOME}/"}"
    [ "$rel" = "$target" ] && rel="${target#/}"
    local bak="${BACKUP_DIR}/files/${rel}"
    mkdir -p "$(dirname "$bak")"
    cp -Rp "$target" "$bak"
    printf 'MODIFIED\t%s\t%s\n' "$target" "$bak" >> "$MANIFEST"
  else
    printf 'CREATED\t%s\t\n' "$target" >> "$MANIFEST"
  fi
}

write_managed_file() {
  local target="$1"
  local tmp
  tmp="$(mktemp "${TMPDIR:-/tmp}/dotfiles.XXXXXX")"
  cat > "$tmp"

  if [ -f "$target" ] && cmp -s "$tmp" "$target"; then
    rm -f "$tmp"
    log "unchanged: $target"
    return 0
  fi

  backup_target "$target"
  mkdir -p "$(dirname "$target")"
  mv "$tmp" "$target"
  CHANGES_MADE=1
  log "installed: $target"
}

append_managed_block() {
  local target="$1"
  local marker="$2"
  local block="$3"

  if [ -f "$target" ] && grep -Fq "$marker" "$target"; then
    log "already wired: $target"
    return 0
  fi

  backup_target "$target"
  mkdir -p "$(dirname "$target")"
  [ -f "$target" ] || : > "$target"
  printf '\n%s\n' "$block" >> "$target"
  CHANGES_MADE=1
  log "wired block into: $target"
}
```

## Power-User Readline Config (~/.inputrc)

Configures GNU Readline / Bash interactive line editing: prefix-matched history search on Up/Down arrows, single-tab ambiguous listing, case- and hyphen/underscore-insensitive completion, colored file-type indicators, bracketed paste safety, and cross-terminal word navigation (`Ctrl+Left/Right`, `Alt+Left/Right`).

```bash
install_inputrc() {
  write_managed_file "${HOME}/.inputrc" <<'EOF'
# Managed by minimalist dotfiles bundle
$include /etc/inputrc

# Completion ergonomics
set completion-ignore-case on
set completion-map-case on
set show-all-if-ambiguous on
set show-all-if-unmodified on
set skip-completed-text on
set mark-symlinked-directories on
set visible-stats on
set colored-stats on
set colored-completion-prefix on
set page-completions off
set completion-query-items 200

# Safety & noise reduction
set bell-style none
set enable-bracketed-paste on
set echo-control-characters off

# History prefix search (Up / Down)
"\e[A": history-search-backward
"\e[B": history-search-forward
"\eOA": history-search-backward
"\eOB": history-search-forward

# Word navigation & deletion (xterm, macOS Terminal/iTerm2, tmux)
"\e[1;5C": forward-word
"\e[1;5D": backward-word
"\e[5C": forward-word
"\e[5D": backward-word
"\ef": forward-word
"\eb": backward-word
"\e[3~": delete-char
"\C-w": backward-kill-word
EOF
}
```

## Tuned Ripgrep & EditorConfig Defaults (~/.ripgreprc, ~/.editorconfig)

`~/.ripgreprc` (activated via `RIPGREP_CONFIG_PATH`) enforces smart-case, searches dotfiles while excluding heavy build/VCS artifacts, truncates minified single-line matches at 240 columns with a preview, and deterministically sorts results by path. `~/.editorconfig` enforces UTF-8, LF line endings, trailing whitespace trimming, final newlines, and language-accurate indentation across editors.

```bash
install_ripgrep_and_editorconfig() {
  write_managed_file "${HOME}/.ripgreprc" <<'EOF'
# Managed by minimalist dotfiles bundle
--smart-case
--hidden
--follow
--max-columns=240
--max-columns-preview
--sort=path

# Exclusions
--glob=!.git/*
--glob=!node_modules/*
--glob=!dist/*
--glob=!build/*
--glob=!target/*
--glob=!.venv/*
--glob=!__pycache__/*
--glob=!*.min.js
--glob=!*.min.css
--glob=!*.lock
--glob=!package-lock.json
EOF

  write_managed_file "${HOME}/.editorconfig" <<'EOF'
# Managed by minimalist dotfiles bundle
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true
indent_style = space
indent_size = 2

[*.{py,rs,java,kt,c,h,cpp,hpp,cs,php}]
indent_size = 4

[*.go]
indent_style = tab
indent_size = 4

[Makefile]
indent_style = tab

[*.md]
trim_trailing_whitespace = false
EOF
}
```

## Ergonomic Git CLI Diff & Rebase Settings (~/.gitconfig-dev)

Writes an isolated `~/.gitconfig-dev` and wires `[include]` into `~/.gitconfig` without touching user `name`, `email`, or signing keys. Dynamically selects `zdiff3` on Git >= 2.35 (falling back to `diff3` on older systems) and enables `histogram` diffs, moved-code highlighting, `rerere`, `autoStash`/`autoSquash`, `push.autoSetupRemote`, and `fetch.prune`.

```bash
git_version_ge() {
  local req_major="$1" req_minor="$2"
  has_cmd git || return 1
  local ver major minor
  ver="$(git --version | awk '{print $3}')"
  major="${ver%%.*}"
  minor="${ver#*.}"; minor="${minor%%.*}"
  [ "${major:-0}" -gt "$req_major" ] || { [ "${major:-0}" -eq "$req_major" ] && [ "${minor:-0}" -ge "$req_minor" ]; }
}

install_gitconfig_dev() {
  local conflict_style="diff3"
  local update_refs_line=""
  if git_version_ge 2 35; then conflict_style="zdiff3"; fi
  if git_version_ge 2 38; then update_refs_line="  updateRefs = true"; fi

  write_managed_file "${HOME}/.gitconfig-dev" <<EOF
# Managed by minimalist dotfiles bundle
[init]
  defaultBranch = main

[core]
  autocrlf = input
  quotepath = false

[diff]
  algorithm = histogram
  colorMoved = default
  renames = copies
  mnemonicPrefix = true

[merge]
  conflictstyle = ${conflict_style}

[rebase]
  autoSquash = true
  autoStash = true
${update_refs_line}

[pull]
  rebase = true

[push]
  default = current
  autoSetupRemote = true

[fetch]
  prune = true
  pruneTags = true

[rerere]
  enabled = true
  autoupdate = true

[branch]
  sort = -committerdate

[tag]
  sort = -version:refname

[status]
  submoduleSummary = true

[alias]
  st = status -sb
  lg = log --oneline --graph --decorate -n 20
  pf = push --force-with-lease
  unstage = restore --staged
  oops = commit --amend --no-edit
EOF

  append_managed_block "${HOME}/.gitconfig" "# >>> dotfiles-dev >>>" \
"# >>> dotfiles-dev >>>
[include]
  path = ~/.gitconfig-dev
# <<< dotfiles-dev <<<"
}
```

## Cross-Shell History, Less Pager & PATH Hygiene (~/.dev_profile.sh)

POSIX-compliant profile loaded by both Bash (`~/.bashrc`, plus `~/.bash_profile` on macOS login shells) and Zsh (`~/.zshrc`). Deduplicates `PATH` entries (`~/.local/bin`, `~/bin`, Homebrew), suppresses `~/.lesshst`, sets `-FRX` paging, selects `$EDITOR`, and applies shell-native 50k+ timestamped history settings without clobbering existing `PROMPT_COMMAND`.

```bash
install_dev_profile() {
  write_managed_file "${HOME}/.dev_profile.sh" <<'EOF'
# Managed by minimalist dotfiles bundle (POSIX-compatible for bash & zsh)

# PATH deduplication helper
_dev_prepend_path() {
  [ -d "$1" ] || return 0
  case ":${PATH}:" in
    *":$1:"*) ;;
    *) PATH="$1${PATH:+:$PATH}" ;;
  esac
}

_dev_prepend_path "/usr/local/bin"
_dev_prepend_path "/opt/homebrew/bin"
_dev_prepend_path "/opt/homebrew/sbin"
_dev_prepend_path "${HOME}/bin"
_dev_prepend_path "${HOME}/.local/bin"
export PATH

# Tooling & pager hygiene
export RIPGREP_CONFIG_PATH="${HOME}/.ripgreprc"
export LESS="-FRX"
export LESSHISTFILE="-"

if [ -z "${EDITOR:-}" ]; then
  if command -v nvim >/dev/null 2>&1; then
    export EDITOR="nvim"
  elif command -v vim >/dev/null 2>&1; then
    export EDITOR="vim"
  else
    export EDITOR="vi"
  fi
fi
export VISUAL="${VISUAL:-$EDITOR}"

# Cross-shell history tuning
if [ -n "${ZSH_VERSION:-}" ]; then
  export HISTFILE="${HOME}/.zsh_history"
  export HISTSIZE=50000
  export SAVEHIST=50000
  setopt EXTENDED_HISTORY HIST_IGNORE_ALL_DUPS HIST_IGNORE_SPACE HIST_REDUCE_BLANKS INC_APPEND_HISTORY SHARE_HISTORY
elif [ -n "${BASH_VERSION:-}" ]; then
  export HISTFILE="${HOME}/.bash_history"
  export HISTSIZE=50000
  export HISTFILESIZE=100000
  export HISTCONTROL="ignoreboth:erasedups"
  export HISTTIMEFORMAT="%F %T "
  shopt -s histappend cmdhist checkwinsize
  case ";${PROMPT_COMMAND:-};" in
    *"history -a"*) ;;
    *) PROMPT_COMMAND="history -a${PROMPT_COMMAND:+; $PROMPT_COMMAND}" ;;
  esac
fi
EOF

  local wire_block
  wire_block='# >>> dotfiles-dev-profile >>>
[ -f "${HOME}/.dev_profile.sh" ] && . "${HOME}/.dev_profile.sh"
# <<< dotfiles-dev-profile <<<'

  append_managed_block "${HOME}/.bashrc" "# >>> dotfiles-dev-profile >>>" "$wire_block"
  if [ "$(uname -s)" = "Darwin" ] || [ -f "${HOME}/.bash_profile" ]; then
    append_managed_block "${HOME}/.bash_profile" "# >>> dotfiles-dev-profile >>>" "$wire_block"
  fi
  if has_cmd zsh || [ -f "${HOME}/.zshrc" ]; then
    append_managed_block "${HOME}/.zshrc" "# >>> dotfiles-dev-profile >>>" "$wire_block"
  fi
}
```

## One-Command Rollback & Uninstall Flag (--restore)

Replays `${HOME}/.dotfiles_backup/latest/manifest.tsv` in reverse: restores pre-existing files from byte-exact backups (`cp -Rp`), deletes files newly created by the installer, archives the restored snapshot, and re-links `latest` to any prior snapshot. Execute `bash dotfiles.sh` to install or `bash dotfiles.sh --restore` to roll back.

```bash
restore_latest() {
  if [ ! -L "$LATEST_LINK" ] && [ ! -d "$LATEST_LINK" ]; then
    warn "No backup snapshot found at $LATEST_LINK"
    exit 1
  fi

  local snap_dir manifest
  snap_dir="$(cd "$LATEST_LINK" && pwd -P)"
  manifest="${snap_dir}/manifest.tsv"
  [ -f "$manifest" ] || { warn "Missing manifest: $manifest"; exit 1; }

  local action target bak
  while IFS=$'\t' read -r action target bak; do
    [ -n "$action" ] || continue
    case "$action" in
      CREATED)
        if [ -e "$target" ] || [ -L "$target" ]; then
          rm -rf "$target"
          log "removed: $target"
        fi
        ;;
      MODIFIED)
        if [ -e "$bak" ] || [ -L "$bak" ]; then
          mkdir -p "$(dirname "$target")"
          rm -rf "$target"
          cp -Rp "$bak" "$target"
          log "restored: $target"
        else
          warn "backup missing for $target ($bak)"
        fi
        ;;
    esac
  done < "$manifest"

  rm -f "$LATEST_LINK"
  mv "$snap_dir" "${snap_dir}.restored"

  local prev="" d
  for d in "${BACKUP_ROOT}"/*; do
    [ -d "$d" ] || continue
    case "$d" in *.restored) continue ;; esac
    prev="$d"
  done
  [ -n "$prev" ] && ln -sfn "$prev" "$LATEST_LINK"

  log "rollback complete (snapshot archived to ${snap_dir}.restored)"
}

main() {
  case "${1:-}" in
    --restore)
      restore_latest
      ;;
    -h|--help)
      printf 'Usage: %s [--restore | --help]\n' "$0"
      ;;
    "")
      install_inputrc
      install_ripgrep_and_editorconfig
      install_gitconfig_dev
      install_dev_profile
      if [ "$CHANGES_MADE" -eq 1 ]; then
        mkdir -p "$BACKUP_ROOT"
        ln -sfn "$BACKUP_DIR" "$LATEST_LINK"
        log "done. Backup snapshot: $BACKUP_DIR"
      else
        log "already up to date (no changes made)"
      fi
      log "reload shell: . ~/.dev_profile.sh"
      ;;
    *)
      warn "Unknown option: $1"
      exit 2
      ;;
  esac
}

main "$@"
```
