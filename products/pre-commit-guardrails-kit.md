# Pre-Commit Guardrails Kit

# Pre-Commit Guardrails Kit

## 1. Setup

### Prerequisites
Install `pre-commit` globally via `pipx` or Homebrew to keep hook environments isolated from project dependencies:

```bash
# macOS / Linux (Homebrew)
brew install pre-commit

# Cross-platform (pipx)
pipx install pre-commit
```

### Bootstrap Repository
Run from repository root after creating the config files in Section 2:

```bash
# Install commit-stage and commit-msg hooks
pre-commit install --install-hooks
pre-commit install --hook-type commit-msg

# Verify installation against entire codebase
pre-commit run --all-files
```

### Team Onboarding (Optional `Makefile` Target)
Add to `Makefile` so new contributors initialize guardrails in one command:

```makefile
.PHONY: setup-hooks
setup-hooks:
	pre-commit install --install-hooks
	pre-commit install --hook-type commit-msg
```

---

## 2. Configuration

### `.pre-commit-config.yaml`
Place at repository root. Covers secret scanning, file hygiene, Python linting/formatting, shell script static analysis, and Conventional Commits enforcement.

```yaml
default_install_hook_types: [pre-commit, commit-msg]
default_stages: [pre-commit]
fail_fast: false

repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: check-added-large-files
        args: ["--maxkb=1024"]
      - id: check-merge-conflict
      - id: check-yaml
      - id: check-json
      - id: check-toml
      - id: detect-private-key
      - id: end-of-file-fixer
      - id: trailing-whitespace
      - id: no-commit-to-branch
        args: ["--branch", "main", "--branch", "master"]

  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.21.2
    hooks:
      - id: gitleaks

  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.8.4
    hooks:
      - id: ruff
        args: ["--fix", "--exit-non-zero-on-fix"]
      - id: ruff-format

  - repo: https://github.com/shellcheck-py/shellcheck-py
    rev: v0.10.0.1
    hooks:
      - id: shellcheck
        args: ["--severity=warning"]

  - repo: https://github.com/compilerla/conventional-pre-commit
    rev: v3.6.0
    hooks:
      - id: conventional-pre-commit
        stages: [commit-msg]
        args: [feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert]
```

### `pyproject.toml` (Ruff Policy)
Place at repository root to enforce strict static checks beyond default `E`/`F` rules:

```toml
[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = [
  "E",   # pycodestyle errors
  "F",   # pyflakes
  "I",   # isort
  "B",   # flake8-bugbear
  "S",   # flake8-bandit (security)
  "UP",  # pyupgrade
]
ignore = ["S101"] # allow assert in tests if needed; scope with per-file-ignores in prod

[tool.ruff.lint.per-file-ignores]
"tests/**/*.py" = ["S101", "S105", "S106"]
```

### `.gitleaks.toml` (Custom Allowlists)
Place at repository root to prevent false positives on mock fixtures without disabling scanning:

```toml
title = "Project Gitleaks Config"

[extend]
useDefault = true

[allowlist]
description = "Ignore deterministic test fixtures and example env files"
paths = [
  '''^\.env\.example$''',
  '''^tests/fixtures/.*$''',
]
```

---

## 3. Usage

### Command Reference

| Action | Command |
| :--- | :--- |
| Normal commit (runs on staged files) | `git commit -m "feat(auth): add token refresh"` |
| Run all hooks across all tracked files | `pre-commit run --all-files` |
| Run a single hook on specific files | `pre-commit run gitleaks --files src/config.py` |
| Skip a single noisy hook once | `SKIP=shellcheck git commit -m "chore: wip script"` |
| Emergency bypass of all hooks | `git commit --no-verify -m "hotfix: emergency rollback"` |
| Bump hook revisions to latest tags | `pre-commit autoupdate` |
| Clear corrupted hook cache | `pre-commit clean` |

### Behavioral Rules
1. **Auto-fixers (`ruff`, `trailing-whitespace`, `end-of-file-fixer`)**: Modify files in place and **fail** the commit intentionally so you inspect and `git add` the modified diff before committing.
2. **Branch Guard (`no-commit-to-branch`)**: Rejects direct commits on `main` or `master`. Create a feature branch (`git checkout -b fix/issue-12`).
3. **Commit Message Hook**: Runs only after file checks pass. Requires `<type>(<optional-scope>): <description>`.

---

## 4. Worked Examples

### Example 1: Blocking an Accidental Secret Leak (`gitleaks`)

**Scenario:** Developer hardcodes an AWS access key while testing S3 uploads and attempts to commit `src/storage.py`.

```python
# src/storage.py
import boto3

client = boto3.client(
    "s3",
    aws_access_key_id="AKIAIOSFODNN7EXAMPLEKEY",
    aws_secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
)
```

**Execution & Failure:**
```console
$ git add src/storage.py
$ git commit -m "feat(storage): add s3 client"
Detect hardcoded secrets.................................................Failed
- hook id: gitleaks
- exit code: 1

Finding:     aws_access_key_id="AKIAIOSFODNN7EXAMPLEKEY",
Secret:      AKIAIOSFODNN7EXAMPLEKEY
RuleID:      aws-access-token
File:        src/storage.py
Line:        5
```

**Remediation:** Move credentials to environment variables (`os.environ`) and document placeholders in `.env.example` (allowlisted in `.gitleaks.toml`).

```python
# src/storage.py
import os
import boto3

client = boto3.client(
    "s3",
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
)
```

**Retry & Pass:**
```console
$ git add src/storage.py
$ git commit -m "feat(storage): read s3 credentials from env"
check-added-large-files..................................................Passed
detect-private-key.......................................................Passed
end-of-file-fixer........................................................Passed
trailing-whitespace......................................................Passed
gitleaks.................................................................Passed
ruff.....................................................................Passed
ruff-format..............................................................Passed
conventional-pre-commit..................................................Passed
[feat/s3-client 8a21c04] feat(storage): read s3 credentials from env
 1 file changed, 5 insertions(+), 3 deletions(-)
```

---

### Example 2: Auto-Formatting + Catching a Bugbear Logic Defect (`ruff`)

**Scenario:** Developer stages `src/cache.py` with unorganized imports, bad spacing, and a mutable default argument (`B006`).

```python
# src/cache.py
import sys, os


def append_tag(tag: str, tags: list[str] = []):
    tags.append(tag)
    return tags
```

**Execution & Failure:**
```console
$ git add src/cache.py
$ git commit -m "feat(cache): add tag helper"
end-of-file-fixer........................................................Passed
trailing-whitespace......................................................Passed
ruff.....................................................................Failed
- hook id: ruff
- exit code: 1

src/cache.py:1:8: F401 [*] `sys` imported but unused
src/cache.py:1:13: F401 [*] `os` imported but unused
src/cache.py:4:42: B006 Do not use mutable data structures for argument defaults
Found 3 errors (2 fixed, 1 remaining).
[*] 2 fixable with the `--fix` option.
ruff-format..............................................................Passed
```

**Remediation:** `ruff` automatically removed unused `sys, os` imports in the working tree, leaving `B006` for manual correction. Fix `B006` using `None` sentinel, inspect diff, re-stage, and commit.

```python
# src/cache.py
def append_tag(tag: str, tags: list[str] | None = None) -> list[str]:
    if tags is None:
        tags = []
    tags.append(tag)
    return tags
```

**Retry & Pass:**
```console
$ git add src/cache.py
$ git commit -m "feat(cache): add tag helper"
ruff.....................................................................Passed
ruff-format..............................................................Passed
conventional-pre-commit..................................................Passed
[feat/cache 4f91e12] feat(cache): add tag helper
 1 file changed, 5 insertions(+)
```

---

### Example 3: Multi-Gate Catch — Shell Injection Risk, Oversized Artifact, and Bad Commit Message

**Scenario:** Developer writes a deployment script (`scripts/deploy.sh`) with unquoted variables, accidentally stages a 4.2 MB build tarball (`dist/bundle.tar.gz`), and uses a non-conventional commit message.

```bash
# scripts/deploy.sh
#!/usr/bin/env bash
TARGET_DIR=$1
rm -rf $TARGET_DIR/*
```

**Execution & Failure (Pre-Commit Stage):**
```console
$ git add scripts/deploy.sh dist/bundle.tar.gz
$ git commit -m "wip deploy"
check for added large files..............................................Failed
- hook id: check-added-large-files
- exit code: 1

dist/bundle.tar.gz (4300 KB) exceeds 1024 KB.
shellcheck...............................................................Failed
- hook id: shellcheck
- exit code: 1

In scripts/deploy.sh line 3:
rm -rf $TARGET_DIR/*
       ^---------^ SC2086 (info): Double quote to prevent globbing and word splitting.
```

*(Note: `shellcheck` with `--severity=warning` also flags `SC2115` if `$TARGET_DIR` could be empty—using `"${TARGET_DIR:?}/"*` prevents wiping `/`.)*

**Remediation Step 1 (Fix artifacts & shell script):**
```bash
# Unstage binary artifact and ignore dist/
git reset HEAD dist/bundle.tar.gz
echo "dist/" >> .gitignore
```

```bash
# scripts/deploy.sh
#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="${1:?Usage: deploy.sh <target_dir>}"
rm -rf "${TARGET_DIR:?}"/*
```

**Execution & Failure (Commit-Msg Stage):**
```console
$ git add scripts/deploy.sh .gitignore
$ git commit -m "wip deploy"
check for added large files..............................................Passed
shellcheck...............................................................Passed
conventional-pre-commit..................................................Failed
- hook id: conventional-pre-commit
- exit code: 1

[Bad Commit message] >> wip deploy
Your commit message does not follow Conventional Commits formatting.
```

**Remediation Step 2 (Valid commit message) & Pass:**
```console
$ git commit -m "build(deploy): add target directory cleanup script"
check for added large files..............................................Passed
end-of-file-fixer........................................................Passed
trailing-whitespace......................................................Passed
gitleaks.................................................................Passed
shellcheck...............................................................Passed
conventional-pre-commit..................................................Passed
[feat/deploy 91c0a77] build(deploy): add target directory cleanup script
 2 files changed, 6 insertions(+)
```

---

## 5. CI/CD Enforcement

Local hooks can be bypassed with `--no-verify`. Mirror all checks on pull requests to enforce guardrails at merge time.

### `.github/workflows/guardrails.yml`
```yaml
name: Guardrails

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

jobs:
  pre-commit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - uses: pre-commit/action@v3.0.1

  commitlint-pr:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Validate PR commit messages
        run: |
          pipx install pre-commit
          git log --format=%s origin/${{ github.base_ref }}..HEAD | while read -r msg; do
            echo "$msg" > /tmp/COMMIT_MSG
            pre-commit run conventional-pre-commit --hook-stage commit-msg --commit-msg-filename /tmp/COMMIT_MSG
          done
```
