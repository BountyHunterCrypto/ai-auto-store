# Git Hook Guardrails Kit

# Git Hook Guardrails Kit

## Layout

```text
repo/
├── .githooks/
│   ├── _lib.sh          # Shared utilities, bypass logic, staged-index helpers
│   ├── commit-msg       # Conventional Commit + branch ticket enforcement
│   ├── config.env       # Repo-level thresholds and regex rules
│   ├── pre-commit       # Staged-blob secret scan, max-size check, staged linters
│   ├── pre-push         # Protected branch lock, diff-scoped test runner
│   └── run-ci.sh        # Non-interactive CI parity entrypoint
└── scripts/
    └── install-hooks.sh # Idempotent installer using core.hooksPath
```

---

## Setup

### 1. Create Configuration (`.githooks/config.env`)

```sh
# .githooks/config.env
MAX_FILE_BYTES=2097152          # 2 MiB hard limit per staged blob
PROTECTED_BRANCHES="main master production"
COMMIT_TYPES="feat|fix|chore|docs|refactor|test|ci|perf|build|revert"
TICKET_REGEX='[A-Z]{2,10}-[0-9]+'
FORBIDDEN_FILES_REGEX='(^|/)\.env(\.local|\.prod)?$|\.(pem|key|p12|pfx)$'
SECRET_REGEX='(AKIA[0-9A-Z]{16}|-----BEGIN (RSA|EC|OPENSSH|PGP) PRIVATE KEY-----|ghp_[0-9a-zA-Z]{36}|xox[baprs]-[0-9a-zA-Z-]{10,})'
TEST_CMD="pytest -q"            # Override per repo (e.g., "npm test", "go test ./...")
```

### 2. Create Shared Library (`.githooks/_lib.sh`)

```bash
#!/usr/bin/env bash
set -euo pipefail

HOOKS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(git rev-parse --show-toplevel)"

# shellcheck source=.githooks/config.env
[[ -f "$HOOKS_DIR/config.env" ]] && source "$HOOKS_DIR/config.env"

fail() {
  printf '\033[1;31m[GUARDRAIL FAIL]\033[0m %s\n' "$*" >&2
  exit 1
}

warn() {
  printf '\033[1;33m[GUARDRAIL WARN]\033[0m %s\n' "$*" >&2
}

info() {
  printf '\033[0;36m[GUARDRAIL]\033[0m %s\n' "$*" >&2
}

# Usage: is_skipped "secrets" -> returns 0 if GUARDRAILS_SKIP contains "all" or "secrets"
is_skipped() {
  local check="$1"
  local skip_list=",${GUARDRAILS_SKIP:-},"
  [[ "$skip_list" == *",all,"* || "$skip_list" == *",$check,"* ]]
}

# Iterate staged Added/Copied/Modified/Renamed files safely (NUL-delimited)
staged_files_nul() {
  git diff --cached --name-only --diff-filter=ACMR -z
}
```

### 3. Create Hook Scripts

#### `.githooks/pre-commit`

```bash
#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_lib.sh"

is_skipped "all" && { warn "All pre-commit checks skipped via GUARDRAILS_SKIP"; exit 0; }

# Abort if partially staged files would cause linter/index mismatch
check_partial_staging() {
  local file="$1"
  if ! git diff --quiet -- "$file" && ! git diff --cached --quiet -- "$file"; then
    warn "Partial staging detected on '$file'. Linting staged blob only; un-staged edits ignored."
  fi
}

while IFS= read -r -d '' file; do
  # 1. Forbidden filenames
  if ! is_skipped "filenames" && [[ "$file" =~ $FORBIDDEN_FILES_REGEX ]]; then
    fail "Forbidden sensitive filename staged: '$file' (match: $FORBIDDEN_FILES_REGEX)"
  fi

  # 2. Staged blob size (inspects index, not working tree)
  if ! is_skipped "filesize"; then
    blob_size="$(git cat-file -s ":$file")"
    if (( blob_size > MAX_FILE_BYTES )); then
      fail "Staged blob '$file' is ${blob_size} bytes (limit: ${MAX_FILE_BYTES} bytes). Use Git LFS or remove."
    fi
  fi

  # 3. Secret scan against staged blob content (avoids false positives from unstaged changes)
  if ! is_skipped "secrets"; then
    # Skip binary blobs
    if git diff --cached --numstat -- "$file" | awk '$1 == "-" && $2 == "-" { exit 1 }'; then
      if git show ":$file" | grep -nE "$SECRET_REGEX" >&2; then
        fail "Potential secret detected in staged content of '$file'."
      fi
    fi
  fi

  # 4. Language-scoped fast check on staged blob via stdin/temp
  if ! is_skipped "lint"; then
    check_partial_staging "$file"
    case "$file" in
      *.sh)
        if command -v shellcheck >/dev/null 2>&1; then
          git show ":$file" | shellcheck -s bash - || fail "shellcheck failed on staged '$file'"
        fi
        ;;
      *.py)
        if command -v ruff >/dev/null 2>&1; then
          git show ":$file" | ruff check --stdin-filename "$file" - || fail "ruff failed on staged '$file'"
        fi
        ;;
      *.js|*.ts|*.tsx)
        if command -v eslint >/dev/null 2>&1; then
          git show ":$file" | eslint --stdin --stdin-filename "$file" || fail "eslint failed on staged '$file'"
        fi
        ;;
    esac
  fi
done < <(staged_files_nul)

info "pre-commit passed."
```

#### `.githooks/commit-msg`

```bash
#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_lib.sh"

is_skipped "all" || is_skipped "commit-msg" && exit 0

MSG_FILE="$1"
FIRST_LINE="$(head -n1 "$MSG_FILE")"

# Allow Git-generated merge/revert/fixup/squash commits
if [[ "$FIRST_LINE" =~ ^(Merge|Revert|fixup!|squash!)\  ]]; then
  exit 0
fi

# 1. Enforce Conventional Commit header: type(optional-scope): subject (<= 72 chars)
HEADER_REGEX="^(${COMMIT_TYPES})(\([a-z0-9._-]+\))?!?: .{3,72}$"
if [[ ! "$FIRST_LINE" =~ $HEADER_REGEX ]]; then
  fail "Invalid commit header: '$FIRST_LINE'
Expected: <type>(<scope>): <subject> (max 72 chars)
Allowed types: ${COMMIT_TYPES//|/, }"
fi

# 2. Enforce or auto-append ticket ID extracted from branch name (e.g., feat/ENG-402-auth)
BRANCH="$(git symbolic-ref --short HEAD 2>/dev/null || true)"
if [[ "$BRANCH" =~ ($TICKET_REGEX) ]]; then
  TICKET="${BASH_REMATCH[1]}"
  if ! grep -qE "\b${TICKET}\b" "$MSG_FILE"; then
    printf '\nRefs: %s\n' "$TICKET" >> "$MSG_FILE"
    info "Appended 'Refs: $TICKET' from branch '$BRANCH'."
  fi
fi
```

#### `.githooks/pre-push`

```bash
#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_lib.sh"

is_skipped "all" && { warn "All pre-push checks skipped via GUARDRAILS_SKIP"; exit 0; }

REMOTE_NAME="$1"
ZERO_SHA="0000000000000000000000000000000000000000"
RUN_TESTS=0

while read -r local_ref local_sha remote_ref remote_sha; do
  target_branch="${remote_ref#refs/heads/}"

  # 1. Block direct push (or force-push) to protected branches
  if ! is_skipped "protected-branch"; then
    for protected in $PROTECTED_BRANCHES; do
      if [[ "$target_branch" == "$protected" ]]; then
        fail "Direct push to protected branch '$target_branch' on '$REMOTE_NAME' is blocked. Open a PR."
      fi
    done
  fi

  # Skip test execution on branch deletion
  [[ "$local_sha" == "$ZERO_SHA" ]] && continue

  # Determine commit range being pushed
  if [[ "$remote_sha" == "$ZERO_SHA" ]]; then
    # New branch: compare against default remote tracking branch if present
    base_ref="$(git rev-parse --verify "origin/main" 2>/dev/null || git rev-parse --verify "origin/master" 2>/dev/null || true)"
    range="${base_ref:+${base_ref}..}${local_sha}"
  else
    range="${remote_sha}..${local_sha}"
  fi

  # Only trigger test suite if non-doc files changed in outgoing commits
  if git diff --name-only "$range" | grep -qvE '\.(md|txt|png|svg)$'; then
    RUN_TESTS=1
  fi
done

if (( RUN_TESTS == 1 )) && ! is_skipped "tests"; then
  info "Code changes detected in push range. Running: $TEST_CMD"
  eval "$TEST_CMD" || fail "Pre-push test suite failed."
fi

info "pre-push passed."
```

#### `.githooks/run-ci.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_lib.sh"

BASE_REF="${1:-origin/main}"

# Validate commit messages in PR range
while IFS= read -r sha; do
  tmp_msg="$(mktemp)"
  git log -1 --pretty=%B "$sha" > "$tmp_msg"
  GUARDRAILS_SKIP="commit-msg-skip-none" "$HOOKS_DIR/commit-msg" "$tmp_msg" || { rm -f "$tmp_msg"; fail "Commit $sha failed commit-msg policy"; }
  rm -f "$tmp_msg"
done < <(git rev-list "${BASE_REF}..HEAD")

# Scan changed files in PR range for forbidden paths, size, and secrets
while IFS= read -r -d '' file; do
  [[ "$file" =~ $FORBIDDEN_FILES_REGEX ]] && fail "Forbidden file in PR: $file"
  size="$(git cat-file -s "HEAD:$file")"
  (( size > MAX_FILE_BYTES )) && fail "Oversized file in PR ($size bytes): $file"
  if git show "HEAD:$file" | grep -nE "$SECRET_REGEX" >&2; then
    fail "Secret detected in PR file: $file"
  fi
done < <(git diff --name-only --diff-filter=ACMR -z "${BASE_REF}..HEAD")

info "CI guardrail verification passed."
```

### 4. Install & Activate (`scripts/install-hooks.sh`)

```bash
#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
chmod +x "$REPO_ROOT/.githooks/"{pre-commit,commit-msg,pre-push,run-ci.sh,_lib.sh}
git config --local core.hooksPath .githooks
printf 'Installed Git Hook Guardrails (%s)\n' "$(git config --local --get core.hooksPath)"
```

Run once per clone:

```sh
./scripts/install-hooks.sh
```

---

## Usage

| Action | Command |
| :--- | :--- |
| Install hooks locally | `./scripts/install-hooks.sh` |
| Verify active hooks path | `git config --get core.hooksPath` (expects `.githooks`) |
| Skip single check for one commit | `GUARDRAILS_SKIP=lint git commit -m "chore: wip"` |
| Skip multiple checks | `GUARDRAILS_SKIP=secrets,filesize git commit -m "chore: fixture"` |
| Skip all hooks (emergency) | `git commit --no-verify` or `GUARDRAILS_SKIP=all git push` |
| Run CI parity locally against `origin/main` | `./.githooks/run-ci.sh origin/main` |
| Uninstall / revert to `.git/hooks` | `git config --local --unset core.hooksPath` |

### Key Design Behaviors

- **Index-true scanning:** `pre-commit` reads `git show ":$file"` and `git cat-file -s ":$file"`. Unstaged edits in your working tree will not trigger false positives or mask staged secrets.
- **Zero-byte filename safety:** Uses `git diff -z` and `read -r -d ''` so filenames with spaces or quotes never break hooks.
- **No silent auto-mutating:** Linters fail rather than silently modifying working-tree files and leaving staged/unstaged state desynchronized.

---

## Worked Examples

### Example 1: Catching an Accidental `.env` and AWS Key in Staged Index

Developer stages config files, including an accidentally modified `.env.prod` and a hardcoded AWS access key in `src/s3_client.py` (while having unrelated unstaged work in `src/s3_client.py`).

```sh
$ git add .env.prod src/s3_client.py
$ git commit -m "feat(storage): configure s3 client"
[GUARDRAIL FAIL] Forbidden sensitive filename staged: '.env.prod' (match: (^|/)\.env(\.local|\.prod)?$|\.(pem|key|p12|pfx)$)
```

Developer unstages `.env.prod`, updates `.gitignore`, and retries:

```sh
$ git reset HEAD .env.prod
$ echo ".env.*" >> .gitignore
$ git commit -m "feat(storage): configure s3 client"
[GUARDRAIL WARN] Partial staging detected on 'src/s3_client.py'. Linting staged blob only; un-staged edits ignored.
14:AWS_KEY = "AKIAIOSFODNN7EXAMPLE"
[GUARDRAIL FAIL] Potential secret detected in staged content of 'src/s3_client.py'.
```

Developer replaces the literal key with `os.environ["AWS_ACCESS_KEY_ID"]`, re-stages only that hunk, and commits:

```sh
$ git add -p src/s3_client.py
$ git commit -m "feat(storage): read s3 credentials from environment"
[GUARDRAIL] pre-commit passed.
[GUARDRAIL] Appended 'Refs: PLAT-812' from branch 'feat/PLAT-812-s3-env'.
[feat/PLAT-812-s3-env 9a41c2f] feat(storage): read s3 credentials from environment
 1 file changed, 2 insertions(+), 2 deletions(-)
```

---

### Example 2: Conventional Commit Enforcement & Branch Ticket Injection

Developer is on branch `fix/AUTH-309-token-expiry` and attempts a non-conforming message:

```sh
$ git checkout -b fix/AUTH-309-token-expiry
$ git commit -m "fixed bug with jwt"
[GUARDRAIL] pre-commit passed.
[GUARDRAIL FAIL] Invalid commit header: 'fixed bug with jwt'
Expected: <type>(<scope>): <subject> (max 72 chars)
Allowed types: feat, fix, chore, docs, refactor, test, ci, perf, build, revert
```

Developer supplies a valid Conventional Commit header without manually typing the Jira ID:

```sh
$ git commit -m "fix(jwt): reject expired refresh tokens"
[GUARDRAIL] pre-commit passed.
[GUARDRAIL] Appended 'Refs: AUTH-309' from branch 'fix/AUTH-309-token-expiry'.
[fix/AUTH-309-token-expiry 4d8e110] fix(jwt): reject expired refresh tokens
 1 file changed, 5 insertions(+), 1 deletion(-)
```

Resulting commit message stored in Git:

```sh
$ git log -1 --pretty=%B
fix(jwt): reject expired refresh tokens

Refs: AUTH-309
```

---

### Example 3: Protected Branch Block & Doc-Only Push Optimization

Developer accidentally attempts to push directly while on `main`:

```sh
$ git push origin main
[GUARDRAIL FAIL] Direct push to protected branch 'main' on 'origin' is blocked. Open a PR.
error: failed to push some refs to 'github.com:org/service.git'
```

Developer creates a feature branch with only `README.md` edits and pushes—`pre-push` detects doc-only diff and skips the slow `pytest -q` suite automatically:

```sh
$ git checkout -b docs/update-runbook
$ git commit -am "docs(runbook): add rollback steps"
$ git push -u origin docs/update-runbook
[GUARDRAIL] pre-push passed.
To github.com:org/service.git
 * [new branch]      docs/update-runbook -> docs/update-runbook
```

Developer then commits a Python change on a feature branch with a broken test and pushes:

```sh
$ git commit -am "fix(api): parse timeout header"
$ git push
[GUARDRAIL] Code changes detected in push range. Running: pytest -q
F..                                                                      [100%]
=================================== FAILURES ===================================
_____________________________ test_timeout_header ______________________________
...
[GUARDRAIL FAIL] Pre-push test suite failed.
error: failed to push some refs to 'github.com:org/service.git'
```

Push is aborted locally before polluting CI or remote PR history. Developer fixes the test, amends, and pushes cleanly.
