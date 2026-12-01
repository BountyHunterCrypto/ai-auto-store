# Git Pre-Commit Safety Hooks: Copy-Paste Guardrails for JS/TS Repos

# Git Pre-Commit Safety Hooks: Copy-Paste Guardrails for JS/TS Repos

## Setup

### 1. Install Dependencies

```bash
# npm
npm install -D husky lint-staged

# pnpm
pnpm add -D husky lint-staged

# yarn
yarn add -D husky lint-staged
```

Initialize Husky (creates `.husky/` and adds `"prepare": "husky"` to `package.json`):

```bash
npx husky init
```

### 2. Configure `package.json`

Add or merge these scripts and engine assumptions:

```json
{
  "scripts": {
    "prepare": "husky",
    "typecheck": "tsc --noEmit",
    "lint": "eslint . --max-warnings=0",
    "format:check": "prettier --check ."
  }
}
```

### 3. Configure `.husky/pre-commit`

Replace `.husky/pre-commit` with a fail-fast runner executing custom guards and `lint-staged`:

```sh
set -e

node .husky/checks/secrets-guard.mjs
node .husky/checks/diff-guard.mjs
node .husky/checks/hygiene-guard.mjs

npx lint-staged
```

Make helper directory:

```bash
mkdir -p .husky/checks
chmod +x .husky/pre-commit
```

### 4. Configure `.lintstagedrc.mjs`

Create `.lintstagedrc.mjs` at repo root. Note the function wrapper for `tsc`—passing filenames directly to `tsc` causes TypeScript to ignore `tsconfig.json`.

```js
export default {
  '*.{ts,tsx}': [
    'eslint --fix --max-warnings=0',
    'prettier --write',
    () => 'tsc --noEmit',
  ],
  '*.{js,jsx,mjs,cjs}': [
    'eslint --fix --max-warnings=0',
    'prettier --write',
  ],
  '*.{json,md,yml,yaml,css,scss}': ['prettier --write'],
};
```

---

## Usage

### Normal Workflow

Stage files and commit as usual. Hooks run automatically against staged state only:

```bash
git add src/auth.ts
git commit -m "feat(auth): validate refresh token expiry"
```

### Partial Staging Safety

`lint-staged` stashes unstaged changes before running fixers and restores them afterward. Avoid running `git commit -a` if you want granular hunk checks; stage explicitly with `git add -p`.

### Bypassing Hooks (Emergency / WIP Only)

```bash
# Skip all pre-commit hooks for local WIP checkpointing
git commit --no-verify -m "wip: broken intermediate state"
```

Do not use `--no-verify` on protected branches. Always mirror these checks in CI because local hooks can be skipped.

### Selective Bypass via Inline Directives

Configured in `diff-guard.mjs` (Example 3):
* Append `// hook-ignore: console` to intentionally keep a `console.log`.
* Append `// hook-ignore: ts-suppress` to justify a `@ts-expect-error`.

### Running Guards Manually (Without Committing)

```bash
node .husky/checks/secrets-guard.mjs && \
node .husky/checks/diff-guard.mjs && \
node .husky/checks/hygiene-guard.mjs && \
npx lint-staged
```

### Disabling Hooks Temporarily in Automated Environments

```bash
HUSKY=0 git commit -m "chore: automated release bump"
```

---

## Worked Examples

### Example 1: Staged-Only Typecheck, Lint, and Auto-Format

**Goal:** Auto-format staged code, fail on ESLint warnings, and verify full-project type safety whenever `.ts`/`.tsx` files change.

**Files Involved:** `.lintstagedrc.mjs` (from Setup).

**Scenario:** Developer modifies `src/api/user.ts` with an unused variable, sloppy formatting, and a type mismatch in a consumer file `src/pages/profile.tsx`.

```ts
// src/api/user.ts
export interface User { id: string; role: 'admin' | 'member' }
export function getUser(): User {
  const unusedFlag = true
  return {id: '123', role: 'guest'}
}
```

**Execution:**

```bash
git add src/api/user.ts
git commit -m "feat: add getUser"
```

**Hook Output:**

```text
✔ Backed up original state in git stash
⚠ Running tasks for staged files...
  ❯ .lintstagedrc.mjs — 1 file
    ❯ *.{ts,tsx} — 1 file
      ✖ eslint --fix --max-warnings=0 [FAILED]
        /repo/src/api/user.ts
          3:9  error  'unusedFlag' is assigned a value but never used  @typescript-eslint/no-unused-vars
```

If ESLint passes after removing `unusedFlag`, Prettier reformats line 4 and re-stages it, then `tsc --noEmit` runs:

```text
      ✔ eslint --fix --max-warnings=0
      ✔ prettier --write
      ✖ tsc --noEmit [FAILED]
        src/api/user.ts(4,21): error TS2322: Type '"guest"' is not assignable to type '"admin" | "member"'.
```

**Resolution:** Fix return value to `'member'`, re-stage, and commit:

```bash
git add src/api/user.ts
git commit -m "feat: add getUser"
# Exit 0: Prettier changes auto-staged, typecheck green, commit created.
```

---

### Example 2: Zero-Dependency Secret & `.env` Leak Blocker

**Goal:** Block staged `.env` files (excluding templates) and high-confidence secret patterns in added lines before they enter git history. Cross-platform (Node ESM, no GNU `grep -P` dependency).

**Create `.husky/checks/secrets-guard.mjs`:**

```js
import { execFileSync } from 'node:child_process';

const FORBIDDEN_FILES = [
  /^\.env($|\.(?!example$|template$|sample$).*)/i,
  /\.pem$/i,
  /\.key$/i,
  /id_rsa/i,
  /service-account.*\.json$/i,
];

const SECRET_PATTERNS = [
  { name: 'AWS Access Key', regex: /\bAKIA[0-9A-Z]{16}\b/ },
  { name: 'GitHub Token', regex: /\bgh[pousr]_[A-Za-z0-9_]{36,}\b/ },
  { name: 'Stripe Live Key', regex: /\bsk_live_[0-9a-zA-Z]{24,}\b/ },
  { name: 'Slack Token', regex: /\bxox[baprs]-[0-9A-Za-z-]{10,}\b/ },
  { name: 'Private Key Header', regex: /-----BEGIN (RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----/ },
  {
    name: 'Hardcoded Credential Assignment',
    regex: /\b(api[_-]?key|secret|password|passwd|auth[_-]?token)\s*[:=]\s*['"][^'"]{12,}['"]/i,
  },
];

const stagedFiles = execFileSync(
  'git',
  ['diff', '--cached', '--name-only', '--diff-filter=ACM', '-z'],
  { encoding: 'utf8' }
)
  .split('\0')
  .filter(Boolean);

const errors = [];

for (const file of stagedFiles) {
  const base = file.split('/').pop();
  if (FORBIDDEN_FILES.some((re) => re.test(file) || re.test(base))) {
    errors.push(`Blocked sensitive file: ${file}`);
  }
}

const diff = execFileSync(
  'git',
  ['diff', '--cached', '-U0', '--diff-filter=ACM', '--no-color'],
  { encoding: 'utf8', maxBuffer: 10 * 1024 * 1024 }
);

let currentFile = '';
for (const line of diff.split('\n')) {
  if (line.startsWith('+++ b/')) {
    currentFile = line.slice(6);
    continue;
  }
  if (!line.startsWith('+') || line.startsWith('+++')) continue;
  if (line.includes('hook-ignore: secret')) continue;

  const content = line.slice(1);
  for (const { name, regex } of SECRET_PATTERNS) {
    if (regex.test(content)) {
      errors.push(`Potential ${name} in ${currentFile}`);
    }
  }
}

if (errors.length > 0) {
  console.error('\n[secrets-guard] Commit blocked:');
  for (const err of errors) console.error(`  - ${err}`);
  console.error('Remove secrets or append "// hook-ignore: secret" for false positives.\n');
  process.exit(1);
}
```

**Scenario:** Developer accidentally stages `.env.local` and leaves a Stripe test-prod key in `src/billing.ts`.

```ts
// src/billing.ts
const stripeKey = 'sk_live_51Hxxxxxxxxxxxxxxxxxxxxxxxxx';
```

**Execution & Output:**

```bash
git add .env.local src/billing.ts
git commit -m "chore: wire billing client"
```

```text
[secrets-guard] Commit blocked:
  - Blocked sensitive file: .env.local
  - Potential Stripe Live Key in src/billing.ts
Remove secrets or append "// hook-ignore: secret" for false positives.
```

**Resolution:**

```bash
git reset HEAD .env.local
echo ".env.local" >> .gitignore
# Replace hardcoded key in src/billing.ts with process.env.STRIPE_SECRET_KEY
git add .gitignore src/billing.ts
git commit -m "chore: wire billing client"
```

---

### Example 3: Added-Line Debug & Test-Focus Blocker

**Goal:** Prevent `debugger`, `.only` tests, `console.log`, and `@ts-ignore`/`@ts-nocheck` from entering the codebase—scanning **only newly added lines** (`git diff --cached -U0`) so legacy files don't block unrelated edits.

**Create `.husky/checks/diff-guard.mjs`:**

```js
import { execFileSync } from 'node:child_process';

const RULES = [
  {
    id: 'debugger',
    message: 'debugger statement',
    regex: /\bdebugger\b/,
    extensions: /\.(js|jsx|ts|tsx|mjs|cjs)$/,
  },
  {
    id: 'test-only',
    message: 'focused test (.only)',
    regex: /\b(describe|it|test|context)\.only\s*\(/,
    extensions: /\.(js|jsx|ts|tsx|mjs|cjs)$/,
  },
  {
    id: 'console-log',
    message: 'console.log (use logger or // hook-ignore: console)',
    regex: /\bconsole\.log\s*\(/,
    ignoreTag: 'hook-ignore: console',
    extensions: /\.(js|jsx|ts|tsx|mjs|cjs)$/,
  },
  {
    id: 'ts-suppress',
    message: '@ts-ignore or @ts-nocheck (use @ts-expect-error or // hook-ignore: ts-suppress)',
    regex: /@ts-(ignore|nocheck)\b/,
    ignoreTag: 'hook-ignore: ts-suppress',
    extensions: /\.(ts|tsx)$/,
  },
];

const diff = execFileSync(
  'git',
  ['diff', '--cached', '-U0', '--diff-filter=ACM', '--no-color'],
  { encoding: 'utf8', maxBuffer: 10 * 1024 * 1024 }
);

let currentFile = '';
let currentLine = 0;
const violations = [];

for (const line of diff.split('\n')) {
  if (line.startsWith('+++ b/')) {
    currentFile = line.slice(6);
    continue;
  }
  if (line.startsWith('@@ ')) {
    const match = /\+(\d+)/.exec(line);
    currentLine = match ? Number(match[1]) : 0;
    continue;
  }
  if (!line.startsWith('+') || line.startsWith('+++')) continue;

  const content = line.slice(1);
  for (const rule of RULES) {
    if (!rule.extensions.test(currentFile)) continue;
    if (rule.ignoreTag && content.includes(rule.ignoreTag)) continue;
    if (rule.regex.test(content)) {
      violations.push(`${currentFile}:${currentLine} -> ${rule.message}`);
    }
  }
  currentLine += 1;
}

if (violations.length > 0) {
  console.error('\n[diff-guard] Commit blocked on added lines:');
  for (const v of violations) console.error(`  - ${v}`);
  console.error('');
  process.exit(1);
}
```

**Scenario:** `src/cart.test.ts` already has an old `console.log` on line 4 (untouched). Developer adds `it.only` on line 22 and a `console.log` in `src/cli.ts` (intentional CLI output).

```ts
// src/cart.test.ts (line 22)
it.only('calculates discount', () => { /* ... */ });

// src/cli.ts (line 8)
console.log('Build succeeded');
```

**Execution & Output:**

```bash
git add src/cart.test.ts src/cli.ts
git commit -m "test: fix discount calculation"
```

```text
[diff-guard] Commit blocked on added lines:
  - src/cart.test.ts:22 -> focused test (.only)
  - src/cli.ts:8 -> console.log (use logger or // hook-ignore: console)
```

Notice line 4 of `src/cart.test.ts` was ignored because it was not part of the staged diff.

**Resolution:** Change `it.only` to `it`, opt out the intentional CLI output, and commit:

```ts
// src/cli.ts (line 8)
console.log('Build succeeded'); // hook-ignore: console
```

```bash
git add src/cart.test.ts src/cli.ts
git commit -m "test: fix discount calculation"
# Exit 0
```

---

### Example 4: Lockfile Sync & Large File Guard

**Goal:** Prevent committing oversized build artifacts/binaries (>1 MB) and catch `package.json` dependency edits made without updating the corresponding lockfile.

**Create `.husky/checks/hygiene-guard.mjs`:**

```js
import { execFileSync } from 'node:child_process';
import { existsSync, statSync } from 'node:fs';

const MAX_FILE_BYTES = 1024 * 1024; // 1 MB
const LOCKFILES = ['package-lock.json', 'pnpm-lock.yaml', 'yarn.lock', 'bun.lockb'];

const staged = execFileSync(
  'git',
  ['diff', '--cached', '--name-only', '--diff-filter=ACM', '-z'],
  { encoding: 'utf8' }
)
  .split('\0')
  .filter(Boolean);

const errors = [];

// 1. Large file check (ignores lockfiles)
for (const file of staged) {
  if (LOCKFILES.includes(file)) continue;
  if (!existsSync(file)) continue;
  const size = statSync(file).size;
  if (size > MAX_FILE_BYTES) {
    const mb = (size / (1024 * 1024)).toFixed(2);
    errors.push(`File exceeds 1MB limit (${mb}MB): ${file}`);
  }
}

// 2. Lockfile sync check when dependencies change in package.json
if (staged.includes('package.json')) {
  const pkgDiff = execFileSync(
    'git',
    ['diff', '--cached', '-U0', '--', 'package.json'],
    { encoding: 'utf8' }
  );

  const depFieldsChanged = /"((dev|peer|optional)?[Dd]ependencies|overrides|resolutions)"/.test(
    pkgDiff
  );
  const existingLockfile = LOCKFILES.find((lf) => existsSync(lf));
  const lockfileStaged = LOCKFILES.some((lf) => staged.includes(lf));

  if (depFieldsChanged && existingLockfile && !lockfileStaged) {
    errors.push(
      `package.json dependencies changed, but ${existingLockfile} is not staged.`
    );
  }
}

if (errors.length > 0) {
  console.error('\n[hygiene-guard] Commit blocked:');
  for (const err of errors) console.error(`  - ${err}`);
  console.error('');
  process.exit(1);
}
```

**Scenario:** Developer manually bumps `"zod": "^3.23.0"` in `package.json` without running install, and accidentally stages `dist/bundle.js` (1.8 MB).

**Execution & Output:**

```bash
git add package.json dist/bundle.js
git commit -m "chore: bump zod"
```

```text
[hygiene-guard] Commit blocked:
  - File exceeds 1MB limit (1.80MB): dist/bundle.js
  - package.json dependencies changed, but pnpm-lock.yaml is not staged.
```

**Resolution:**

```bash
git reset HEAD dist/bundle.js
echo "dist/" >> .gitignore
pnpm install
git add .gitignore package.json pnpm-lock.yaml
git commit -m "chore: bump zod"
# Exit 0
```

---

## Troubleshooting & Reference

| Symptom | Root Cause | Fix |
| :--- | :--- | :--- |
| `tsc` ignores `tsconfig.json` options | `lint-staged` passed file args to `tsc` | Wrap command as `() => 'tsc --noEmit'` in `.lintstagedrc.mjs` |
| Hook skipped silently on Windows/macOS | Missing executable bit on `.husky/pre-commit` | Run `chmod +x .husky/pre-commit` and commit the mode change (`git update-index --chmod=+x .husky/pre-commit`) |
| `npx husky` fails in CI Docker builds | `.git` directory excluded or `devDependencies` omitted | Use `"prepare": "husky \|\| true"` or skip `prepare` in production builds (`npm ci --omit=dev --ignore-scripts`) |
| `lint-staged` reverts manual edits | Unstaged changes conflicted with auto-fix | Stage complete file hunks before committing, or set `lint-staged --no-stash` (not recommended) |
| Monorepo root `tsc` too slow on commit | Full-repo typecheck on every small edit | Scope `lint-staged` per workspace package using package-level `tsc -b <pkg>/tsconfig.json` |
| Binary diff crashes string matching | Binary file committed under a code extension | Ensure `secrets-guard.mjs` / `diff-guard.mjs` keep `maxBuffer` set or filter binary files via `--diff-filter=ACM` and extension allowlists |
