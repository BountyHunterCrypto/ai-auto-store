# Go, Modules & Linter Ergonomics Dotfiles Bundle (Single-File .sh)

## Idempotent Installer, Dry-Run Mode & Timestamped Backups

Save all six bash blocks sequentially as `setup-go-ergonomics.sh`, run `chmod +x setup-go-ergonomics.sh`. Every write compares bytes/SHA-256 first (`cmp -s`), skips unchanged targets, and backs up overwritten files to `~/.config/go-ergonomics/backups/<UTC-timestamp>/`.

| Flag | Behavior |
|---|---|
| `--dry-run` | Prints every planned backup, write, rc edit, and `go env` mutation; exits without touching disk |
| `--verify` | Runs read-only toolchain, config, `$PATH`, and optional-tool checks; exits non-zero on hard failures |
| `--uninstall` | Removes marker block and bundle files; restores latest recorded backups (combine with `--dry-run` to preview) |
| `--force` | Overwrites/removes modified `~/.golangci.yml` or existing managed files without skipping |
| `--rc FILE` | Override detected shell rc file (`~/.zshrc`, `~/.bashrc`, `~/.profile`) |
| `--backup-dir DIR` | Override backup root (default: `$XDG_CONFIG_HOME/go-ergonomics/backups`) |
| `--skip-go-env` | Leave `go/env` untouched (useful on tightly managed CI/corporate workstations) |

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

BUNDLE_NAME="go-ergonomics"
XDG_CFG="${XDG_CONFIG_HOME:-$HOME/.config}"
BUNDLE_DIR="$XDG_CFG/$BUNDLE_NAME"
BACKUP_ROOT="$BUNDLE_DIR/backups"
MANIFEST="$BUNDLE_DIR/manifest.tsv"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR=""

ALIASES_FILE="$BUNDLE_DIR/aliases.sh"
HELPERS_FILE="$BUNDLE_DIR/helpers.sh"
GCL_TARGET="$HOME/.golangci.yml"
RC_FILE=""

MARKER_START="# >>> go-ergonomics >>>"
MARKER_END="# <<< go-ergonomics <<<"

DRY_RUN=0
FORCE=0
SKIP_GO_ENV=0
MODE="install"

log()  { printf '[%s] %s\n' "$BUNDLE_NAME" "$*"; }
warn() { printf '[%s] WARN: %s\n' "$BUNDLE_NAME" "$*" >&2; }
die()  { printf '[%s] ERROR: %s\n' "$BUNDLE_NAME" "$*" >&2; exit 1; }

usage() {
  cat <<'EOF'
Usage: setup-go-ergonomics.sh [options]

Options:
  --dry-run          Print planned changes without modifying files
  --verify           Check installed config, Go toolchain, and companion tools
  --uninstall        Remove managed files/rc block and restore recorded backups
  --force            Overwrite or uninstall even if a managed file was edited
  --rc FILE          Target shell rc file (auto-detected if omitted)
  --backup-dir DIR   Custom root directory for timestamped backups
  --skip-go-env      Do not modify Go env file (~/.config/go/env or GOENV)
  -h, --help         Show this help
EOF
}

parse_args() {
  while (($# > 0)); do
    case "$1" in
      --dry-run)    DRY_RUN=1 ;;
      --verify)     MODE="verify" ;;
      --uninstall)  MODE="uninstall" ;;
      --force)      FORCE=1 ;;
      --skip-go-env) SKIP_GO_ENV=1 ;;
      --rc)
        (($# >= 2)) || die "--rc requires a file path"
        RC_FILE="$2"; shift ;;
      --backup-dir)
        (($# >= 2)) || die "--backup-dir requires a directory path"
        BACKUP_ROOT="$2"; shift ;;
      -h|--help)    usage; exit 0 ;;
      *)            die "Unknown option: $1 (try --help)" ;;
    esac
    shift
  done
  BACKUP_DIR="$BACKUP_ROOT/$STAMP"
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print $1}'
  else
    cksum "$1" | awk '{print $1":"$2}'
  fi
}

detect_rc_file() {
  if [[ -n "$RC_FILE" ]]; then
    printf '%s\n' "$RC_FILE"
    return
  fi
  case "${SHELL:-}" in
    */zsh)  printf '%s\n' "$HOME/.zshrc" ;;
    */bash)
      if [[ -f "$HOME/.bashrc" ]]; then
        printf '%s\n' "$HOME/.bashrc"
      else
        printf '%s\n' "$HOME/.bash_profile"
      fi
      ;;
    *)
      if [[ -f "$HOME/.zshrc" ]]; then printf '%s\n' "$HOME/.zshrc"
      elif [[ -f "$HOME/.bashrc" ]]; then printf '%s\n' "$HOME/.bashrc"
      else printf '%s\n' "$HOME/.profile"
      fi
      ;;
  esac
}

resolve_goenv_file() {
  if [[ -n "${GOENV:-}" ]]; then
    printf '%s\n' "$GOENV"
  elif command -v go >/dev/null 2>&1; then
    go env GOENV
  else
    printf '%s\n' "$XDG_CFG/go/env"
  fi
}

ensure_dir() {
  local dir="$1"
  [[ -d "$dir" ]] && return 0
  if ((DRY_RUN)); then
    log "[DRY-RUN] mkdir -p $dir"
  else
    mkdir -p "$dir"
  fi
}

backup_file() {
  local src="$1"
  [[ -f "$src" ]] || { printf '%s\n' "-"; return 0; }
  local rel="${src#/}"
  local dst="$BACKUP_DIR/$rel"
  if ((DRY_RUN)); then
    log "[DRY-RUN] backup $src -> $dst"
  else
    mkdir -p "$(dirname "$dst")"
    cp -p "$src" "$dst"
    log "backup: $src -> $dst"
  fi
  printf '%s\n' "$dst"
}

record_manifest() {
  local kind="$1" target="$2" backup="$3" sum="$4"
  ((DRY_RUN)) && return 0
  mkdir -p "$BUNDLE_DIR"
  local tmp
  tmp="$(mktemp)"
  if [[ -f "$MANIFEST" ]]; then
    awk -F'\t' -v t="$target" '$2 != t' "$MANIFEST" > "$tmp"
  fi
  printf '%s\t%s\t%s\t%s\n' "$kind" "$target" "$backup" "$sum" >> "$tmp"
  mv "$tmp" "$MANIFEST"
}

get_manifest_field() {
  local target="$1" field="$2"
  [[ -f "$MANIFEST" ]] || return 1
  awk -F'\t' -v t="$target" -v f="$field" '$2 == t {print $f; exit}' "$MANIFEST"
}

write_managed_file() {
  local target="$1" mode="$2" content="$3" kind="${4:-file}"
  local tmp sum backup="-" prev_sum=""
  tmp="$(mktemp)"
  printf '%s' "$content" > "$tmp"

  if [[ -f "$target" ]] && cmp -s "$tmp" "$target"; then
    sum="$(sha256_of "$target")"
    rm -f "$tmp"
    log "unchanged: $target"
    return 0
  fi

  if [[ -f "$target" ]]; then
    prev_sum="$(get_manifest_field "$target" 4 || true)"
    if [[ -n "$prev_sum" && "$prev_sum" != "$(sha256_of "$target")" && "$FORCE" -eq 0 ]]; then
      rm -f "$tmp"
      warn "skipping locally modified $target (re-run with --force to overwrite)"
      return 0
    fi
    backup="$(backup_file "$target")"
  fi

  sum="$(sha256_of "$tmp")"
  if ((DRY_RUN)); then
    log "[DRY-RUN] write $target (mode $mode, sha256 ${sum:0:12})"
    rm -f "$tmp"
    return 0
  fi

  ensure_dir "$(dirname "$target")"
  mv "$tmp" "$target"
  chmod "$mode" "$target"
  record_manifest "$kind" "$target" "$backup" "$sum"
  log "wrote: $target"
}

update_rc_block() {
  local rc="$1"
  local block tmp backup="-"
  block="$(cat <<EOF
$MARKER_START
# Managed by setup-go-ergonomics.sh
[ -f "\$HOME/go/bin" ] || true
case ":\$PATH:" in
  *":\$(go env GOBIN 2>/dev/null || printf '%s' "\$HOME/go/bin"):"*) ;;
  *) export PATH="\$(go env GOBIN 2>/dev/null || printf '%s' "\$HOME/go/bin"):\$PATH" ;;
esac
[ -f "$ALIASES_FILE" ] && . "$ALIASES_FILE"
[ -f "$HELPERS_FILE" ] && . "$HELPERS_FILE"
$MARKER_END
EOF
)"
  tmp="$(mktemp)"
  if [[ -f "$rc" ]]; then
    awk -v s="$MARKER_START" -v e="$MARKER_END" '
      $0 == s {skip=1; next}
      $0 == e {skip=0; next}
      !skip {print}
    ' "$rc" > "$tmp"
    # Trim trailing blank lines before appending clean block
    while [[ -s "$tmp" && -z "$(tail -n 1 "$tmp")" ]]; do
      sed '$d' "$tmp" > "${tmp}.trim" && mv "${tmp}.trim" "$tmp"
    done
    printf '\n%s\n' "$block" >> "$tmp"
    if cmp -s "$tmp" "$rc"; then
      rm -f "$tmp"
      log "unchanged: $rc (marker block)"
      return 0
    fi
    backup="$(backup_file "$rc")"
  else
    printf '%s\n' "$block" > "$tmp"
  fi

  if ((DRY_RUN)); then
    log "[DRY-RUN] update rc block in $rc"
    rm -f "$tmp"
    return 0
  fi

  ensure_dir "$(dirname "$rc")"
  mv "$tmp" "$rc"
  record_manifest "rc" "$rc" "$backup" "$(sha256_of "$rc")"
  log "updated rc block: $rc"
}
```

> Portability note: uses temp-file `mv` instead of `sed -i` and falls back from `sha256sum` to `shasum -a 256`, matching both Linux and macOS cleanly.

## Go Environment & Module Safety Defaults (~/.config/go/env)

| Setting | Value | Rationale |
|---|---|---|
| `GOBIN` | `$HOME/go/bin` | Deterministic install path for `go install` binaries |
| `GOPROXY` | `https://proxy.golang.org,direct` | Fast immutable proxy with direct VCS fallback |
| `GOSUMDB` | `sum.golang.org` | Enforces cryptographic module checksum verification |
| `GOTOOLCHAIN` | `auto` | Honors repo `go.mod` `toolchain` directive (switch to `local` for air-gapped CI) |
| `GOFLAGS` | `-mod=readonly -buildvcs=true` | Prevents silent `go.mod` drift; embeds VCS revision metadata in binaries |
| `GOVCS` | `public:git\|hg,private:all` | Blocks insecure legacy VCS on public dependencies |

Gotchas:
- Do **not** set `CGO_ENABLED=0` globally in `go/env`—it breaks `go test -race`. Apply `CGO_ENABLED=0` per build/Dockerfile.
- On macOS, `go env GOENV` resolves to `~/Library/Application Support/go/env` unless `GOENV` is explicitly exported. `resolve_goenv_file()` writes to whatever `go env GOENV` returns.
- For private repos, append `GOPRIVATE=github.com/your-org/*` (automatically implies `GONOPROXY` and `GONOSUMDB`).
- Telemetry (Go 1.23+) is controlled via `go telemetry off`, not `go/env`.

```bash
go_env_content() {
  cat <<EOF
# Managed by setup-go-ergonomics.sh — review before editing.
# Note: keep CGO_ENABLED unset globally so \`go test -race\` works.
GOBIN=$HOME/go/bin
GOPROXY=https://proxy.golang.org,direct
GOSUMDB=sum.golang.org
GOTOOLCHAIN=auto
GOFLAGS=-mod=readonly -buildvcs=true
GOVCS=public:git|hg,private:all
# Private module template (uncomment and set your org):
# GOPRIVATE=github.com/your-org/*
# Disable automatic toolchain downloads in locked environments:
# GOTOOLCHAIN=local
EOF
}

install_go_env() {
  ((SKIP_GO_ENV)) && { log "skipping go/env (--skip-go-env)"; return 0; }
  local target
  target="$(resolve_goenv_file)"
  write_managed_file "$target" "644" "$(go_env_content)" "goenv"
}
```

## Opinionated golangci-lint Starter Config (~/.golangci.yml)

Targets **`golangci-lint` v2** (`version: "2"`). Repository-local `.golangci.yml` files always take precedence; for repos outside `$HOME`, the `gcl` alias (next section) automatically falls back to `-c ~/.golangci.yml`.

Key design choices:
- `default: standard` enables `errcheck`, `govet`, `ineffassign`, `staticcheck`, `unused`.
- `govet` enables all checks except `fieldalignment` (micro-optimization noise) and `shadow` (high false-positive rate on `err`).
- `gosec` excludes `G104` (already enforced with stricter type-assertion checks by `errcheck`).
- `_test.go` relaxes `gosec`, `errcheck`, `bodyclose`, `noctx`, `prealloc`, `unparam`, `contextcheck` so strictness hits production code without test boilerplate fatigue.
- v1 compatibility note: if pinned to `golangci-lint` v1.x, strip `version: "2"`, move `linters.settings` -> `linters-settings`, `linters.exclusions.rules` -> `issues.exclude-rules`, and `formatters.enable` -> `linters.enable`.

```bash
golangci_yml_content() {
  cat <<'EOF'
version: "2"

run:
  timeout: 3m
  tests: true
  relative-path-mode: gomod

linters:
  default: standard
  enable:
    - bodyclose
    - contextcheck
    - copyloopvar
    - errname
    - errorlint
    - exhaustive
    - gocritic
    - gosec
    - misspell
    - nilerr
    - noctx
    - prealloc
    - revive
    - sqlclosecheck
    - testifylint
    - tparallel
    - unconvert
    - unparam
    - wastedassign
  settings:
    errcheck:
      check-type-assertions: true
      check-blank: false
    govet:
      enable-all: true
      disable:
        - fieldalignment
        - shadow
    errorlint:
      errorf: true
      asserts: true
      comparison: true
    gocritic:
      enabled-tags:
        - diagnostic
        - performance
        - style
    gosec:
      excludes:
        - G104
    revive:
      rules:
        - name: blank-imports
        - name: context-as-argument
        - name: context-keys-type
        - name: dot-imports
        - name: error-return
        - name: error-strings
        - name: error-naming
        - name: exported
        - name: increment-decrement
        - name: var-naming
        - name: receiver-naming
        - name: indent-error-flow
        - name: superfluous-else
        - name: unreachable-code
        - name: unused-parameter
  exclusions:
    generated: lax
    presets:
      - comments
      - common-false-positives
      - std-error-handling
    rules:
      - path: _test\.go
        linters:
          - gosec
          - errcheck
          - bodyclose
          - noctx
          - prealloc
          - unparam
          - contextcheck

formatters:
  enable:
    - gofmt
    - goimports
  settings:
    gofmt:
      simplify: true
    # Uncomment to group internal imports separately:
    # goimports:
    #   local-prefixes:
    #     - github.com/your-org/your-repo

issues:
  max-issues-per-linter: 0
  max-same-issues: 0
EOF
}

install_golangci_config() {
  write_managed_file "$GCL_TARGET" "644" "$(golangci_yml_content)" "golangci"
}
```

## Shell Aliases for Testing, Race Detection & Module Hygiene

Sourced cleanly from `~/.config/go-ergonomics/aliases.sh` via the single rc marker block. Compatible with both `bash` and `zsh`.

| Alias | Command | Purpose |
|---|---|---|
| `gt` | `go test ./...` | Standard cached full test run |
| `gtv` | `go test -v ./...` | Verbose run |
| `gtr` | `go test -race ./...` | Race detector across workspace |
| `gtu` | `go test -count=1 ./...` | Bypass test result cache |
| `gts` | `go test -short ./...` | Fast unit-only pass |
| `gtf` | `go test -failfast -race ./...` | Stop on first failure with race detection |
| `gtp` | `go test -race -shuffle=on -count=1 ./...` | Pre-PR flake & race sweep |
| `gvet` | `go vet ./...` | Built-in static analysis |
| `gfmt` | `gofmt -s -w .` | Format & simplify current tree |
| `gcl` | *(function)* | Run `golangci-lint run ./...`, falling back to `-c ~/.golangci.yml` |
| `gclf` | *(function)* | Same as `gcl` with `--fix` |
| `gvuln` | `govulncheck ./...` | Reachability-aware vulnerability scan |
| `gmt` | `go mod tidy -v` | Prune unused and add missing deps |
| `gmv` | `go mod verify` | Verify local module cache hashes |
| `gmd` | `go mod download` | Pre-populate module cache |
| `gmu` | `go list -u -m all` | Check available dependency upgrades |
| `gmg` | `go mod graph` | Inspect full requirement graph |
|
