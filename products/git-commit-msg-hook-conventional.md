# Conventional Commits Git Hook Kit

# Conventional Commits Git Hook Kit

## 1. Setup

### Repository Layout

```text
.
├── .githooks/
│   ├── commit-msg
│   └── prepare-commit-msg
├── .gitmessage
└── setup.sh
```

### `.githooks/commit-msg`

```sh
#!/bin/sh
set -eu

MSG_FILE="${1:-}"
if [ -z "$MSG_FILE" ] || [ ! -f "$MSG_FILE" ]; then
  echo "commit-msg: missing commit message file" >&2
  exit 1
fi

# Strip git-commit -v diff scissors and comment lines
CLEAN_MSG=$(awk '/^# -+ >8 -+$/{exit} {print}' "$MSG_FILE" | git stripspace --strip-comments)

if [ -z "$CLEAN_MSG" ]; then
  echo "ERROR: Abort commit due to empty commit message." >&2
  exit 1
fi

HEADER=$(printf '%s\n' "$CLEAN_MSG" | sed -n '1p')
LINE_COUNT=$(printf '%s\n' "$CLEAN_MSG" | wc -l | tr -d ' ')
SECOND_LINE=$(printf '%s\n' "$CLEAN_MSG" | sed -n '2p')

# Bypass automated Git messages
case "$HEADER" in
  Merge\ *|Revert\ \"*|fixup!\ *|squash!\ *|amend!\ *)
    exit 0
    ;;
esac

# Load repository-local overrides or defaults
RAW_TYPES=$(git config --get hooks.cc.types || printf '%s' 'feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert')
TYPES=$(printf '%s' "$RAW_TYPES" | tr ',' '|' | tr -d ' ')
MAX_LEN=$(git config --get hooks.cc.maxHeaderLength || printf '%s' '72')
REQ_SCOPE=$(git config --bool --get hooks.cc.requireScope || printf '%s' 'false')

if [ "$REQ_SCOPE" = "true" ]; then
  SCOPE_QUANT=""
else
  SCOPE_QUANT="?"
fi

HEADER_REGEX="^(${TYPES})(\([a-zA-Z0-9._/-]+\))${SCOPE_QUANT}(!)?: [^[:space:]].*$"

fail() {
  echo "ERROR: Invalid Conventional Commit message." >&2
  echo "  Reason: $1" >&2
  echo "  Header: \"$HEADER\"" >&2
  echo "  Format: <type>[optional (<scope>)][!]: <description>" >&2
  echo "  Types : $(printf '%s' "$TYPES" | tr '|' ',')" >&2
  exit 1
}

if ! printf '%s\n' "$HEADER" | grep -Eq "$HEADER_REGEX"; then
  if [ "$REQ_SCOPE" = "true" ]; then
    fail "Header must match format and include a mandatory (<scope>)."
  else
    fail "Header does not match Conventional Commits v1.0.0 specification."
  fi
fi

if [ "${#HEADER}" -gt "$MAX_LEN" ]; then
  fail "Header exceeds ${MAX_LEN} characters (${#HEADER} chars)."
fi

case "$HEADER" in
  *.)
    fail "Header description must not end with a trailing period."
    ;;
esac

if [ "$LINE_COUNT" -gt 1 ] && [ -n "$SECOND_LINE" ]; then
  fail "Line 2 must be blank to separate header from body/footers."
fi

# Catch malformed breaking-change footers that break automated changelog generators
if printf '%s\n' "$CLEAN_MSG" | sed '1,2d' | grep -Eiq '^breaking[ -]change([^:]|:[^[:space:]])'; then
  fail "Breaking change footer must use exact prefix 'BREAKING CHANGE: ' or 'BREAKING-CHANGE: '."
fi

if printf '%s\n' "$CLEAN_MSG" | sed '1,2d' | grep -Eq '^breaking[ -]change: '; then
  fail "'BREAKING CHANGE: ' footer keyword must be uppercase."
fi

exit 0
```

### `.githooks/prepare-commit-msg`

```sh
#!/bin/sh
set -eu

MSG_FILE="${1:-}"
COMMIT_SOURCE="${2:-}"

# Only pre-populate interactive fresh commits (empty source or template)
case "$COMMIT_SOURCE" in
  ""|template)
    ;;
  *)
    exit 0
    ;;
esac

BRANCH=$(git symbolic-ref --short HEAD 2>/dev/null || true)
[ -z "$BRANCH" ] && exit 0

# Extract optional type and ticket ID (e.g., feat/ENG-402-oauth-pkce -> feat, ENG-402)
TYPE=""
TICKET=""

case "$BRANCH" in
  feat/*|fix/*|docs/*|style/*|refactor/*|perf/*|test/*|build/*|ci/*|chore/*|revert/*)
    TYPE=${BRANCH%%/*}
    ;;
esac

TICKET=$(printf '%s\n' "$BRANCH" | grep -Eo '[A-Z]{2,10}-[0-9]+' | head -n 1 || true)

[ -z "$TYPE" ] && [ -z "$TICKET" ] && exit 0

TMP_FILE=$(mktemp)
trap 'rm -f "$TMP_FILE"' EXIT

{
  if [ -n "$TYPE" ]; then
    printf '%s: \n' "$TYPE"
  else
    printf '\n'
  fi
  if [ -n "$TICKET" ]; then
    printf '\nRefs: %s\n' "$TICKET"
  fi
  cat "$MSG_FILE"
} > "$TMP_FILE"

mv "$TMP_FILE" "$MSG_FILE"
```

### `.gitmessage`

```text

# <type>[optional (<scope>)][!]: <description> (max 72 chars, imperative, no trailing '.')
#
# [optional body: explain WHAT and WHY, wrap at 72 chars]
#
# [optional footer(s):]
# BREAKING CHANGE: <migration notes>
# Refs: <ISSUE-123>
#
# Types: feat | fix | docs | style | refactor | perf | test | build | ci | chore | revert
```

### `setup.sh`

```sh
#!/bin/sh
set -eu

ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"

chmod +x .githooks/commit-msg .githooks/prepare-commit-msg
git config core.hooksPath .githooks
git config commit.template .gitmessage

echo "Configured core.hooksPath=.githooks and commit.template=.gitmessage"
```

### Installation Command

```sh
chmod +x setup.sh && ./setup.sh
```

---

## 2. Configuration

Overrides are stored per-repository in `.git/config` without modifying hook scripts.

| Git Config Key | Default | Effect | Example |
| :--- | :--- | :--- | :--- |
| `hooks.cc.types` | `feat\|fix\|docs\|style\|refactor\|perf\|test\|build\|ci\|chore\|revert` | Allowed commit types (comma or pipe delimited) | `git config hooks.cc.types "feat,fix,chore,ci"` |
| `hooks.cc.maxHeaderLength` | `72` | Maximum character length of line 1 | `git config hooks.cc.maxHeaderLength 50` |
| `hooks.cc.requireScope` | `false` | Require `(<scope>)` on every commit | `git config hooks.cc.requireScope true` |

Reset to defaults:

```sh
git config --unset-all hooks.cc.types || true
git config --unset-all hooks.cc.maxHeaderLength || true
git config --unset-all hooks.cc.requireScope || true
```

---

## 3. Usage

### Grammar

```text
<type>[optional (<scope>)][!]: <description>

[optional body]

[optional footer(s)]
```

### Type Semantics (SemVer Mapping)

| Type | Purpose | SemVer Impact |
| :--- | :--- | :--- |
| `feat` | New user-facing feature | `MINOR` |
| `fix` | Bug fix | `PATCH` |
| `perf` | Performance improvement | `PATCH` (tooling-dependent) |
| `refactor` | Code restructuring without behavior change | None |
| `docs` | Documentation only | None |
| `test` | Adding or correcting tests | None |
| `build` | Build system or external dependencies | None |
| `ci` | CI/CD pipeline configuration | None |
| `style` | Formatting, whitespace, missing semicolons | None |
| `chore` | Maintenance tasks not modifying `src` or `test` | None |
| `revert` | Reverts a previous commit | Mirrors reverted commit |
| `!` or `BREAKING CHANGE:` | Incompatible API/behavior change | `MAJOR` |

### Daily Commands

```sh
# Standard single-line commit
git commit -m "feat(billing): support idempotency keys on charge endpoint"

# Multi-line commit via CLI (note the blank line before body/footer)
git commit -m "fix(worker): prevent double-ack on SIGTERM" -m "Refs: OPS-819"

# Interactive editor commit (triggers prepare-commit-msg + .gitmessage)
git commit

# Emergency bypass (use only for WIP/local saves before squashing)
git commit --no-verify -m "wip: temporary checkpoint"
```

### CI Pull-Request Validation

Validate every commit in a feature branch against `origin/main` using the same hook script:

```sh
#!/bin/sh
set -eu
for sha in $(git rev-list origin/main..HEAD); do
  tmp=$(mktemp)
  git log -1 --format=%B "$sha" > "$tmp"
  .githooks/commit-msg "$tmp"
  rm -f "$tmp"
done
```

---

## 4. Worked Examples

### Example 1: Scoped Feature Commit

**Scenario:** Adding OAuth2 PKCE verification to the authentication service.

```sh
git add src/auth/pkce.go src/auth/pkce_test.go
git commit -m "feat(auth): enforce S256 PKCE code challenge on token exchange"
```

**Hook Execution & Result:**
- Line 1 length: `64` chars (`<= 72`).
- Matches type `feat`, scope `(auth)`, non-empty description without trailing period.
- Exit code `0`:

```text
[main 9c41e2a] feat(auth): enforce S256 PKCE code challenge on token exchange
 2 files changed, 148 insertions(+)
```

---

### Example 2: Breaking Change with Body and Footers

**Scenario:** Removing legacy `v1` pagination cursor parameters in favor of opaque base64 tokens.

```sh
git commit -F - <<'EOF'
refactor(api)!: replace offset/limit pagination with opaque cursor tokens

Offset pagination caused full-table scans past 100k rows under concurrent
writes. Endpoints now accept `cursor` and `page_size` query parameters.

BREAKING CHANGE: Query parameters `offset` and `limit` are removed from GET /v2/orders. Clients must pass `cursor` from `meta.next_cursor`.
Refs: API-1104
EOF
```

**Hook Execution & Result:**
- Header `refactor(api)!: replace offset/limit pagination with opaque cursor tokens` is `70` chars (`<= 72`).
- Line 2 is blank.
- `BREAKING CHANGE: ` is uppercase with colon+space.
- Exit code `0`:

```text
[main 3f8b019] refactor(api)!: replace offset/limit pagination with opaque cursor tokens
 5 files changed, 212 insertions(+), 94 deletions(-)
```

---

### Example 3: Rejected Commit and Remediation

**Scenario:** Developer omits the type prefix, exceeds length/punctuation rules, or misformats the breaking-change footer.

**Attempt 1 (Rejected — missing type & trailing period):**

```sh
git commit -m "Added retry backoff to S3 uploader."
```

**Output:**

```text
ERROR: Invalid Conventional Commit message.
  Reason: Header does not match Conventional Commits v1.0.0 specification.
  Header: "Added retry backoff to S3 uploader."
  Format: <type>[optional (<scope>)][!]: <description>
  Types : feat,fix,docs,style,refactor,perf,test,build,ci,chore,revert
```

**Attempt 2 (Rejected — missing blank line before body):**

```sh
git commit -F - <<'EOF'
fix(storage): add exponential backoff to S3 uploader
Prevents transient 503 SlowDown failures during bulk exports.
EOF
```

**Output:**

```text
ERROR: Invalid Conventional Commit message.
  Reason: Line 2 must be blank to separate header from body/footers.
  Header: "fix(storage): add exponential backoff to S3 uploader"
  Format: <type>[optional (<scope>)][!]: <description>
  Types : feat,fix,docs,style,refactor,perf,test,build,ci,chore,revert
```

**Attempt 3 (Accepted):**

```sh
git commit -F - <<'EOF'
fix(storage): add exponential backoff to S3 uploader

Prevents transient 503 SlowDown failures during bulk exports.
EOF
```

**Output:**

```text
[main 7a12d44] fix(storage): add exponential backoff to S3 uploader
 1 file changed, 27 insertions(+), 4 deletions(-)
```

---

### Example 4: Branch-Assisted Interactive Commit (`prepare-commit-msg`)

**Scenario:** Working on branch `fix/ENG-402-race-in-session-cache` and launching an interactive commit.

```sh
git checkout -b fix/ENG-402-race-in-session-cache
git add internal/cache/session.go
git commit
```

**Buffer opened in `$EDITOR` by `prepare-commit-msg` + `.gitmessage`:**

```text
fix: 

Refs: ENG-402

# <type>[optional (<scope>)][!]: <description> (max 72 chars, imperative, no trailing '.')
#
# [optional body: explain WHAT and WHY, wrap at 72 chars]
#
# [optional footer(s):]
# BREAKING CHANGE: <migration notes>
# Refs: <ISSUE-123>
#
# Types: feat | fix | docs | style | refactor | perf | test | build | ci | chore | revert
```

**Developer edits line 1 to add scope and description, then saves:**

```text
fix(cache): guard session map reads with RWMutex

Refs: ENG-402
```

**Hook Execution & Result:**
- `commit-msg` strips `#` comments, verifies header (`50` chars), blank line 2, and `Refs: ENG-402`.
- Exit code `0`:

```text
[fix/ENG-402-race-in-session-cache e81c90b] fix(cache): guard session map reads with RWMutex
 1 file changed, 14 insertions(+), 6 deletions(-)
```
