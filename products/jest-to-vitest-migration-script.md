# Jest-to-Vitest Test Migration & Audit Script (.mjs)

## Zero-dependency Node.js CLI with --dry-run, --write, and target glob flags

Save the four sequential code blocks below into `jest-to-vitest.mjs` (`chmod +x jest-to-vitest.mjs`). Requires Node.js `>=18.11.0` (`node:util` `parseArgs`, `node:fs/promises`, `node:path`).

| Flag | Alias | Default | Behavior |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `-d` | `true` (unless `--write`) | Prints colored unified diffs and audit flags without touching disk |
| `--write` | `-w` | `false` | Writes transformed files in place (overridden if `--dry-run` is also passed) |
| `--target` | `-t` | `**/*.{test,spec}.{js,jsx,ts,tsx,mjs,cjs}` | Repeatable glob pattern(s); positional args are also treated as target globs |
| `--ignore` | `-i` | `node_modules,.git,dist,build,coverage` | Comma-separated or repeatable directory/glob exclusions |
| `--report` | `-r` | *(none)* | Writes a Markdown migration & manual-review report to the given path |
| `--no-color` | — | `false` | Disables ANSI escape sequences in terminal output |
| `--help` | `-h` | `false` | Prints usage and exits `0` |

```js
#!/usr/bin/env node
// [1/4] CLI, Argument Parsing, and Zero-Dependency Glob Discovery
import fs from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';
import { parseArgs } from 'node:util';

const DEFAULT_TARGETS = ['**/*.{test,spec}.{js,jsx,ts,tsx,mjs,cjs}'];
const DEFAULT_IGNORES = new Set(['node_modules', '.git', 'dist', 'build', 'coverage', '.next', '.nuxt']);

function printHelp() {
  process.stdout.write(`Usage: jest-to-vitest [options] [target-globs...]

Options:
  -d, --dry-run          Preview diffs and audits without writing files (default)
  -w, --write            Apply codemod transforms to matching files
  -t, --target <glob>    Target glob pattern (repeatable)
  -i, --ignore <name>    Directory or glob to ignore (repeatable or comma-separated)
  -r, --report <file>    Write Markdown migration summary report to <file>
      --no-color         Disable ANSI color output
  -h, --help             Show this help message
`);
}

function parseCli(argv) {
  const { values, positionals } = parseArgs({
    args: argv,
    allowPositionals: true,
    options: {
      'dry-run': { type: 'boolean', short: 'd', default: false },
      write: { type: 'boolean', short: 'w', default: false },
      target: { type: 'string', short: 't', multiple: true, default: [] },
      ignore: { type: 'string', short: 'i', multiple: true, default: [] },
      report: { type: 'string', short: 'r' },
      'no-color': { type: 'boolean', default: false },
      help: { type: 'boolean', short: 'h', default: false },
    },
  });

  if (values.help) {
    printHelp();
    process.exit(0);
  }

  const writeMode = Boolean(values.write && !values['dry-run']);
  const targets = [...values.target, ...positionals];
  const ignores = new Set(DEFAULT_IGNORES);
  for (const entry of values.ignore) {
    for (const part of entry.split(',')) {
      const trimmed = part.trim();
      if (trimmed) ignores.add(trimmed);
    }
  }

  return {
    dryRun: !writeMode,
    write: writeMode,
    targets: targets.length > 0 ? targets : DEFAULT_TARGETS,
    ignores,
    reportPath: values.report || null,
    useColor: !values['no-color'] && Boolean(process.stdout.isTTY),
  };
}

function expandBraces(pattern) {
  const match = /\{([^{}]+)\}/.exec(pattern);
  if (!match) return [pattern];
  const prefix = pattern.slice(0, match.index);
  const suffix = pattern.slice(match.index + match[0].length);
  return match[1]
    .split(',')
    .flatMap((alt) => expandBraces(`${prefix}${alt}${suffix}`));
}

function globToRegExp(glob) {
  const normalized = glob.replace(/\\/g, '/').replace(/^\.\//, '');
  let regex = '^';
  for (let i = 0; i < normalized.length; i++) {
    const ch = normalized[i];
    if (ch === '*') {
      if (normalized[i + 1] === '*') {
        if (normalized[i + 2] === '/') {
          regex += '(?:.+/)?';
          i += 2;
        } else {
          regex += '.*';
          i += 1;
        }
      } else {
        regex += '[^/]*';
      }
    } else if (ch === '?') {
      regex += '[^/]';
    } else if ('\\^$.|+()[]{}'.includes(ch)) {
      regex += '\\' + ch;
    } else {
      regex += ch;
    }
  }
  return new RegExp(`${regex}$`);
}

function compileGlobs(globs) {
  return globs.flatMap(expandBraces).map(globToRegExp);
}

async function discoverFiles(rootDir, targetGlobs, ignores) {
  const matchers = compileGlobs(targetGlobs);
  const ignoreMatchers = compileGlobs([...ignores].filter((g) => /[*?/]/.test(g)));
  const results = [];

  async function walk(currentDir) {
    const entries = await fs.readdir(currentDir, { withFileTypes: true });
    for (const entry of entries) {
      const fullPath = path.join(currentDir, entry.name);
      const relPath = path.relative(rootDir, fullPath).replace(/\\/g, '/');

      if (ignores.has(entry.name) || ignoreMatchers.some((re) => re.test(relPath))) {
        continue;
      }
      if (entry.isDirectory()) {
        await walk(fullPath);
      } else if (entry.isFile() && matchers.some((re) => re.test(relPath))) {
        results.push({ fullPath, relPath });
      }
    }
  }

  await walk(rootDir);
  results.sort((a, b) => a.relPath.localeCompare(b.relPath));
  return results;
}
```

## Automated codemod transforms for jest.fn, jest.spyOn, jest.mock, timers, and global imports

The codemod engine isolates string literals, comments, template raw segments, and regex literals using private-use placeholder tokens (`\uE000id\uE001`) before running deterministic transforms, preventing false-positive edits inside test descriptions, snapshots, and comments.

| Jest API / Pattern | Vitest Codemod Output | Notes |
| :--- | :--- | :--- |
| `jest.fn`, `jest.spyOn` | `vi.fn`, `vi.spyOn` | Preserves generic type args and mock implementations |
| `jest.mock`, `doMock`, `unmock`, `dontMock` | `vi.mock`, `vi.doMock`, `vi.unmock`, `vi.doUnmock` | Retains factory closures; audited separately for hoisting |
| `jest.{clear,reset,restore}AllMocks`, `resetModules` | `vi.{clear,reset,restore}AllMocks`, `vi.resetModules` | Direct 1:1 API mapping |
| `jest.mocked`, `jest.isMockFunction` | `vi.mocked`, `vi.isMockFunction` | Preserves generics |
| `jest.requireActual`, `jest.requireMock` | `vi.importActual`, `vi.importMock` | Audited if missing `await` |
| `jest.useFakeTimers`, `useRealTimers`, `advanceTimers*`, `runAllTimers*`, `runOnlyPendingTimers*`, `setSystemTime`, `getRealSystemTime`, `getTimerCount`, `clearAllTimers` | `vi.<sameTimerMethod>` | Covers sync and `*Async` timer APIs |
| `jest.Mock`, `SpyInstance`, `MockInstance`, `Mocked*` | `Mock`, `MockInstance`, `Mocked*` | Imported with `type` specifier on `.ts`/`.tsx`/`.mts`/`.cts` |
| `import { ... } from '@jest/globals'` | `import { ... } from 'vitest'` | Maps `jest` -> `vi`; merges or injects missing used Vitest globals |

```js
// [2/4] Lexical Masker and Automated Codemod Transforms
const VITEST_GLOBALS = [
  'vi', 'describe', 'it', 'test', 'expect',
  'beforeEach', 'afterEach', 'beforeAll', 'afterAll',
];
const VITEST_TYPES = [
  'Mock', 'MockInstance', 'Mocked', 'MockedFunction', 'MockedClass', 'MockedObject',
];

function maskSource(source) {
  const tokens = [];
  let out = '';
  let i = 0;
  let lastNonWs = '';
  const regexPrev = new Set(['', '=', '(', ',', ':', ';', '!', '?', '&', '|', '~', '^', '+', '-', '*', '%', '<', '>', '{', '[']);
  const templateStack = [];

  const pushMask = (raw) => {
    const id = tokens.length;
    tokens.push(raw);
    return `\uE000${id}\uE001`;
  };

  while (i < source.length) {
    const ch = source[i];
    const next = source[i + 1];

    if (ch === '/' && next === '/') {
      const end = source.indexOf('\n', i);
      const sliceEnd = end === -1 ? source.length : end;
      out += pushMask(source.slice(i, sliceEnd));
      i = sliceEnd;
      continue;
    }

    if (ch === '/' && next === '*') {
      const end = source.indexOf('*/', i + 2);
      const sliceEnd = end === -1 ? source.length : end + 2;
      out += pushMask(source.slice(i, sliceEnd));
      i = sliceEnd;
      continue;
    }

    if (ch === '"' || ch === "'") {
      const quote = ch;
      let j = i + 1;
      while (j < source.length) {
        if (source[j] === '\\') { j += 2; continue; }
        if (source[j] === quote) { j++; break; }
        j++;
      }
      out += pushMask(source.slice(i, j));
      lastNonWs = quote;
      i = j;
      continue;
    }

    if (ch === '`') {
      let j = i + 1;
      let raw = '`';
      while (j < source.length) {
        if (source[j] === '\\') { raw += source.slice(j, j + 2); j += 2; continue; }
        if (source[j] === '$' && source[j +
