# Node.js CommonJS-to-ESM Migration Scanner & Codemod Script (.mjs)

## CLI Entry Point & Dry-Run / Write Mode Flags

Save the five code blocks in this document sequentially into `cjs-to-esm.mjs` (`chmod +x cjs-to-esm.mjs`) and execute on Node.js `>=18.19.0` (zero third-party dependencies).

| Flag | Type | Default | Behavior |
| :--- | :--- | :--- | :--- |
| `--root <dir>` | `string` | `.` | Target repository root to scan |
| `--dry-run` | `boolean` | `true` | Analyze and emit diff previews/reports without mutating repo files |
| `--write` | `boolean` | `false` | Apply safe mechanical codemods to source files (`--dry-run` disabled) |
| `--codemod-pkg` | `boolean` | `false` | With `--write`, patch `package.json` (`"type": "module"`, `engines.node`) |
| `--ext <csv>` | `string` | `.js,.jsx,.mjs,.cjs,.ts,.tsx,.mts,.cts` | File extensions included in repo scan |
| `--ignore <csv>` | `string` | `node_modules,.git,dist,build,coverage,.next` | Directory names pruned during walk |
| `--report-json <path>` | `string` | `esm-migration-report.json` | Output path for machine-readable migration report |
| `--report-md <path>` | `string` | `ESM_MIGRATION_REPORT.md` | Output path for Markdown migration report |
| `--no-reports` | `boolean` | `false` | Suppress writing JSON/Markdown report files to disk |
| `--strict-exit` | `boolean` | `false` | Exit with code `2` if any `blocker` findings remain |
| `--help`, `-h` | `boolean` | `false` | Print usage and exit `0` |

```js
#!/usr/bin/env node
import fs from 'node:fs/promises';
import path from 'node:path';
import { parseArgs } from 'node:util';

const DEFAULT_EXTENSIONS = new Set([
  '.js', '.jsx', '.mjs', '.cjs', '.ts', '.tsx', '.mts', '.cts',
]);

const DEFAULT_IGNORES = new Set([
  'node_modules', '.git', 'dist', 'build', 'coverage', '.next', '.turbo', '.cache',
]);

function printHelp() {
  process.stdout.write(`Usage: node cjs-to-esm.mjs [options]

Options:
  --root <dir>           Repository root (default: ".")
  --dry-run              Preview transforms without modifying source files (default: true)
  --write                Write safe codemod transforms to disk
  --codemod-pkg          Update package.json ("type": "module", engines) when --write is set
  --ext <csv>            Comma-separated extensions to scan
  --ignore <csv>         Comma-separated directory names to skip
  --report-json <path>   JSON report output path (default: "esm-migration-report.json")
  --report-md <path>     Markdown report output path (default: "ESM_MIGRATION_REPORT.md")
  --no-reports           Do not write report files
  --strict-exit          Exit with code 2 when blocker findings exist
  -h, --help             Show this help message
`);
}

function parseCliArgs(argv) {
  const { values } = parseArgs({
    args: argv,
    options: {
      root: { type: 'string', default: '.' },
      'dry-run': { type: 'boolean', default: false },
      write: { type: 'boolean', default: false },
      'codemod-pkg': { type: 'boolean', default: false },
      ext: { type: 'string' },
      ignore: { type: 'string' },
      'report-json': { type: 'string', default: 'esm-migration-report.json' },
      'report-md': { type: 'string', default: 'ESM_MIGRATION_REPORT.md' },
      'no-reports': { type: 'boolean', default: false },
      'strict-exit': { type: 'boolean', default: false },
      help: { type: 'boolean', short: 'h', default: false },
    },
    strict: true,
    allowPositionals: false,
  });

  if (values.help) {
    printHelp();
    process.exit(0);
  }
  if (values.write && values['dry-run']) {
    throw new Error('Flags --write and --dry-run are mutually exclusive.');
  }

  const writeMode = Boolean(values.write);
  return {
    rootDir: path.resolve(values.root),
    writeMode,
    dryRun: !writeMode,
    codemodPkg: writeMode && Boolean(values['codemod-pkg']),
    extensions: values.ext
      ? new Set(values.ext.split(',').map((e) => (e.startsWith('.') ? e.trim() : `.${e.trim()}`)))
      : DEFAULT_EXTENSIONS,
    ignoreDirs: values.ignore
      ? new Set(values.ignore.split(',').map((d) => d.trim()).filter(Boolean))
      : DEFAULT_IGNORES,
    reportJsonPath: values['no-reports'] ? null : path.resolve(values['report-json']),
    reportMdPath: values['no-reports'] ? null : path.resolve(values['report-md']),
    strictExit: Boolean(values['strict-exit']),
  };
}

async function main(config) {
  const startedAt = new Date().toISOString();
  const { sourceFiles, packageJsonFiles, tsconfigFiles } = await walkRepo(config);
  const pkgAudit = await auditPackages(packageJsonFiles, tsconfigFiles, config);

  const fileResults = [];
  for (const filePath of sourceFiles) {
    const scanResult = await scanFile(filePath, config);
    const importAnalysis = await detectExtensionlessAndJsonImports(scanResult, config);
    const codemodResult = applySafeCodemod(scanResult, importAnalysis, config);

    if (config.writeMode && codemodResult.changed) {
      await fs.writeFile(filePath, codemodResult.transformed, 'utf8');
    }

    fileResults.push({
      relPath: scanResult.relPath,
      ext: scanResult.ext,
      isExplicitCjs: scanResult.isExplicitCjs,
      findings: [...scanResult.findings, ...importAnalysis.importIssues],
      codemod: {
        changed: codemodResult.changed,
        appliedRules: codemodResult.appliedRules,
        skippedReasons: codemodResult.skippedReasons,
        diffPreview: codemodResult.diffPreview,
      },
    });
  }

  if (config.codemodPkg) {
    for (const patch of pkgAudit.pkgPatches) {
      await fs.writeFile(patch.filePath, `${JSON.stringify(patch.nextJson, null, 2)}\n`, 'utf8');
    }
  }

  const reportPayload = await generateReports(
    { startedAt, config, fileResults, pkgAudit },
    config,
  );

  const s = reportPayload.summary;
  process.stdout.write(
    `[cjs-to-esm] mode=${config.writeMode ? 'WRITE' : 'DRY-RUN'} files=${s.totalFiles} ` +
    `findings=${s.totalFindings} blockers=${s.blockerCount} modified=${s.filesModified}\n`,
  );

  if (config.strictExit && s.blockerCount > 0) {
    process.exitCode = 2;
  }
}
```

## Repo Scanner for require(), module.exports, __dirname & Dynamic Imports

The scanner runs a character-level lexical pass (`analyzeLexicalMasks`) that preserves byte offsets and `\n` positions so all regex detections map accurately to `line:col` and brace nesting depth without triggering inside comments, string literals, template literals, or regex literals.

* **CJS syntax detected**: static `require('...')`, dynamic/computed `require(expr)`, nested/conditional `require()` (brace depth `> 0`), TypeScript `import x = require('...')`, `require.resolve()`, `require.cache`, `require.main`, `module.exports = ...`, `exports.<id> = ...`, `__dirname`, `__filename`.
* **ESM / Boundary syntax detected**: dynamic `import(expr)` (distinguishing static literal vs runtime expression) and explicit CommonJS file boundaries (`.cjs`, `.cts`).

```js
async function walkRepo(config) {
  const sourceFiles = [];
  const packageJsonFiles = [];
  const tsconfigFiles = [];

  async function walk(dir) {
    const entries = await fs.readdir(dir, { withFileTypes: true });
    entries.sort((a, b) => a.name.localeCompare(b.name));

    for (const entry of entries) {
      const fullPath = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        if (!config.ignoreDirs.has(entry.name)) {
          await walk(fullPath);
        }
        continue;
      }
      if (!entry.isFile()) continue;

      if (entry.name === 'package.json') {
        packageJsonFiles.push(fullPath);
      } else if (entry.name === 'tsconfig.json' || /^tsconfig\..+\.json$/.test(entry.name)) {
        tsconfigFiles.push(fullPath);
      } else if (config.extensions.has(path.extname(entry.name))) {
        sourceFiles.push(fullPath);
      }
    }
  }

  await walk(config.rootDir);
  return { sourceFiles, packageJsonFiles, tsconfigFiles };
}

function analyzeLexicalMasks(source) {
  const len = source.length;
  const noComments = new Array(len);
  const maskedAll = new Array(len);
  const braceDepths = new Int32Array(len);
  const lineStarts = [0];

  let i = 0;
  let depth = 0;
  let prevSigChar = ';';

  const canStartRegex = (ch) => '(=[,:!&|?{};\n'.includes(ch);

  while (i < len) {
    const ch = source[i];
    const next = source[i + 1];
    braceDepths[i] = depth;

    if (ch === '\n') {
      lineStarts.push(i + 1);
      noComments[i] = '\n';
      maskedAll[i] = '\n';
      i++;
      continue;
    }

    // Line comment
    if (ch === '/' && next === '/') {
      while (i < len && source[i] !== '\n') {
        braceDepths[i] = depth;
        noComments[i] = ' ';
        maskedAll[i] = ' ';
        i++;
      }
      continue;
    }

    // Block comment
    if (ch === '/' && next === '*') {
      noComments[i] = ' ';
      maskedAll[i] = ' ';
      braceDepths[i] = depth;
      i++;
      noComments[i] = ' ';
      maskedAll[i] = ' ';
      braceDepths[i] = depth;
      i++;
      while (i < len && !(source[i] === '*' && source[i + 1] === '/')) {
        braceDepths[i] = depth;
        const c = source[i];
        if (c === '\n') lineStarts.push(i + 1);
        noComments[i] = c === '\n' ? '\n' : ' ';
        maskedAll[i] = c === '\n' ? '\n' : ' ';
        i++;
      }
      if (i < len) {
        braceDepths[i] = depth; noComments[i] = ' '; maskedAll[i] = ' '; i++;
      }
      if (i < len) {
        braceDepths[i] = depth; noComments[i] = ' '; maskedAll[i] = ' '; i++;
      }
      continue;
    }

    // Regex literal heuristic
    if (ch === '/' && canStartRegex(prevSigChar)) {
      noComments[i] = ch;
      maskedAll[i] = ' ';
      i++;
      let inClass = false;
      while (i < len && source[i] !== '\n') {
        braceDepths[i] = depth;
        const rc = source[i];
        noComments[i] = rc;
        maskedAll[i] = ' ';
        if (rc === '\\' && i + 1 < len) {
          i++;
          braceDepths[i] = depth;
          noComments[i] = source[i];
          maskedAll[i] = ' ';
          i++;
          continue;
        }
        if (rc === '[') inClass = true;
        else if (rc === ']') inClass = false;
        else if (rc === '/' && !inClass) {
          i++;
          break;
        }
        i++;
      }
      prevSigChar = ')';
      continue;
    }
