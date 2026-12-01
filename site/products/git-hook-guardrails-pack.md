# Git Hook Guardrails Pack: 5 Drop-In Shell Hooks

# Git Hook Guardrails Pack: 5 Drop-In Shell Hooks

## 1. Setup & Installation

### Directory Structure

```text
.githooks/
├── _common.sh
├── pre-commit
├── prepare-commit-msg
├── commit-msg
├── pre-push
└── post-checkout
.guardrails.env          # Optional repo-level overrides (tracked)
.guardrails.local.env    # Optional developer overrides (gitignored)
```

### One-Command Bootstrap

Run from repository root:

```bash
mkdir -p .githooks
# After placing the 6 files below into .githooks/:
chmod +x .githooks/_common.sh .githooks/pre-commit .githooks/prepare-commit-msg \
         .githooks/commit-msg .githooks/pre-push .githooks/post-checkout
git config --local core.hooksPath .githooks
```

For team-wide onboarding, add a `Makefile` or `package.json` target:

```makefile
.PHONY: hooks
hooks:
	@chmod +x .githooks/*
	@git config --local core.hooksPath .githooks
	@echo "Guardrail hooks activated via core.hooksPath=.githooks"
```

### Shared Helper (`.githooks/_common.sh`)

```bash
#!/usr/bin/env bash
set -euo pipefail

HOOK_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Load optional config files (repo defaults, then local overrides)
if [[ -f "${HOOK_ROOT}/.guardrails.env" ]]; then
  # shellcheck disable=SC1091
  source "${HOOK_ROOT}/.guardrails.env"
fi
if [[ -f "${HOOK_ROOT}/.guardrails.local.env" ]]; then
  # shellcheck disable=SC1091
  source "${HOOK_ROOT}/.guardrails.local.env"
fi

# Global kill-switch
if [[ "${GUARDRAILS_DISABLE:-0}" == "1" ]]; then
  exit 0
fi

gr_info()  { printf '\033[0;36m[guardrails]\033[0m %s\n' "$*" >&2; }
gr_warn()  { printf '\033[0;33m[guardrails WARN]\033[0m %s\n' "$*" >&2; }
gr_fail()  { printf '\033[0;31m[guardrails BLOCKED]\033[0m %s\n' "$*" >&2; }
```

---

## 2. Hook Implementations

### Hook 1: `.githooks/pre-commit`
**Purpose:** Scans staged additions (`git diff --cached`) for secrets and debug statements; blocks oversized staged blobs and unresolved merge conflict markers.

```bash
#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "$0")/_common.sh"

[[ "${SKIP_PRE_COMMIT:-0}" == "1" ]] && exit 0

MAX_FILE_BYTES="${GR_MAX_FILE_BYTES:-5242880}" # 5 MiB default
BLOCK_DEBUG="${GR_BLOCK_DEBUG:-1}"
FAILURES=0

# 1. Check staged file sizes and merge conflict markers
while IFS= read -r -d '' file; do
  # Skip if deleted or symlink
  mode="$(git ls-files --stage -- "$file" | awk '{print $1}')"
  [[ "$mode" == "120000" ]] && continue

  blob_size="$(git cat-file -s ":$file" 2>/dev/null || echo 0)"
  if (( blob_size > MAX_FILE_BYTES )); then
    gr_fail "Oversized staged file: '$file' (${blob_size} bytes > limit ${MAX_FILE_BYTES})."
    FAILURES=1
  fi

  # Check for conflict markers in added/modified text files
  if git show ":$file" | LC_ALL=C grep -qE '^(<<<<<<< |=======$|>>>>>>> )'; then
    gr_fail "Unresolved merge conflict marker in '$file'."
    FAILURES=1
  fi
done < <(git diff --cached --name-only --diff-filter=ACM -z)

# 2. Scan only newly added lines (+...) in staged diff for secrets
ADDED_DIFF="$(git diff --cached -U0 --no-color --diff-filter=ACM | grep -E '^\+[^+]' || true)"

SECRET_REGEX='(AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|-----BEGIN (RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{82}|xox[baprs]-[0-9A-Za-z-]{10,}|sk_live_[0-9a-zA-Z]{24,}|AIza[0-9A-Za-z_-]{35})'

if [[ -n "$ADDED_DIFF" ]]; then
  if printf '%s\n' "$ADDED_DIFF" | LC_ALL=C grep -nE "$SECRET_REGEX" >/tmp/gr_secrets.$$ 2>/dev/null; then
    gr_fail "Potential secret detected in staged additions:"
    sed 's/^/  /' /tmp/gr_secrets.$$ >&2
    rm -f /tmp/gr_secrets.$$
    FAILURES=1
  fi
  rm -f /tmp/gr_secrets.$$

  # 3. Scan newly added lines for debug artifacts
  if [[ "$BLOCK_DEBUG" == "1" ]]; then
    DEBUG_REGEX='(console\.log\(|debugger;|binding\.pry|pdb\.set_trace\(\)|breakpoint\(\)|fmt\.Print(ln|f)?\()'
    # Exclude test files and this hook directory
    NON_TEST_DIFF="$(git diff --cached -U0 --no-color --diff-filter=ACM -- . ':!*test*' ':!*spec*' ':!.githooks/*' | grep -E '^\+[^+]' || true)"
    if [[ -n "$NON_TEST_DIFF" ]] && printf '%s\n' "$NON_TEST_DIFF" | LC_ALL=C grep -nE "$DEBUG_REGEX" >/tmp/gr_debug.$$ 2>/dev/null; then
      gr_fail "Debug statement detected in non-test staged additions (override: GR_BLOCK_DEBUG=0):"
      sed 's/^/  /' /tmp/gr_debug.$$ >&2
      rm -f /tmp/gr_debug.$$
      FAILURES=1
    fi
    rm -f /tmp/gr_debug.$$
  fi
fi

if (( FAILURES != 0 )); then
  gr_info "Fix issues or bypass once with: SKIP_PRE_COMMIT=1 git commit ..."
  exit 1
fi
```

### Hook 2: `.githooks/prepare-commit-msg`
**Purpose:** Automatically prepends ticket ID (e.g., `ENG-412`) extracted from the current branch name to the commit message template if not already present.

```bash
#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "$0")/_common.sh"

[[ "${SKIP_PREPARE_COMMIT_MSG:-0}" == "1" ]] && exit 0

MSG_FILE="$1"
COMMIT_SOURCE="${2:-}"

# Do not mutate merge, squash, or amend commits
case "$COMMIT_SOURCE" in
  merge|squash|commit) exit 0 ;;
esac

BRANCH="$(git symbolic-ref --short HEAD 2>/dev/null || true)"
[[ -z "$BRANCH" ]] && exit 0

TICKET_PATTERN="${GR_TICKET_REGEX:-[A-Z]{2,10}-[0-9]+}"
TICKET="$(printf '%s' "$BRANCH" | grep -oE "$TICKET_PATTERN" | head -n 1 || true)"

[[ -z "$TICKET" ]] && exit 0

FIRST_LINE="$(grep -vE '^#|^$' "$MSG_FILE" | head -n 1 || true)"

# Skip if ticket is already referenced in first line
if printf '%s' "$FIRST_LINE" | grep -qE "$TICKET"; then
  exit 0
fi

TMP_FILE="$(mktemp)"
if [[ -z "$FIRST_LINE" ]]; then
  {
    printf '[%s] \n' "$TICKET"
    cat "$MSG_FILE"
  } > "$TMP_FILE"
else
  # Prefix existing `-m "..."` message while preserving Conventional Commit if used
  # Example: "feat: add cache" -> "feat: [ENG-412] add cache" or "[ENG-412] ..."
  if printf '%s' "$FIRST_LINE" | grep -qE '^[a-z]+(\([^)]+\))?(!)?: '; then
    sed -E "1s/^([a-z]+(\([^)]+\))?(!)?: )/\1[$TICKET] /" "$MSG_FILE" > "$TMP_FILE"
  else
    {
      printf '[%s] ' "$TICKET"
      cat "$MSG_FILE"
    } > "$TMP_FILE"
  fi
fi

mv "$TMP_FILE" "$MSG_FILE"
```

### Hook 3: `.githooks/commit-msg`
**Purpose:** Enforces Conventional Commits format, subject line length limit, and optional ticket requirement.

```bash
#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "$0")/_common.sh"

[[ "${SKIP_COMMIT_MSG:-0}" == "1" ]] && exit 0

MSG_FILE="$1"
MAX_LEN="${GR_MAX_SUBJECT_LEN:-72}"
TYPES="${GR_COMMIT_TYPES:-feat|fix|chore|docs|style|refactor|perf|test|build|ci|revert}"
REQUIRE_TICKET="${GR_REQUIRE_TICKET:-0}"
TICKET_PATTERN="${GR_TICKET_REGEX:-[A-Z]{2,10}-[0-9]+}"

# Read first non-comment, non-empty line
SUBJECT="$(grep -vE '^#' "$MSG_FILE" | sed '/^[[:space:]]*$/d' | head -n 1 || true)"

if [[ -z "$SUBJECT" ]]; then
  gr_fail "Empty commit message."
  exit 1
fi

# Allow git-generated Merge / Revert messages
if printf '%s' "$SUBJECT" | grep -qE '^(Merge |Revert ")'; then
  exit 0
fi

CC_REGEX="^(${TYPES})(\([a-z0-9._-]+\))?(!)?: .{3,}$"
if ! printf '%s' "$SUBJECT" | grep -qE "$CC_REGEX"; then
  gr_fail "Subject violates Conventional Commits: '$SUBJECT'"
  gr_info "Expected: <type>(<optional-scope>): <description>"
  gr_info "Allowed types: ${TYPES//|/, }"
  exit 1
fi

SUBJECT_LEN="${#SUBJECT}"
if (( SUBJECT_LEN > MAX_LEN )); then
  gr_fail "Subject too long (${SUBJECT_LEN} > ${MAX_LEN} chars): '$SUBJECT'"
  exit 1
fi

if [[ "$REQUIRE_TICKET" == "1" ]] && ! grep -vE '^#' "$MSG_FILE" | grep -qE "$TICKET_PATTERN"; then
  gr_fail "Commit message must include a ticket matching /${TICKET_PATTERN}/ (e.g., ENG-123)."
  exit 1
fi
```

### Hook 4: `.githooks/pre-push`
**Purpose:** Prevents direct/force pushes to protected branches, blocks pushing `WIP`/`fixup!` commits to shared branches, and runs an optional fast verification command.

```bash
#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "$0")/_common.sh"

[[ "${SKIP_PRE_PUSH:-0}" == "1" ]] && exit 0

REMOTE_NAME="$1"
# REMOTE_URL="$2"
PROTECTED_BRANCHES="${GR_PROTECTED_BRANCHES:-main master production release}"
ZERO_SHA="0000000000000000000000000000000000000000"
RAN_TESTS=0

is_protected() {
  local branch="$1"
  for pb in $PROTECTED_BRANCHES; do
    [[ "$branch" == "$pb" ]] && return 0
  done
  return 1
}

while read -r local_ref local_sha remote_ref remote_sha; do
  remote_branch="${remote_ref#refs/heads/}"

  # 1. Block remote deletion of protected branches
  if [[ "$local_sha" == "$ZERO_SHA" ]]; then
    if is_protected "$remote_branch"; then
      gr_fail "Refusing to delete protected branch '$remote_branch' on '$REMOTE_NAME'."
      exit 1
    fi
    continue
  fi

  # 2. Block direct push to protected branches unless explicitly allowed
  if is_protected "$remote_branch" && [[ "${ALLOW_MAIN_PUSH:-0}" != "1" ]]; then
    gr_fail "Direct push to protected branch '$remote_branch' blocked. Open a PR or set ALLOW_MAIN_PUSH=1."
    exit 1
  fi

  # 3. Block non-fast-forward (force) push to protected branches even if ALLOW_MAIN_PUSH=1
  if [[ "$remote_sha" != "$ZERO_SHA" ]] && is_protected "$remote_branch"; then
    if ! git merge-base --is-ancestor "$remote_sha" "$local_sha" 2>/dev/null; then
      gr_fail "Force push (non-fast-forward) to protected branch '$remote_branch' is prohibited."
      exit 1
    fi
  fi

  # 4. Block fixup!/squash!/WIP commits on push
  if [[ "$remote_sha" == "$ZERO_SHA" ]]; then
    RANGE="$local_sha"
  else
    RANGE="${remote_sha}..${local_sha}"
  fi
  BAD_COMMITS="$(git log --format='%h %s' "$RANGE" --grep='^WIP' --grep='^fixup!' --grep='^squash!' -n 5 || true)"
  if [[ -n "$BAD_COMMITS" ]]; then
    gr_fail "Unrebased WIP/fixup!/squash! commits detected in push range:"
    printf '%s\n' "$BAD_COMMITS" | sed 's/^/  /' >&2
    exit 1
  fi

  # 5. Run configured test/lint command once per push
  if [[ -n "${GR_PRE_PUSH_CMD:-}" ]] && (( RAN_TESTS == 0 )); then
    gr_info "Running pre-push check: ${GR_PRE_PUSH_CMD}"
    if ! bash -c "$GR_PRE_PUSH_CMD" </dev/null; then
      gr_fail "Pre-push command failed: ${GR_PRE_PUSH_CMD}"
      exit 1
    fi
    RAN_TESTS=1
  fi
done
```

### Hook 5: `.githooks/post-checkout`
**Purpose:** Detects dependency lockfile drift and submodule changes on branch switches and prints exact sync commands.

```bash
#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "$0")/_common.sh"

[[ "${SKIP_POST_CHECKOUT:-0}" == "1" ]] && exit 0

PREV_HEAD="$1"
NEW_HEAD="$2"
BRANCH_FLAG="$3" # 1 = branch checkout, 0 = file checkout

# Only act on branch/commit switches where HEAD actually moved
[[ "$BRANCH_FLAG" != "1" ]] && exit 0
[[ "$PREV_HEAD" == "$NEW_HEAD" ]] && exit 0

CHANGED_FILES="$(git diff --name-only "$PREV_HEAD" "$NEW_HEAD" 2>/dev/null || true)"
[[ -z "$CHANGED_FILES" ]] && exit 0

check_drift() {
  local pattern="$1"
  local hint="$2"
  if printf '%s\n' "$CHANGED_FILES" | grep -qE "$pattern"; then
    gr_warn "Dependency/schema drift detected ($pattern) -> run: $hint"
  fi
}

check_drift '^package-lock\.json$' 'npm ci'
check_drift '^yarn\.lock$'         'yarn install --frozen-lockfile'
check_drift '^pnpm-lock\.yaml$'    'pnpm install --frozen-lockfile'
check_drift '^poetry\.lock$'       'poetry install'
check_drift '^uv\.lock$'           'uv sync'
check_drift '^Cargo\.lock$'        'cargo fetch'
check_drift '^go\.sum$'            'go mod download'
check_drift '^Gemfile\.lock$'      'bundle install'
check_drift '^\.gitmodules$'       'git submodule update --init --recursive'
```

---

## 3. Configuration & Bypass Reference

### `.guardrails.env` (Repo-Level Defaults)

```bash
# pre-commit
GR_MAX_FILE_BYTES=5242880        # 5 MiB
GR_BLOCK_DEBUG=1                 # 1 = block console.log/debugger/pdb/etc.

# prepare-commit-msg & commit-msg
GR_TICKET_REGEX='[A-Z]{2,10}-[0-9]+'
GR_MAX_SUBJECT_LEN=72
GR_COMMIT_TYPES='feat|fix|chore|docs|style|refactor|perf|test|build|ci|revert'
GR_REQUIRE_TICKET=0              # Set 1 to enforce ticket ID in every commit

# pre-push
GR_PROTECTED_BRANCHES='main master production release'
GR_PRE_PUSH_CMD=''               # e.g. 'npm test -- --run' or 'pytest -q'
```

### Runtime Bypass Flags

| Scope | Env Variable | Effect |
| :--- | :--- | :--- |
| All hooks | `GUARDRAILS_DISABLE=1` | Disables all 5 hooks for one command |
| `pre-commit` | `SKIP_PRE_COMMIT=1` | Skips secret, debug, size, and conflict scans |
| Debug check only | `GR_BLOCK_DEBUG=0` | Allows `console.log`/`pdb`/`debugger` while keeping secret scan active |
| `prepare-commit-msg` | `SKIP_PREPARE_COMMIT_MSG=1` | Disables branch ticket auto-injection |
| `commit-msg` | `SKIP_COMMIT_MSG=1` | Skips Conventional Commit & length checks |
| `pre-push` | `SKIP_PRE_PUSH=1` | Skips branch protection, WIP check, and test command |
| Protected branch | `ALLOW_MAIN_PUSH=1` | Allows fast-forward push to `main`/`master` (force-push still blocked) |
| `post-checkout` | `SKIP_POST_CHECKOUT=1` | Silences lockfile drift warnings |

*Note: Native `git commit --no-verify` and `git push --no-verify` bypass `pre-commit`, `commit-msg`, and `pre-push`, but NOT `prepare-commit-msg` or `post-checkout`. Use the env flags above for granular bypasses without disabling secret scanning.*

---

## 4. Worked Examples

### Example 1: Secret & Debug Artifact Blocked on `pre-commit`, Targeted Remediation

Developer stages a payment module with an accidentally pasted Stripe live key and a `console.log` statement.

```text
$ git add src/billing.ts
$ git commit -m "feat(billing): wire stripe client"
[guardrails BLOCKED] Potential secret detected in staged additions:
  +const STRIPE_KEY = "sk_live_51N9xFakeKey00000000000000";
[guardrails BLOCKED] Debug statement detected in non-test staged additions (override: GR_BLOCK_DEBUG=0):
  +console.log("charging card", payload);
[guardrails] Fix issues or bypass once with: SKIP_PRE_COMMIT=1 git commit ...
```

**Resolution:** Replace hardcoded key with `process.env.STRIPE_KEY`, remove `console.log` (or stage a test file if testing), re-stage, and commit:

```text
$ git add src/billing.ts
$ git commit -m "feat(billing): wire stripe client"
[feat/ENG-412 8f31a2c] feat(billing): [ENG-412] wire stripe client
 1 file changed, 4 insertions(+)
```

---

### Example 2: Branch Ticket Auto-Injection + Invalid `commit-msg` Rejection

Developer checks out branch `feat/PLAT-88-rate-limiter` and tries a non-conventional commit message.

```text
$ git checkout -b feat/PLAT-88-rate-limiter
Switched to a new branch 'feat/PLAT-88-rate-limiter'

$ git commit --allow-empty -m "added rate limiter"
```

Execution flow:
1. `prepare-commit-msg` extracts `PLAT-88` from `feat/PLAT-88-rate-limiter` and rewrites the message to `[PLAT-88] added rate limiter`.
2. `commit-msg` validates against Conventional Commits regex and rejects it:

```text
[guardrails BLOCKED] Subject violates Conventional Commits: '[PLAT-88] added rate limiter'
[guardrails] Expected: <type>(<optional-scope>): <description>
[guardrails] Allowed types: feat, fix, chore, docs, style, refactor, perf, test, build, ci, revert
```

**Resolution:** Use a valid `<type>(<scope>): <description>` message; `prepare-commit-msg` preserves the Conventional Commit prefix and injects `[PLAT-88]` cleanly after the colon:

```text
$ git commit --allow-empty -m "feat(api): add redis token bucket limiter"
[feat/PLAT-88-rate-limiter 4c9d112] feat(api): [PLAT-88] add redis token bucket limiter
```

---

### Example 3: Protected Branch Force-Push Block, Pre-Push Smoke Test, & Lockfile Drift Alert

Developer attempts a force-push to `main`, then switches to a coworker's branch containing updated dependencies.

```text
$ git push --force origin main
[guardrails BLOCKED] Direct push to protected branch 'main' blocked. Open a PR or set ALLOW_MAIN_PUSH=1.
error: failed to push some refs to 'origin'

$ ALLOW_MAIN_PUSH=1 git push --force origin main
[guardrails BLOCKED] Force push (non-fast-forward) to protected branch 'main' is prohibited.
error: failed to push some refs to 'origin'
```

Developer pushes their feature branch instead, with `GR_PRE_PUSH_CMD='pytest -q'` configured in `.guardrails.env`, and hits a failing test before anything leaves the machine:

```text
$ git push -u origin feat/PLAT-88-rate-limiter
[guardrails] Running pre-push check: pytest -q
F...                                                                     [100%]
=================================== FAILURES ===================================
_____________________________ test_bucket_refill _______________________________
...
[guardrails BLOCKED] Pre-push command failed: pytest -q
error: failed to push some refs to 'origin'
```

After fixing the test and pushing, the developer switches to `origin/feat/deps-upgrade` which modified `package-lock.json` and `poetry.lock`:

```text
$ git checkout origin/feat/deps-upgrade
HEAD is now at 91a7b04 chore: bump lockfiles
[guardrails WARN] Dependency/schema drift detected (^package-lock\.json$) -> run: npm ci
[guardrails WARN] Dependency/schema drift detected (^poetry\.lock$) -> run: poetry install
```
