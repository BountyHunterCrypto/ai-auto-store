# Python REPL, Debugger & Pip Guardrails Dotfiles Bundle (Single-File .sh)

## Idempotent .sh Installer with Timestamped Backups & Uninstall Flags

Save as `install-python-dotfiles.sh`, `chmod +x install-python-dotfiles.sh`, and run `./install-python-dotfiles.sh` (`--dry-run`, `--verify`, `--uninstall`, `--uninstall --restore`).

```bash
#!/usr/bin/env bash
set -euo pipefail

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DRY_RUN=0
ACTION="install"
RESTORE=0

MARKER_START="# >>> python-dotfiles-bundle >>>"
MARKER_END="# <<< python-dotfiles-bundle <<<"

PYTHONRC_PATH="${HOME}/.pythonrc.py"
PDBRC_PATH="${HOME}/.pdbrc"
PIPCONF_PATH="${HOME}/.config/pip/pip.conf"

TMP_FILES=()
cleanup() {
  for f in "${TMP_FILES[@]:-}"; do
    [[ -e "$f" ]] && rm -f "$f"
  done
}
trap cleanup EXIT

make_tmp() {
  local t
  t="$(mktemp)"
  TMP_FILES+=("$t")
  printf '%s\n' "$t"
}

log() { printf '[%s] %s\n' "$1" "$2"; }

usage() {
  cat <<'EOF'
Usage: install-python-dotfiles.sh [OPTIONS]
  --install     Install/update dotfiles and shell exports (default)
  --uninstall   Remove managed dotfiles and shell profile blocks
  --restore     With --uninstall, restore most recent .bak.<timestamp> files
  --dry-run     Print planned actions without modifying filesystem
  --verify      Run post-install verification smoke checks only
  -h, --help    Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --install)   ACTION="install" ;;
    --uninstall) ACTION="uninstall" ;;
    --restore)   RESTORE=1 ;;
    --dry-run)   DRY_RUN=1 ;;
    --verify)    ACTION="verify" ;;
    -h|--help)   usage; exit 0 ;;
    *)           log "ERR" "Unknown flag: $1"; usage; exit 2 ;;
  esac
  shift
done

emit_pythonrc() {
  cat <<'EOF'
# Managed by python-dotfiles-bundle
def _setup_python_repl():
    import atexit
    import inspect
    import os
    import pprint
    import readline
    import rlcompleter
    import sys

    state_home = os.environ.get("XDG_STATE_HOME", os.path.join(os.path.expanduser("~"), ".local", "state"))
    hist_dir = os.path.join(state_home, "python")
    os.makedirs(hist_dir, exist_ok=True)
    hist_file = os.path.join(hist_dir, "history")

    if os.path.exists(hist_file):
        try:
            readline.read_history_file(hist_file)
        except OSError:
            pass

    readline.set_history_length(10000)
    atexit.register(readline.write_history_file, hist_file)

    doc = readline.__doc__ or ""
    if "libedit" in doc:
        readline.parse_and_bind("bind ^I rl_complete")
    else:
        readline.parse_and_bind("tab: complete")

    venv = os.environ.get("VIRTUAL_ENV")
    if venv:
        tag = os.path.basename(venv)
    elif sys.prefix != getattr(sys, "base_prefix", sys.prefix):
        tag = os.path.basename(sys.prefix)
    else:
        tag = "global"

    sys.ps1 = f"\001\033[36m\002({tag})\001\033[0m\002 >>> "
    sys.ps2 = f"\001\033[90m\002({tag})\001\033[0m\002 ... "

    def _displayhook(value):
        if value is None:
            return
        import builtins
        builtins._ = value
        if isinstance(value, (dict, list, tuple, set, frozenset)) and len(repr(value)) > 80:
            pprint.pprint(value, width=100, compact=True)
        else:
            print(repr(value))

    sys.displayhook = _displayhook

    def pp(obj, depth=None, width=100):
        """Pretty-print an object."""
        pprint.pprint(obj, depth=depth, width=width, compact=False)

    def dirp(obj, private=False):
        """List attributes with callable/type tags, excluding dunders by default."""
        rows = []
        for name in dir(obj):
            if name.startswith("__") and name.endswith("__"):
                continue
            if not private and name.startswith("_"):
                continue
            try:
                val = getattr(obj, name)
                kind = "fn" if callable(val) else type(val).__name__
            except Exception as exc:
                kind = f"err:{type(exc).__name__}"
            rows.append((name, kind))
        for name, kind in rows:
            print(f"{name:<28} {kind}")

    def src(obj):
        """Print source code with line numbers."""
        lines, start = inspect.getsourcelines(obj)
        for offset, line in enumerate(lines):
            print(f"{start + offset:>5}: {line}", end="")
        if lines and not lines[-1].endswith("\n"):
            print()

    def sig(obj):
        """Print callable signature and first docstring paragraph."""
        print(f"{getattr(obj, '__name__', repr(obj))}{inspect.signature(obj)}")
        doc_str = inspect.getdoc(obj)
        if doc_str:
            print("-" * 40)
            print(doc_str.split("\n\n", 1)[0])

    def where(obj):
        """Print defining file and line number."""
        path = inspect.getsourcefile(obj) or inspect.getfile(obj)
        _, line = inspect.getsourcelines(obj)
        print(f"{path}:{line}")

    def env_info():
        """Print interpreter, virtualenv status, and sys.path summary."""
        print(f"executable : {sys.executable}")
        print(f"version    : {sys.version.splitlines()[0]}")
        print(f"venv       : {os.environ.get('VIRTUAL_ENV') or '(none)'}")
        print(f"sys.prefix : {sys.prefix}")
        print("sys.path   :")
        for p in sys.path:
            print(f"  - {p or '(cwd)'}")

    return {
        "pp": pp,
        "dirp": dirp,
        "src": src,
        "sig": sig,
        "where": where,
        "env_info": env_info,
    }


globals().update(_setup_python_repl())
del _setup_python_repl
EOF
}

emit_pdbrc() {
  cat <<'EOF'
# Managed by python-dotfiles-bundle
# Pretty-printing
alias p_ !import pprint; pprint.pprint(%1, width=100)
alias pp_ !import pprint; pprint.pprint(vars(%1) if hasattr(%1, "__dict__") else %1, width=100)
alias pd !import pprint; pprint.pprint({k: v for k, v in %1.__dict__.items() if not k.startswith("__")}, width=100)

# Scope & stack inspection
alias pl !import pprint; pprint.pprint({k: v for k, v in locals().items() if not k.startswith("__")}, width=100)
alias pg !import pprint; pprint.pprint({k: v for k, v in globals().items() if not k.startswith("__") and not callable(v)}, width=100)
alias ps !import inspect; print("".join(f"{i}: {f.filename}:{f.lineno} in {f.function}\n" for i, f in enumerate(inspect.stack()[1:])))
alias psrc !import inspect; print(inspect.getsource(%1))
alias pdir !import pprint; pprint.pprint([a for a in dir(%1) if not a.startswith("_")], width=100)
alias ptype !print(type(%1), getattr(%1, "__mro__", ""))
alias penv !import sys, os; print("exe:", sys.executable, "| venv:", os.environ.get("VIRTUAL_ENV"))

# Navigation with auto-listing
alias nl n;;l
alias sl s;;l
alias ul u;;l
alias dl d;;l
alias bt w
alias bl b
EOF
}

emit_pipconf() {
  cat <<'EOF'
# Managed by python-dotfiles-bundle
[global]
require-virtualenv = true
disable-pip-version-check = true
timeout = 30
retries = 3

[list]
format = columns
EOF
}

emit_profile_block() {
  cat <<EOF
${MARKER_START}
export PYTHONSTARTUP="\$HOME/.pythonrc.py"
export PIP_REQUIRE_VIRTUALENV="true"
export PYTHONBREAKPOINT="pdb.set_trace"
alias pip-unsafe='PIP_REQUIRE_VIRTUALENV=false pip'
${MARKER_END}
EOF
}

install_file() {
  local target="$1"
  local emitter="$2"
  local tmp
  tmp="$(make_tmp)"
  "$emitter" > "$tmp"

  if [[ -f "$target" ]] && cmp -s "$tmp" "$target"; then
    log "OK" "$target (unchanged)"
    return 0
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    if [[ -f "$target" ]]; then
      log "DRY" "Would backup $target -> ${target}.bak.${STAMP} and update"
    else
      log "DRY" "Would create $target"
    fi
    return 0
  fi

  mkdir -p "$(dirname "$target")"
  if [[ -f "$target" ]]; then
    cp -p "$target" "${target}.bak.${STAMP}"
    log "BAK" "${target}.bak.${STAMP}"
  fi
  mv "$tmp" "$target"
  chmod 0644 "$target"
  log "SET" "$target"
}

strip_profile_block() {
  local src="$1"
  local dst="$2"
  awk -v s="$MARKER_START" -v e="$MARKER_END" '
    $0 == s { skip = 1; next }
    $0 == e { skip = 0; next }
    !skip { print }
  ' "$src" > "$dst"
}

detect_profiles() {
  local profiles=()
  [[ -f "${HOME}/.bashrc" ]] && profiles+=("${HOME}/.bashrc")
  [[ -f "${HOME}/.zshrc" ]] && profiles+=("${HOME}/.zshrc")
  if [[ ${#profiles[@]} -eq 0 ]]; then
    profiles+=("${HOME}/.bashrc")
  fi
  printf '%s\n' "${profiles[@]}"
}

install_profile_block() {
  local profile="$1"
  local tmp_stripped tmp_new
  tmp_stripped="$(make_tmp)"
  tmp_new="$(make_tmp)"

  if [[ -f "$profile" ]]; then
    strip_profile_block "$profile" "$tmp_stripped"
  else
    : > "$tmp_stripped"
  fi

  cp "$tmp_stripped" "$tmp_new"
  if [[ -s "$tmp_new" ]]; then
    printf '\n' >> "$tmp_new"
  fi
  emit_profile_block >> "$tmp_new"

  if [[ -f "$profile" ]] && cmp -s "$tmp_new" "$profile"; then
    log "OK" "$profile (unchanged)"
    return 0
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY" "Would update shell profile block in $profile"
    return 0
  fi

  if [[ -f "$profile" ]]; then
    cp -p "$profile" "${profile}.bak.${STAMP}"
    log "BAK" "${profile}.bak.${STAMP}"
  fi
  mv "$tmp_new" "$profile"
  log "SET" "$profile"
}

uninstall_file() {
  local target="$1"
  local latest_bak=""
  shopt -s nullglob
  local baks=("${target}.bak."*)
  shopt -u nullglob
  if [[ ${#baks[@]} -gt 0 ]]; then
    latest_bak="$(printf '%s\n' "${baks[@]}" | sort | tail -n 1)"
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    [[ -f "$target" ]] && log "DRY" "Would remove $target"
    [[ "$RESTORE" -eq 1 && -n "$latest_bak" ]] && log "DRY" "Would restore $latest_bak -> $target"
    return 0
  fi

  if [[ -f "$target" ]]; then
    rm -f "$target"
    log "DEL" "$target"
  fi
  if [[ "$RESTORE" -eq 1 && -n "$latest_bak" ]]; then
    cp -p "$latest_bak" "$target"
    log "RST" "$target <- $latest_bak"
  fi
}

uninstall_profile_block() {
  local profile="$1"
  [[ -f "$profile" ]] || return 0
  local tmp_stripped
  tmp_stripped="$(make_tmp)"
  strip_profile_block "$profile" "$tmp_stripped"

  if cmp -s "$tmp_stripped" "$profile"; then
    log "OK" "$profile (no managed block)"
    return 0
  fi
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY" "Would remove managed block from $profile"
    return 0
  fi
  cp -p "$profile" "${profile}.bak.${STAMP}"
  mv "$tmp_stripped" "$profile"
  log "DEL" "Managed block removed from $profile"
}

run_verify() {
  local py="${PYTHON_BIN:-python3}"
  command -v "$py" >/dev/null 2>&1 || { log "ERR" "python3 not found"; return 1; }

  "$py" -m py_compile "$PYTHONRC_PATH"
  log "PASS" "py_compile $PYTHONRC_PATH"

  "$py" - <<'PY'
import os, pdb, pathlib

ns = {}
rc = pathlib.Path(os.path.expanduser("~/.pythonrc.py"))
exec(compile(rc.read_text(), str(rc), "exec"), ns)
for fn in ("pp", "dirp", "src", "sig", "where", "env_info"):
    assert callable(ns.get(fn)), f"missing helper: {fn}"

p = pdb.Pdb(readrc=True)
assert any(line.startswith("alias pl ") for line in p.rcLines) or len(p.aliases) >= 1, "pdbrc not loaded"
PY
  log "PASS" "REPL helpers and ~/.pdbrc loaded"

  local pip_out=""
  if pip_out="$(env -u VIRTUAL_ENV PIP_REQUIRE_VIRTUALENV= PIP_CONFIG_FILE="$PIPCONF_PATH" "$py" -m pip install --dry-run pip 2>&1)"; then
    log "FAIL" "pip did not block global install outside virtualenv"
    return 1
  else
    if grep -qi "virtualenv" <<<"$pip_out"; then
      log "PASS" "pip guardrail blocked install outside virtualenv"
    else
      log "FAIL" "pip failed unexpectedly: $pip_out"
      return 1
    fi
  fi

  local p
  while IFS= read -r p; do
    grep -q 'PYTHONSTARTUP' "$p" || { log "FAIL" "PYTHONSTARTUP missing in $p"; return 1; }
    log "PASS" "Profile export present in $p"
  done < <(detect_profiles)
}

main() {
  case "$ACTION" in
    install)
      install_file "$PYTHONRC_PATH" emit_pythonrc
      install_file "$PDBRC_PATH" emit_pdbrc
      install_file "$PIPCONF_PATH" emit_pipconf
      while IFS= read -r prof; do
        install_profile_block "$prof"
      done < <(detect_profiles)
      if [[ "$DRY_RUN" -eq 0 ]]; then
        run_verify
      fi
      ;;
    uninstall)
      uninstall_file "$PYTHONRC_PATH"
      uninstall_file "$PDBRC_PATH"
      uninstall_file "$PIPCONF_PATH"
      while IFS= read -r prof; do
        uninstall_profile_block "$prof"
      done < <(detect_profiles)
      ;;
    verify)
      run_verify
      ;;
  esac
}

main "$@"
```

## Interactive Python Startup (~/.pythonrc.py) with History & Inspection Helpers

`~/.pythonrc.py` runs inside `_setup_python_repl()` and deletes its setup function after exporting only the six helper callables, keeping `globals()` clean during debugging sessions.

| Component | Behavior | Notes |
|---|---|---|
| History persistence | Stores up to 10,000 entries in `${XDG_STATE_HOME:-~/.local/state}/python/history` | Uses `atexit` write hook; handles missing file cleanly |
| Completion binding | Detects `libedit` (macOS) vs GNU `readline` (Linux) | Maps `Tab` via `bind ^I rl_complete` or `tab: complete` |
| Venv-aware prompt | Prepends `(<venv>)` or `(global)` to `sys.ps1` / `sys.ps2` | Wraps ANSI codes in `\001...\002` to prevent readline line-wrap corruption |
| Auto pretty display | Custom `sys.displayhook` pretty-prints containers `> 80` chars | Preserves `_` last-result binding |
| `pp(obj, depth, width)` | `pprint.pprint` wrapper with `width=100` | Explicit depth control for nested dicts/ASTs |
| `dirp(obj, private=False)` | Lists non-dunder attributes with type/`fn` tags | Pass `private=True` to include `_attr` internals |
| `src(obj)` / `where(obj)` | Prints numbered source or `file:line` location | Delegates to `inspect.getsourcelines` / `getsourcefile` |
| `sig(obj)` | Prints callable signature + first docstring block | Safe on bound methods, classes, and functions |
| `env_info()` | Prints `sys.executable`, version, `VIRTUAL_ENV`, `sys.path` | Verifies active interpreter vs expected venv |

## Power-User PDB Config (~/.pdbrc) with Pretty-Print & Stack Inspection Aliases

`~/.pdbrc` uses single-line `alias` definitions with stdlib `pprint` and `inspect` so every alias works in any virtual environment without third-party dependencies.

| Alias | Expansion / Effect | Typical Usage |
|---|---|---|
| `p_ <expr>` | `pprint.pprint(<expr>, width=100)` | Nested JSON, API payloads, nested lists |
| `pp_ <obj>` | Pretty-prints `vars(obj)` if `__dict__` exists, else object | Inspecting ORM models, dataclasses, service instances |
| `pd <obj>` | Filters `obj.__dict__` excluding `__dunder__` keys | Quick instance state dump |
| `pl` | Pretty-prints `locals()` excluding dunders | Current stack frame variables |
| `pg` | Pretty-prints non-callable `globals()` excluding dunders | Module-level config/constants |
| `ps` | Enumerated `inspect.stack()[1:]` (`idx: file:line in func`) | Compact call chain without full source blocks |
| `psrc <obj>` | Prints `inspect.getsource(<obj>)` | Reading external library functions mid-break |
| `pdir <obj>` | Lists non-private attributes of `<obj>` | Filtering noisy `dir()` output |
| `ptype <obj>` | Prints `type(<obj>)` and `__mro__` | Diagnosing mixins, proxies, subclass resolution |
| `penv` | Prints `sys.executable` and `VIRTUAL_ENV` | Confirming debugger interpreter context |
| `nl` / `sl` / `ul` / `dl` | `n;;l`, `s;;l`, `u;;l`, `d;;l` | Step/move stack frames with automatic source context |
| `bt` / `bl` | `w` (where/backtrace) and `b` (list breakpoints) | Muscle-memory parity with `gdb`/`lldb` |

## Pip Safety Config (~/.config/pip/pip.conf) to Prevent Accidental Global Installs

`~/.config/pip/pip.conf` enforces virtualenv isolation at the `pip` configuration layer so `pip install` and `python -m pip install` fail fast outside an active virtual environment.

```ini
[global]
require-virtualenv = true
disable-pip-version-check = true
timeout = 30
retries = 3

[list]
format = columns
```

- **Intentional global/CLI tool escape hatches**:
  - Single-command override: `PIP_REQUIRE_VIRTUALENV=false pip install --user <pkg>` or `pip-unsafe install <pkg>`.
  - Isolated CLI tools: use `pipx install <tool>` or `uv tool install <tool>` (unaffected by `pip.conf`).
  - Explicit flag override: `pip install --require-virtualenv=false <pkg>` (with `--break-system-packages` if targeting PEP 668 externally-managed system Python).

## Shell Profile Exports (PYTHONSTARTUP) & Verification Smoke Check

The installer appends an idempotent marker block (`# >>> python-dotfiles-bundle >>>`) to `~/.bashrc` and/or `~/.zshrc`:

```bash
export PYTHONSTARTUP="$HOME/.pythonrc.py"
export PIP_REQUIRE_VIRTUALENV="true"
export PYTHONBREAKPOINT="pdb.set_trace"
alias pip-unsafe='PIP_REQUIRE_VIRTUALENV=false pip'
```

Reload the shell (`source ~/.bashrc` or `source ~/.zshrc`) and run the built-in smoke check (`./install-python-dotfiles.sh --verify`) or execute the manual verification matrix:

```bash
# 1. Verify REPL startup & helper exports
python3 -c 'exec(open(__import__("os").path.expanduser("~/.pythonrc.py")).read()); env_info(); assert callable(pp) and callable(dirp)'

# 2. Verify PDB config parses and registers aliases
python3 -c 'import pdb; p = pdb.Pdb(readrc=True); assert any("alias pl " in l for l in p.rcLines)'

# 3. Verify pip blocks installs outside a virtualenv (must exit non-zero)
env -u VIRTUAL_ENV PIP_REQUIRE_VIRTUALENV= python3 -m pip install --dry-run pip

# 4. Verify pip succeeds inside an active virtualenv
python3 -m venv /tmp/dotfile-smoke-venv && /
