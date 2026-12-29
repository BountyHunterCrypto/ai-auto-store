# Python requests-to-httpx AST Migration & Audit Script (.py)

## CLI Interface & Safety Modes (--dry-run, --apply, --backup, --format text|json|markdown, CI Exit Codes)

| Flag | Default | Behavior |
|---|---|---|
| `paths` | `.` | One or more `.py` files or directories (recursive scan) |
| `--dry-run` | `True` | Audit + plan safe edits in memory; never modifies disk; mutually exclusive with `--apply` |
| `--apply` | `False` | Applies non-overlapping safe AST-span edits, re-parses via `ast.parse()`, writes UTF-8 in place |
| `--backup` | `False` | With `--apply`, copies original file to `<file><backup-suffix>` (or `--backup-dir`) before writing |
| `--backup-suffix` | `.bak` | Backup extension when `--backup` is set without `--backup-dir` |
| `--backup-dir` | `None` | Root directory mirroring relative paths of backed-up files |
| `--format` | `text` | Output format: `text`, `json`, or `markdown` |
| `--diff` | `False` | Include unified diff of safe codemod edits in `text`/`markdown` output (and `diff` field in `json`) |
| `--exclude` | `.git,.venv,venv,__pycache__,node_modules,build,dist,.tox,.mypy_cache` | Comma-separated directory/path names to skip |
| `--fail-on` | `high` | Threshold for audit failure exit code: `none`, `critical`, `high`, `medium`, `low`, `any` |
| `--check` | `False` | In `--dry-run`, exit `1` if unapplied safe edits remain |
| `--async-report` | `False` | Include detailed per-module `AsyncClient` readiness checklists |

| Exit Code | Meaning |
|---|---|
| `0` | Clean (no blocking findings at/above threshold; in `--check`, no pending safe edits) |
| `1` | Findings at/above `--fail-on` (`low`/`medium`/`high`) or pending safe edits with `--check` |
| `2` | `CRITICAL` blocker(s) found (e.g., blocking HTTP call in `async def`, `AuthBase`, `HTTPAdapter`, `proxies=`) |
| `3` | Syntax error parsing source file or post-transform `ast.parse()` verification failure (file left untouched) |
| `4` | CLI argument or file I/O error |

```python
# PART 1/7 — requests_to_httpx_migrator.py (Python 3.9+ stdlib only)
from __future__ import annotations

import argparse
import ast
import difflib
import json
import os
import shutil
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_CRITICAL = 2
EXIT_SYNTAX_ERROR = 3
EXIT_IO_ERROR = 4

SEVERITY_ORDER: Dict[str, int] = {
    "INFO": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}

DEFAULT_EXCLUDES: Tuple[str, ...] = (
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "build",
    "dist",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
)


@dataclass(frozen=True)
class TextEdit:
    start: int
    end: int
    replacement: str
    rule_id: str
    description: str
    line: int


@dataclass
class Finding:
    file: str
    line: int
    col: int
    rule_id: str
    category: str
    severity: str  # INFO | LOW | MEDIUM | HIGH | CRITICAL
    message: str
    suggestion: str = ""
    auto_fixed: bool = False


@dataclass
class ModuleReport:
    file: str
    uses_requests: bool = False
    parse_error: Optional[str] = None
    verify_error: Optional[str] = None
    edits_planned: int = 0
    edits_applied: int = 0
    edits_skipped: int = 0
    wrote_file: bool = False
    backup_path: Optional[str] = None
    diff: str = ""
    findings: List[Finding] = field(default_factory=list)
    async_readiness: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RunSummary:
    mode: str
    timestamp: str
    files_scanned: int
    files_with_requests: int
    files_modified: int
    total_edits_planned: int
    total_edits_applied: int
    total_edits_skipped: int
    severity_counts: Dict[str, int]
    exit_code: int
    reports: List[ModuleReport]


class EditBuffer:
    """UTF-8 byte-offset span editor preserving formatting, quotes, and comments."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.raw = source.encode("utf-8")
        self.line_starts: List[int] = [0]
        idx = 0
        raw_len = len(self.raw)
        while idx < raw_len:
            nl = self.raw.find(b"\n", idx)
            if nl == -1:
                break
            self.line_starts.append(nl + 1)
            idx = nl + 1
        self._edits: List[TextEdit] = []

    def offset_of(self, lineno: int, col_offset: int) -> Optional[int]:
        if lineno < 1 or lineno > len(self.line_starts):
            return None
        pos = self.line_starts[lineno - 1] + col_offset
        if pos < 0 or pos > len(self.raw):
            return None
        return pos

    def node_span(self, node: ast.AST) -> Optional[Tuple[int, int]]:
        lineno = getattr(node, "lineno", None)
        col = getattr(node, "col_offset", None)
        end_lineno = getattr(node, "end_lineno", None)
        end_col = getattr(node, "end_col_offset", None)
        if None in (lineno, col, end_lineno, end_col):
            return None
        start = self.offset_of(int(lineno), int(col))
        end = self.offset_of(int(end_lineno), int(end_col))
        if start is None or end is None or start > end:
            return None
        return (start, end)

    def raw_slice(self, start: int, end: int) -> str:
        return self.raw[start:end].decode("utf-8")

    def add(self, start: int, end: int, replacement: str, rule_id: str, description: str, line: int) -> None:
        if 0 <= start <= end <= len(self.raw):
            self._edits.append(
                TextEdit(
                    start=start,
                    end=end,
                    replacement=replacement,
                    rule_id=rule_id,
                    description=description,
                    line=line,
                )
            )

    def add_node(self, node: ast.AST, replacement: str, rule_id: str, description: str) -> bool:
        span = self.node_span(node)
        if span is None:
            return False
        self.add(span[0], span[1], replacement, rule_id, description, int(getattr(node, "lineno", 1)))
        return True

    def apply(self) -> Tuple[str, List[TextEdit], List[TextEdit]]:
        if not self._edits:
            return self.source, [], []
        # Deduplicate exact edits.
        unique: List[TextEdit] = []
        seen: Set[Tuple[int, int, str]] = set()
        for ed in self._edits:
            key = (ed.start, ed.end, ed.replacement)
            if key not in seen:
                seen.add(key)
                unique.append(ed)
        # Prefer outer/larger spans first; skip any strictly overlapping edit.
        unique.sort(key=lambda e: (e.start, -(e.end - e.start), e.rule_id))
        chosen: List[TextEdit] = []
        skipped: List[TextEdit] = []
        last_end = -1
        for ed in unique:
            if ed.start >= last_end:
                if self.raw_slice(ed.start, ed.end) == ed.replacement:
                    continue
                chosen.append(ed)
                last_end = ed.end
            else:
                skipped.append(ed)
        # Apply from right to left so byte offsets stay valid.
        buf = bytearray(self.raw)
        for ed in sorted(chosen, key=lambda e: (e.start, e.end), reverse=True):
            buf[ed.start : ed.end] = ed.replacement.encode("utf-8")
        return buf.decode("utf-8"), chosen, skipped


def discover_files(paths: Sequence[str], excludes: Set[str]) -> List[Path]:
    found: List[Path] = []
    seen: Set[Path] = set()
    for raw_p in paths:
        p = Path(raw_p)
        if not p.exists():
            raise FileNotFoundError(f"Path not found: {raw_p}")
        if p.is_file():
            if p.suffix == ".py":
                rp = p.resolve()
                if rp not in seen:
                    seen.add(rp)
                    found.append(p)
            continue
        for root, dirnames, filenames in os.walk(p):
            dirnames[:] = sorted(d for d in dirnames if d not in excludes)
            for name in sorted(filenames):
                if not name.endswith(".py"):
                    continue
                fp = Path(root) / name
                rp = fp.resolve()
                if rp not in seen:
                    seen.add(rp)
                    found.append(fp)
    return found


def make_unified_diff(path: str, old: str, new: str) -> str:
    if old == new:
        return ""
    lines = difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"a/{path}",
        tofile=f"b/{path}",
        n=2,
    )
    return "".join(lines)


def apply_file_changes(
    path: Path,
    new_source: str,
    backup: bool,
    backup_suffix: str,
    backup_dir: Optional[str],
    base_dir: Path,
) -> Optional[str]:
    backup_target: Optional[str] = None
    if backup:
        if backup_dir:
            try:
                rel = path.resolve().relative_to(base_dir.resolve())
            except ValueError:
                rel = Path(path.name)
            dst = Path(backup_dir) / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
        else:
            dst = Path(str(path) + backup_suffix)
        shutil.copy2(path, dst)
        backup_target = str(dst)
    path.write_text(new_source, encoding="utf-8", newline="")
    return backup_target


def compute_exit_code(
    reports: Sequence[ModuleReport],
    fail_on: str,
    check: bool,
    is_apply: bool,
) -> int:
    if any(r.parse_error or r.verify_error for r in reports):
        return EXIT_SYNTAX_ERROR
    threshold_map = {
        "none": 99,
        "any": 0,
        "low": SEVERITY_ORDER["LOW"],
        "medium": SEVERITY_ORDER["MEDIUM"],
        "high": SEVERITY_ORDER["HIGH"],
        "critical": SEVERITY_ORDER["CRITICAL"],
    }
    threshold = threshold_map[fail_on]
    has_critical = False
    has_threshold = False
    has_pending = False
    for r in reports:
        if not is_apply and r.edits_planned > 0:
            has_pending = True
        for f in r.findings:
            if f.auto_fixed:
                continue
            rank = SEVERITY_ORDER.get(f.severity, 0)
            if rank >= SEVERITY_ORDER["CRITICAL"]:
                has_critical = True
            if rank >= threshold:
                has_threshold = True
    if has_critical and fail_on != "none":
        return EXIT_CRITICAL
    if has_threshold:
        return EXIT_FINDINGS
    if check and not is_apply and has_pending:
        return EXIT_FINDINGS
    return EXIT_OK


def render_text(summary: RunSummary, show_diff: bool, show_async: bool) -> str:
    out: List[str] = []
    out.append(
        f"MODE={summary.mode} FILES={summary.files_scanned} "
        f"WITH_REQUESTS={summary.files_with_requests} MODIFIED={summary.files_modified} "
        f"EDITS(planned={summary.total_edits_planned},applied={summary.total_edits_applied},skipped={summary.total_edits_skipped}) "
        f"EXIT={summary.exit_code}"
    )
    sc = summary.severity_counts
    out.append(
        "FINDINGS "
        + " ".join(f"{k}={sc.get(k, 0)}" for k in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"))
    )
    for r in summary.reports:
        if not (r.uses_requests or r.parse_error or r.verify_error or r.findings):
            continue
        out.append(f"\n--- {r.file} ---")
        if r.parse_error:
            out.append(f"  [SYNTAX] {r.parse_error}")
            continue
        if r.verify_error:
            out.append(f"  [VERIFY_FAILED] {r.verify_error}")
        if r.backup_path:
            out.append(f"  [BACKUP] {r.backup_path}")
        for f in sorted(r.findings, key=lambda x: (-SEVERITY_ORDER.get(x.severity, 0), x.line, x.col)):
            tag = "FIXED" if f.auto_fixed else f.severity
            out.append(f"  {r.file}:{f.line}:{f.col} [{tag}] {f.rule_id}: {f.message}")
            if f.suggestion:
                out.append(f"      -> {f.suggestion}")
        if show_async and r.async_readiness:
            ar = r.async_readiness
            out.append(
                f"  [ASYNC] status={ar.get('status')} "
                f"blocking_in_async={ar.get('blocking_in_async')} "
                f"unpooled_calls={ar.get('unpooled_calls')} "
                f"sessions={ar.get('session_patterns')}"
            )
            for item in ar.get("checklist", []):
                out.append(f"      [ ] {item}")
        if show_diff and r.diff:
            out.append(r.diff.rstrip("\n"))
    return "\n".join(out) + "\n"


def render_json(summary: RunSummary, show_diff: bool, show_async: bool) -> str:
    payload = asdict(summary)
    if not show_diff:
        for rep in payload["reports"]:
            rep.pop("diff", None)
    if not show_async:
        for rep in payload["reports"]:
            rep.pop("async_readiness", None)
    return json.dumps(payload, indent=2, sort_keys=False) + "\n"


def render_markdown(summary: RunSummary, show_diff: bool, show_async: bool) -> str:
    sc = summary.severity_counts
    lines: List[str] = [
        "# requests -> httpx Migration & Audit Report",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Mode | `{summary.mode}` |",
        f"| Files scanned / using requests / modified | {summary.files_scanned} / {summary.files_with_requests} / {summary.files_modified} |",
        f"| Safe edits (planned / applied / skipped) | {summary.total_edits_planned} / {summary.total_edits_applied} / {summary.total_edits_skipped} |",
        f"| Findings (CRITICAL / HIGH / MEDIUM / LOW / INFO) | {sc.get('CRITICAL',0)} / {sc.get('HIGH',0)} / {sc.get('MEDIUM',0)} / {sc.get('LOW',0)} / {sc.get('INFO',0)} |",
        f"| Exit code | `{summary.exit_code}` |",
        "",
    ]
    for r in summary.reports:
        if not (r.uses_requests or r.parse_error or r.verify_error or r.findings):
            continue
        lines.append(f"## `{r.file}`")
        if r.parse_error:
            lines.append(f"- **SYNTAX ERROR**: `{r.parse_error}`\n")
            continue
        if r.verify_error:
            lines.append(f"- **VERIFY ERROR**: `{r.verify_error}`\n")
        if r.findings:
            lines.append("| Line | Status | Rule | Category | Message | Suggestion |")
            lines.append("|---:|---|---|---|---|---|")
            for f in sorted(r.findings, key=lambda x: (-SEVERITY_ORDER.get(x.severity, 0), x.line, x.col)):
                status = "FIXED" if f.auto_fixed else f.severity
                msg = f.message.replace("|", "\\|")
                sug = f.suggestion.replace("|", "\\|")
                lines.append(f"| {f.line}:{f.col} | `{status}` | `{f.rule_id}` | `{f.category}` | {msg} | {sug} |")
            lines.append("")
        if show_async and r.async_readiness:
            ar = r.async_readiness
            lines.append(
                f"**AsyncClient readiness**: `{ar.get('status')}` "
                f"(blocking_in_async={ar.get('blocking_in_async')}, "
                f"unpooled_calls={ar.get('unpooled_calls')})"
            )
            for item in ar.get("checklist", []):
                lines.append(f"- [ ] {item}")
            lines.append("")
        if show_diff and r.diff:
            lines.append("```diff")
            lines.append(r.diff.rstrip("\n"))
            lines.append("```")
            lines.append("")
    return "\n".join(lines)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="requests_to_httpx_migrator",
        description="AST migration & behavioral risk auditor for Python requests -> httpx.",
    )
    parser.add_argument("paths", nargs="*", default=["."], help="Files or directories to scan.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Analyze and report without modifying files (default).")
    mode.add_argument("--apply", action="store_true", help="Apply safe AST-verified codemod edits in place.")
    parser.add_argument("--backup", action="store_true", help="Back up original files before --apply.")
    parser.add_argument("--backup-suffix", default=".bak", help="Suffix for backup files (default: .bak).")
    parser.add_argument("--backup-dir", default=None, help="Directory to store mirrored backups.")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text", help="Output format.")
    parser.add_argument("--diff", action="store_true", help="Include unified diffs of safe codemod edits.")
    parser.add_argument("--exclude", default=",".join(DEFAULT_EXCLUDES), help="Comma-separated directory exclusions.")
    parser.add_argument(
        "--fail-on",
        choices=("none", "critical", "high", "medium", "low", "any"),
        default="high",
        help="Minimum unfixed finding severity triggering non-zero exit code.",
    )
    parser.add_argument("--check", action="store_true", help="Fail with exit 1 in --dry-run if safe edits are pending.")
    parser.add_argument("--async-report", action="store_true", help="Include AsyncClient readiness checklist.")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if args.backup and not args.apply:
        sys.stderr.write("ERROR: --backup requires --apply\n")
        return EXIT_IO_ERROR
    excludes = {x.strip() for x in args.exclude.split(",") if x.strip()}
    try:
        files = discover_files(args.paths, excludes)
    except OSError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return EXIT_IO_ERROR

    is_apply = bool(args.apply)
    base_dir = Path.cwd()
    reports: List[ModuleReport] = []
    severity_counts: Dict[str, int] = defaultdict(int)
    total_planned = total_applied = total_skipped = files_modified = files_with_requests = 0

    for fp in files:
        try:
            source = fp.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            reports.append(ModuleReport(file=str(fp), parse_error=f"read error: {exc}"))
            continue
        report, new_source = analyze_source(source, str(fp), apply_mode=is_apply)
        if report.uses_requests:
            files_with_requests += 1
        total_planned += report.edits_planned
        total_skipped += report.edits_skipped
        if is_apply and new_source is not None and new_source != source and not report.verify_error:
            try:
                report.backup_path = apply_file_changes(
                    fp,
                    new_source,
                    backup=bool(args.backup),
                    backup_suffix=args.backup_suffix,
                    backup_dir=args.backup_dir,
                    base_dir=base_dir,
                )
                report.wrote_file = True
                report.edits_applied = report.edits_planned - report.edits_skipped
                total_applied += report.edits_applied
                files_modified += 1
            except OSError as exc:
                report.verify_error = f"write error: {exc}"
        for f in report.findings:
            if not f.auto_fixed:
                severity_counts[f.severity] += 1
        reports.append(report)

    exit_code = compute_exit_code(reports, args.fail_on, bool(args.check), is_apply)
    summary = RunSummary(
        mode="apply" if is_apply else "dry-run",
        timestamp=datetime.now(timezone.utc).isoformat(),
        files_scanned=len(files),
        files_with_requests=files_with_requests,
        files_modified=files_modified,
        total_edits_planned=total_planned,
        total_edits_applied=total_applied,
        total_edits_skipped=total_skipped,
        severity_counts=dict(severity_counts),
        exit_code=exit_code,
        reports=reports,
    )
    if args.format == "json":
        sys.stdout.write(render_json(summary, bool(args.diff), bool(args.async_report)))
    elif args.format == "markdown":
        sys.stdout.write(render_markdown(summary, bool(args.diff), bool(args.async_report)))
    else:
        sys.stdout.write(render_text(summary, bool(args.diff), bool(args.async_report)))
    return exit_code
```

## AST Import & Exception Mapping Scanner (requests.exceptions to httpx, HTTPBasicAuth, status codes, Session to Client)

Mapping semantics:
- **Safe 1:1 renames** rewrite cleanly only when no blocking attribute/submodule or local shadowing exists.
- **Behavioral/hierarchy shifts** (`HTTPError -> HTTPStatusError`, `ConnectionError -> ConnectError`, `SSLError -> ConnectError`) emit audit warnings even when renamed because `httpx.HTTPStatusError` does **not** inherit from `httpx.RequestError`.
- **Unmapped/non-1:1 symbols** (`RetryError`, `HTTPProxyAuth`, `AuthBase`, `HTTPAdapter`, `Retry`) are never auto-rewritten.

| `requests` Symbol | `httpx` Target | Auto-Rewrite | Audit Note |
|---|---|---|---|
| `requests.Session` / `session` | `httpx.Client` | Yes | Check `timeout=5.0`, `follow_redirects=False` defaults |
| `requests.exceptions.RequestException` | `httpx.RequestError` | Yes | Base transport error (excludes `HTTPStatusError`) |
| `requests.exceptions.HTTPError` | `httpx.HTTPStatusError` | Yes | Sibling to `RequestError`, **not** a subclass |
| `requests.exceptions.Timeout` | `httpx.TimeoutException` | Yes | Base for connect/read/write/pool timeouts |
| `requests.exceptions.ConnectTimeout` | `httpx.ConnectTimeout` | Yes | 1:1 |
| `requests.exceptions.ReadTimeout` | `httpx.ReadTimeout` | Yes | 1:1 |
| `requests.exceptions.TooManyRedirects` | `httpx.TooManyRedirects` | Yes | 1:1 |
| `requests.exceptions.ProxyError` | `httpx.ProxyError` | Yes | 1:1 |
| `requests.exceptions.InvalidURL` | `httpx.InvalidURL` | Yes | 1:1 |
| `requests.exceptions.InvalidSchema` | `httpx.UnsupportedProtocol` | Yes | Audit note |
| `requests.exceptions.MissingSchema` | `httpx.UnsupportedProtocol` | Yes | Audit note (`InvalidURL` possible for malformed URLs) |
| `requests.exceptions.ContentDecodingError` | `httpx.DecodingError` | Yes | 1:1 |
| `requests.exceptions.StreamConsumedError` | `httpx.StreamConsumed` | Yes | 1:1 |
| `requests.exceptions.ConnectionError` | `httpx.ConnectError` | No (Audit) | `requests.ConnectionError` also covers resets/DNS/SSL; consider `TransportError`/`NetworkError` |
| `requests.exceptions.SSLError` | `httpx.ConnectError` | No (Audit) | Wrapped in `ConnectError` (`__cause__` is `ssl.SSLError`) |
| `requests.exceptions.ChunkedEncodingError` | `httpx.RemoteProtocolError` | No (Audit) | May also be `DecodingError` |
| `requests.exceptions.JSONDecodeError` | `json.JSONDecodeError` | No (Audit) | No `httpx.JSONDecodeError`; catch `json.JSONDecodeError`/`ValueError` |
| `requests.exceptions.RetryError` | None | No (Audit) | Redesign retry logic |
| `requests.auth.HTTPBasicAuth` | `httpx.BasicAuth` | Yes | 1:1 |
| `requests.auth.HTTPDigestAuth` | `httpx.DigestAuth` | Yes | 1:1 |
| `requests.auth.HTTPProxyAuth` | None | No (Audit) | Embed credentials in `proxy=` URL or custom `httpx.Auth` |
| `requests.auth.AuthBase` | `httpx.Auth` | No (Audit) | Requires `auth_flow(self, request)` generator rewrite |
| `requests.codes` | `httpx.codes` | Yes | Audit non-canonical aliases (`okay`, `bad`, `teapot`, dict subscript) |

```python
# PART 2/7 — Import & Exception Mapping Scanner

HTTP_METHODS: Tuple[str, ...] = ("get", "post", "put", "patch", "delete", "head", "options")
TOP_LEVEL_CALLS: Tuple[str, ...] = HTTP_METHODS + ("request",)

# Safe exact symbol rewrites: name -> (httpx_name, audit_severity, audit_note)
SAFE_EXCEPTION_MAP: Dict[str, Tuple[str, Optional[str], str]] = {
    "RequestException": ("RequestError", "LOW", "
