# SQLAlchemy 1.4-to-2.0 AST Migration & Audit Script (.py)

## CLI Runner with Dry-Run Audit & Safe In-Place Codemod Modes

```python
#!/usr/bin/env python3
"""sa20_migrate.py — SQLAlchemy 1.4-to-2.0 AST Migration & Audit Tool."""
from __future__ import annotations

import argparse
import ast
import difflib
import json
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Iterable, Sequence

DEFAULT_EXCLUDES = {
    ".git",
    ".hg",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}


class SourceIndex:
    """Maps 1-based AST (lineno, UTF-8 col_offset) positions to string indices."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.line_starts: list[int] = []
        pos = 0
        for line in self.lines:
            self.line_starts.append(pos)
            pos += len(line)

    def offset(self, lineno: int, col_offset: int) -> int:
        line_idx = lineno - 1
        if line_idx >= len(self.lines):
            return len(self.source)
        line = self.lines[line_idx]
        char_col = len(line.encode("utf-8")[:col_offset].decode("utf-8", errors="replace"))
        return self.line_starts[line_idx] + char_col

    def span(self, node: ast.AST) -> tuple[int, int] | None:
        lineno = getattr(node, "lineno", None)
        col = getattr(node, "col_offset", None)
        end_lineno = getattr(node, "end_lineno", None)
        end_col = getattr(node, "end_col_offset", None)
        if lineno is None or col is None or end_lineno is None or end_col is None:
            return None
        return self.offset(lineno, col), self.offset(end_lineno, end_col)

    def text_of(self, node: ast.AST) -> str:
        sp = self.span(node)
        if sp is None:
            return ast.unparse(node)
        return self.source[sp[0] : sp[1]]


def iter_python_files(paths: Sequence[Path], excludes: set[str]) -> Iterable[Path]:
    seen: set[Path] = set()
    for root in paths:
        if not root.exists():
            continue
        if root.is_file():
            if root.suffix == ".py" and root.resolve() not in seen:
                seen.add(root.resolve())
                yield root
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in excludes and not d.startswith("."))
            for name in sorted(filenames):
                if name.endswith(".py"):
                    candidate = Path(dirpath) / name
                    resolved = candidate.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        yield candidate


def apply_edits_to_source(source: str, edits: Sequence[TextEdit]) -> str:
    """Apply non-overlapping TextEdits in reverse offset order."""
    updated = source
    for edit in sorted(edits, key=lambda e: (e.start, e.end), reverse=True):
        updated = updated[: edit.start] + edit.replacement + updated[edit.end :]
    return updated


def atomic_write_python(
    path: Path,
    new_source: str,
    create_backup: bool = False,
) -> None:
    """Verify AST syntax before atomically replacing target file."""
    ast.parse(new_source, filename=str(path))
    if create_backup:
        backup_path = path.with_suffix(path.suffix + ".bak")
        shutil.copy2(path, backup_path)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(new_source)
        shutil.copymode(path, tmp_path)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def render_unified_diff(path: Path, old_source: str, new_source: str) -> str:
    return "".join(
        difflib.unified_diff(
            old_source.splitlines(keepends=True),
            new_source.splitlines(keepends=True),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
        )
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sa20_migrate",
        description="Audit and codemod SQLAlchemy 1.4 codebases toward 2.0 style.",
    )
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="Files or directories to scan.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Audit only and display suggested diffs without modifying files (default).",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Safely apply deterministic AST codemods in place (validates syntax atomically).",
    )
    parser.add_argument(
        "--diff",
        action="store_true",
        help="Print unified diff for auto-fixable findings in dry-run or apply mode.",
    )
    parser.add_argument(
        "--backup",
        action="store_true",
        help="Create .py.bak backup files before writing changes in --apply mode.",
    )
    parser.add_argument(
        "--ci",
        action="store_true",
        help="Enable CI gate exit codes based on severity threshold and --max-issues.",
    )
    parser.add_argument(
        "--fail-on",
        choices=("error", "warning", "info"),
        default="warning",
        help="Minimum finding severity that triggers non-zero CI exit (default: warning).",
    )
    parser.add_argument(
        "--max-issues",
        type=int,
        default=0,
        help="Maximum allowed findings at/above --fail-on before failing CI (default: 0).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Report output format (default: text).",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Additional directory name to exclude (repeatable).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    excludes = DEFAULT_EXCLUDES | set(args.exclude)
    files = list(iter_python_files(args.paths, excludes))
    if not files:
        print("sa20_migrate: no Python files found for given paths.", file=sys.stderr)
        return 2

    reports: list[FileReport] = []
    syntax_errors = 0
    for file_path in files:
        try:
            raw = file_path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"sa20_migrate: failed to read {file_path}: {exc}", file=sys.stderr)
            return 2
        try:
            report = audit_source(file_path, raw)
        except SyntaxError as exc:
            syntax_errors += 1
            print(
