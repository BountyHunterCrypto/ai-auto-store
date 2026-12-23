# Express 4-to-5 Migration Scanner & Codemod Script (.mjs)

## CLI Usage, Flags & Safe Dry-Run Workflow

Save the six JavaScript blocks across this document sequentially as `express5-migrate.mjs` (Node.js ≥ 18, zero external dependencies).

```bash
# Dry-run audit (default: no files modified, prints report)
node express5-migrate.mjs ./src

# Emit JSON report for CI / PR annotations
node express5-migrate.mjs ./src --format json --out reports/express5-audit.json --fail-on error

# Emit Markdown report for migration PRs
node express5-migrate.mjs ./src --format md --out reports/express5-audit.md

# Preview unified diff-style patches before writing
node express5-migrate.mjs ./src --fix --dry-run

# Apply safe codemods in place (excludes risky route/req rewrites unless opted in)
node express5-migrate.mjs ./src --fix

# Apply safe codemods + unambiguous wildcard route rewrites + backup copies
node express5-migrate.mjs ./src --fix --fix-routes --backup
```

| Flag | Default | Effect |
| --- | --- | --- |
| `<paths...>` | `.` | Target files or directories to scan |
| `--ext <list>` | `.js,.mjs,.cjs,.ts,.mts,.cts` | Comma-separated file extensions |
| `--ignore <list>` | `node_modules,dist,build,.git,coverage,.next` | Comma-separated directory names to skip |
| `--format <type>` | `console` | Output format: `console`, `json`, `md` |
| `--out <file>` | stdout | Write report to file (creates parent dirs) |
| `--fix` | `false` | Apply safe deterministic codemods |
| `--fix-routes` | `false` | With `--fix`, rewrite unambiguous `*` / `/*` wildcards to `/{*splat}` / `/*splat` |
| `--dry-run` | `true` (forced unless `--fix`) | Compute edits and preview without mutating disk |
| `--backup` | `false` | Write `<file>.bak` before modifying with `--fix` |
| `--fail-on <level>` | `none` | Exit `1` if findings ≥ `error`, `warn`, `info`, or `none` |
| `--rules <list>` | all | Comma-separated rule categories: `methods,response,routes,middleware` |

**Safe Dry-Run Workflow:**
1. Run on a clean git branch (`git status --short` empty).
2. Execute `node express5-migrate.mjs ./src --format md --out audit.md` to baseline all findings.
3. Run `node express5-migrate.mjs ./src --fix --dry-run` and inspect every planned `before -> after` patch.
4. Apply `node express5-migrate.mjs ./src --fix`, run `git diff`, execute test suite, then manually resolve remaining `warn`/`error` findings.

```javascript
#!/usr/bin/env node
// express5-migrate.mjs (Part 1/6: CLI, File Walker, Lexer & Call Parser)
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const DEFAULT_EXTS = new Set(['.js', '.mjs', '.cjs', '.ts', '.mts', '.cts']);
const DEFAULT_IGNORE = new Set(['node_modules', 'dist', 'build', '.git', 'coverage', '.next', 'out']);
const ALL_CATEGORIES = new Set(['methods', 'response', 'routes', 'middleware']);
const SEV_RANK = { info: 1, warn: 2, error: 3 };

function parseCliArgs(argv) {
  const opts = {
    targets: [],
    exts: new Set(DEFAULT_EXTS),
    ignore: new Set(DEFAULT_IGNORE),
    format: 'console',
    out: null,
    fix: false,
    fixRoutes: false,
    dryRun: true,
    backup: false,
    failOn: 'none',
    rules: new Set(ALL_CATEGORIES),
  };
  let explicitDryRun = false;
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--ext') opts.exts = new Set(argv[++i].split(',').map((s) => s.trim().startsWith('.') ? s.trim() : `.${s.trim()}`));
    else if (arg === '--ignore') opts.ignore = new Set(argv[++i].split(',').map((s) => s.trim()).filter(Boolean));
    else if (arg === '--format') opts.format = argv[++i];
    else if (arg === '--out') opts.out = argv[++i];
    else if (arg === '--fix') opts.fix = true;
    else if (arg === '--fix-routes') opts.fixRoutes = true;
    else if (arg === '--dry-run') { opts.dryRun = true; explicitDryRun = true; }
    else if (arg === '--backup') opts.backup = true;
    else if (arg === '--fail-on') opts.failOn = argv[++i];
    else if (arg === '--rules') opts.rules = new Set(argv[++i].split(',').map((s) => s.trim()).filter(Boolean));
    else if (arg === '--help' || arg === '-h') {
      console.log('Usage: express5-migrate.mjs [paths...] [--ext .js,.ts] [--ignore dir] [--format console|json|md] [--out file] [--fix] [--fix-routes] [--dry-run] [--backup] [--fail-on error|warn|info|none] [--rules methods,response,routes,middleware]');
      process.exit(0);
    } else if (arg.startsWith('-')) {
      throw new Error(`Unknown flag: ${arg}`);
    } else {
      opts.targets.push(arg);
    }
  }
  if (!opts.targets.length) opts.targets.push('.');
  if (opts.fix && !explicitDryRun) opts.dryRun = false;
  if (!['console', 'json', 'md'].includes(opts.format)) throw new Error(`Invalid --format: ${opts.format}`);
  if (!['none', 'info', 'warn', 'error'].includes(opts.failOn)) throw new Error(`Invalid --fail-on: ${opts.failOn}`);
  return opts;
}

function walkFiles(targets, exts, ignore) {
  const results = [];
  const visit = (p) => {
    const abs = path.resolve(p);
    if (!fs.existsSync(abs)) return;
    const stat = fs.statSync(abs);
    if (stat.isFile()) {
      if (exts.has(path.extname(abs))) results.push(abs);
      return;
    }
    if (!stat.isDirectory()) return;
    for (const entry of fs.readdirSync(abs, { withFileTypes: true })) {
      if (entry.isDirectory()) {
        if (!ignore.has(entry.name)) visit(path.join(abs, entry.name));
      } else if (entry.isFile() && exts.has(path.extname(entry.name))) {
        results.push(path.join(abs, entry.name));
      }
    }
  };
  targets.forEach(visit);
  return results.sort();
}

function computeLineStarts(src) {
  const starts = [0];
  for (let i = 0; i < src.length; i++) if (src.charCodeAt(i) === 10) starts.push(i + 1);
  return starts;
}

function offsetToLineCol(lineStarts, offset) {
  let lo = 0, hi = lineStarts.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (lineStarts[mid] <= offset) lo = mid + 1;
    else hi = mid - 1;
  }
  return { line: hi + 1, col: offset - lineStarts[hi] + 1 };
}

// Produces a same-length code mask (comments & string interiors replaced with spaces)
// and collects exact string literal spans for route/argument inspection.
function lexSource(src) {
  const len = src.length;
  const code = src.split('');
  const strings = [];
  const blank = (from, to) => {
    for (let k = from; k < to; k++) if (code[k] !== '\n') code[k] = ' ';
  };
  let i = 0;
  while (i < len) {
    const c = src[i];
    const n = src[i + 1];
    if (c === '/' && n === '/') {
      const start = i;
      i += 2;
      while (i < len && src[i] !== '\n') i++;
      blank(start, i);
    } else if (c === '/' && n === '*') {
      const start = i;
      i += 2;
      while (i < len && !(src[i] === '*' && src[i + 1] === '/')) i++;
      i = Math.min(len, i + 2);
      blank(start, i);
    } else if (c === "'" || c === '"') {
      const quote = c;
      const start = i++;
      while (i < len) {
        if (src[i] === '\\') { i += 2; continue; }
        if (src[i] === quote) { i++; break; }
        i++;
      }
      strings.push({ quote, start, end: i, raw: src.slice(start, i), value: src.slice(start + 1, i - 1), dynamic: false });
      blank(start + 1, Math.max(start + 1, i - 1));
    } else if (c === '`') {
      const start = i++;
      let hasExpr = false;
      while (i < len) {
        if (src[i] === '\\') { i += 2; continue; }
        if (src[i] === '$' && src[i + 1] === '{') {
          hasExpr = true;
          i += 2;
          let depth = 1;
          while (i < len && depth > 0) {
            if (src[i] === '{') depth++;
            else if (src[i] === '}') depth--;
            i++;
          }
          continue;
        }
        if (src[i] === '`') { i++; break; }
        i++;
      }
      strings.push({ quote: '`', start, end: i, raw: src.slice(start, i), value: src.slice(start + 1, i - 1), dynamic: hasExpr });
      blank(start + 1, Math.max(start + 1, i - 1));
    } else {
      i++;
    }
  }
  return { masked: code.join(''), strings };
}

function findMatchingParen(masked, openIdx) {
  let depth = 0;
  for (let i = openIdx; i < masked.length; i++) {
    const c = masked[i];
    if (c === '(') depth++;
    else if (c === ')') {
      depth--;
      if (depth === 0) return i;
    }
  }
  return -1;
}

function splitTopLevelArgs(src, masked, openIdx, closeIdx) {
  const args = [];
  let depthParen = 0, depthBrace = 0, depthBracket = 0;
  let argStart = openIdx + 1;
  for (let i = openIdx + 1; i < closeIdx; i++) {
    const c = masked[i];
    if (c === '(') depthParen++;
    else if (c === ')') depthParen--;
    else if (c === '{') depthBrace++;
    else if (c === '}') depthBrace--;
    else if (c === '[') depthBracket++;
    else if (c === ']') depthBracket--;
    else if (c === ',' && depthParen === 0 && depthBrace === 0 && depthBracket === 0) {
      const raw = src.slice(argStart, i);
      args.push({ start: argStart, end: i, text: raw.trim() });
      argStart = i + 1;
    }
  }
  const tail = src.slice(argStart, closeIdx);
  if (tail.trim().length > 0 || args.length > 0) {
    args.push({ start: argStart, end: closeIdx, text: tail.trim() });
  }
  return args;
}

function addFinding(ctx, f) {
  const pos = offsetToLineCol(ctx.lineStarts, f.start);
  ctx.findings.push({
    file: ctx.relFile,
    line: pos.line,
    col: pos.col,
    ruleId: f.ruleId,
    category: f.category,
    severity: f.severity,
    message: f.message,
    fixable: Boolean(f.edit),
    suggestion: f.suggestion || null,
    before: f.before ?? ctx.src.slice(f.start, f.end).replace(/\s+/g, ' ').slice(0, 140),
    after: f.edit ? f.edit.replacement.replace(/\s+/g, ' ').slice(0, 140) : null,
  });
  if (f.edit) ctx.edits.push({ ...f.edit, ruleId: f.ruleId, relFile: ctx.relFile, line: pos.line });
}

function findCalls(ctx, re) {
  const calls = [];
  re.lastIndex = 0;
  let m;
  while ((m = re.exec(ctx.masked)) !== null) {
    const openIdx = m.index + m[0].length - 1;
    const closeIdx = findMatchingParen(ctx.masked, openIdx);
    if (closeIdx === -1) continue;
    calls.push({
      match: m,
      start: m.index,
      openIdx,
      closeIdx,
      end: closeIdx + 1,
      args: splitTopLevelArgs(ctx.src, ctx.masked, openIdx, closeIdx),
    });
  }
  return calls;
}

function unquoteLiteral(argText) {
  const t = argText.trim();
  if ((t.startsWith("'") && t.endsWith("'")) || (t.startsWith('"') && t.endsWith('"'))) {
    return t.slice(1, -1);
  }
  return null;
}
```

## Removed & Changed Methods Scanner (app.del, res.sendfile, req.param, res.redirect('back'))

| Rule ID | Pattern | Express 5 Status | Safe Codemod |
| --- | --- | --- | --- |
| `E5-M001` | `app.del(...)` / `router.del(...)` | Removed | Rewrite `.del(` → `.delete(` |
| `E5-M002` | `res.sendfile(...)` | Removed (lowercase) | Rewrite `.sendfile(` → `.sendFile(` + warn if relative path lacks `{ root }` |
| `E5-M003` | `req.param(name)` | Removed | Flag `error` (manual pick: `req.params[k]`, `req.body?.[k]`, `req.query[k]`) |
| `E5-M004` | `res.redirect('back')` / `res.redirect(status, 'back')` | Removed magic string | Rewrite `'back'` → `req.get('Referrer') \|\| '/'` |
| `E5-M005` | `res.location('back')` | Removed magic string | Rewrite `'back'` → `req.get('Referrer') \|\| '/'` |
| `E5-M006` | `res.redirect(url, status)` | Reversed arg order removed | Rewrite to `res.redirect(status, url)` |
| `E5-M007` | `app.param(fn)` (1-arg signature) | Removed | Flag `error` |
| `E5-M008` | `req.acceptsCharset/Encoding/Language` | Renamed (plural) | Rewrite to `acceptsCharsets` / `Encodings` / `Languages` |
| `E5-M009` | `res.clearCookie(name, { maxAge \| expires })` | Options ignored in Express 5 | Flag `warn` |

```javascript
// express5-migrate.mjs (Part 2/6: Removed & Changed Methods Scanner)
const HTTP_STATUS_LIT = /^[1-5]\d{2}$/;

function scanAndTransformMethods(ctx) {
  // E5-M001: app.del(...) -> app.delete(...)
  for (const c of findCalls(ctx, /\b([A-Za-z_$][\w$]*)\s*\.\s*del\s*\(/g)) {
    const obj = c.match[1];
    if (!/(app|router|server|api|v\d+|express)/i.test(obj)) continue;
    const dotDelStart = c.start;
    const editEnd = c.openIdx + 1;
    const replacement = `${obj}.delete(`;
    addFinding(ctx, {
      ruleId: 'E5-M001', category: 'methods', severity: 'error',
      start: dotDelStart, end: editEnd,
      message: `${obj}.del() was removed in Express 5; use ${obj}.delete().`,
      suggestion: `${obj}.delete(...)`,
      edit: { start: dotDelStart, end: editEnd, replacement },
    });
  }

  // E5-M002: res.sendfile(...) -> res.sendFile(...)
  for (const c of findCalls(ctx, /\b([A-Za-z_$]*res[A-Za-z_$]*)\s*\.\s*sendfile\s*\(/gi)) {
    const obj = c.match[1];
    const hasRootOpt = c.args.length >= 2 && /\broot\s*:/.test(c.args[1].text);
    const firstLit = c.args[0] ? unquoteLiteral(c.args[0].text) : null;
    const looksRelative = firstLit !== null && !firstLit.startsWith('/') && !/^[A-Za-z]:\\/.test(firstLit);
    const suffix = looksRelative && !hasRootOpt
      ? ' Note: res.sendFile() requires an absolute path or { root } option.'
      : '';
    addFinding(ctx, {
      ruleId: 'E5-M002', category: 'methods', severity: 'error',
      start: c.start, end: c.openIdx + 1,
      message: `${obj}.sendfile() (lowercase) was removed in Express 5; use ${obj}.sendFile().${suffix}`,
      suggestion: `${obj}.sendFile(...)`,
      edit: { start: c.start, end: c.openIdx + 1, replacement: `${obj}.sendFile(` },
    });
  }

  // E5-M003: req.param(...)
  for (const c of findCalls(ctx, /\b([A-Za-z_$]*req[
