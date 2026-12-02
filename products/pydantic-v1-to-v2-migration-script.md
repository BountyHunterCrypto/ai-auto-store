# Pydantic v1-to-v2 AST Migration & Audit Script (.py)

## CLI Runner with Dry-Run Diff & In-Place Rewrite Modes

Executes recursive `.py` discovery, runs pre-mutation AST scanning and manual-review analysis, applies codemod transformations, renders unified diffs in `--dry-run` mode, or writes modified sources with `--in-place`.

```python
from __future__ import annotations

import argparse
import ast
import copy
import dataclasses
import difflib
import json
import sys
from pathlib import Path
from typing import Iterable


@dataclasses.dataclass(slots=True)
class AuditFinding:
    file_path: str
    line: int
    category: str
    symbol: str
    severity: str  # "auto" | "warning" | "manual"
    message: str


@dataclasses.dataclass(slots=True)
class FileMigrationResult:
    file_path: str
    scanned_findings: list[AuditFinding] = dataclasses.field(default_factory=list)
    manual_flags: list[AuditFinding] = dataclasses.field(default_factory=list)
    applied_transforms: list[str] = dataclasses.field(default_factory=list)
    changed: bool = False
    diff_text: str = ""
    parse_error: str | None = None


def iter_python_files(targets: Iterable[str], excludes: set[str]) -> list[Path]:
    files: list[Path] = []
    for raw in targets:
        path = Path(raw)
        if not path.exists():
            continue
        if path.is_file() and path.suffix == ".py":
            if not any(part in excludes for part in path.parts):
                files.append(path)
        elif path.is_dir():
            for candidate in sorted(path.rglob("*.py")):
                if not any(part in excludes for part in candidate.parts):
                    files.append(candidate)
    return files


def generate_unified_diff(original: str, updated: str, file_path: str) -> str:
    orig_lines = original.splitlines(keepends=True)
    upd_lines = updated.splitlines(keepends=True)
    return "".join(
        difflib.unified_diff(
            orig_lines,
            upd_lines,
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
        )
    )


def process_file(file_path: Path, in_place: bool) -> FileMigrationResult:
    rel_path = str(file_path)
    result = FileMigrationResult(file_path=rel_path)
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel_path)
    except (OSError, SyntaxError, UnicodeDecodeError) as exc:
        result.parse_error = f"{type(exc).__name__}: {exc}"
        return result

    scanner = PydanticV1Scanner(rel_path)
    scanner.visit(tree)
    result.scanned_findings.extend(scanner.findings)

    reviewer = ManualReviewAnalyzer(rel_path)
    reviewer.visit(tree)
    result.manual_flags.extend(reviewer.flags)

    codemod = PydanticV2Codemod()
    transformed_tree = codemod.visit(copy.deepcopy(tree))
    ast.fix_missing_locations(transformed_tree)
    result.applied_transforms.extend(codemod.applied_transforms)

    if codemod.applied_transforms:
        updated_source = ast.unparse(transformed_tree) + "\n"
        if updated_source != source:
            result.changed = True
            result.diff_text = generate_unified_diff(source, updated_source, rel_path)
            if in_place:
                file_path.write_text(updated_source, encoding="utf-8")

    return result


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pydantic-v1-to-v2",
        description="AST audit and codemod migrator for Pydantic v1 -> v2 codebases.",
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Target Python files or directories to scan/migrate.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Print unified diffs without modifying files (default).",
    )
    mode.add_argument(
        "--in-place",
        action="store_true",
        help="Rewrite modified Python files in place.",
    )
    parser.add_argument(
        "--exclude",
        nargs="*",
        default=[".venv", "venv", "__pycache__", ".git", "node_modules", "dist", "build"],
        help="Directory names to skip during recursive traversal.",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="Optional path to write full JSON migration audit report.",
    )
    parser.add_argument(
        "--fail-on-manual",
        action="store_true",
        help="Exit with code 2 if any manual-review flags are detected.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    files = iter_python_files(args.paths, set(args.exclude))
    if not files:
        print("No Python files matched target paths.", file=sys.stderr)
        return 1

    results = [process_file(path, in_place=args.in_place) for path in files]

    if not args.in_place:
        for res in results:
            if res.diff_text:
                print(res.diff_text, end="")

    report = MigrationReportGenerator(results, in_place=args.in_place)
    report.print_summary()
    if args.report_json:
        report.write_json(args.report_json)

    has_errors = any(r.parse_error for r in results)
    has_manual = any(r.manual_flags for r in results)
    if has_errors:
        return 1
    if args.fail_on_manual and has_manual:
        return 2
    return 0
```

## AST Scanner for v1 Imports, BaseSettings, and Deprecated Methods

Detects Pydantic v1 import paths (`BaseSettings`, `validator`, `root_validator`, `GenericModel`), `pydantic.v1` compatibility shims, and deprecated model methods/dunder attributes across AST nodes.

```python
class PydanticV1Scanner(ast.NodeVisitor):
    DEPRECATED_METHODS: dict[str, str] = {
        "dict": "model_dump",
        "json": "model_dump_json",
        "parse_obj": "model_validate",
        "parse_raw": "model_validate_json",
        "parse_file": "model_validate_json(Path(...).read_text())",
        "from_orm": "model_validate",
        "copy": "model_copy",
        "schema": "model_json_schema",
        "schema_json": "json.dumps(cls.model_json_schema())",
        "construct": "model_construct",
        "update_forward_refs": "model_rebuild",
        "validate": "model_validate",
    }

    DEPRECATED_ATTRS: dict[str, str] = {
        "__fields__": "model_fields",
        "__fields_set__": "model_fields_set",
        "__validators__": "__pydantic_decorators__",
        "__config__": "model_config",
    }

    V1_IMPORT_TARGETS: dict[str, str] = {
        "BaseSettings": "Import from `pydantic_settings` in v2.",
        "validator": "Migrate `@validator` to `@field_validator`.",
        "root_validator": "Migrate `@root_validator` to `@model_validator`.",
        "GenericModel": "Replace `GenericModel` with `BaseModel` + `Generic[T]`.",
    }

    def __init__(self, file_path: str) -> None:
        self.file_path = file_path
        self.findings: list[AuditFinding] = []
        self._pydantic_imported = False

    def _add(self, node: ast.AST, category: str, symbol: str, severity: str, message: str) -> None:
        self.findings.append(
            AuditFinding(
                file_path=self.file_path,
                line=getattr(node, "lineno", 0),
                category=category,
                symbol=symbol,
                severity=severity,
                message=message,
            )
        )

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        if mod == "pydantic" or mod.startswith("pydantic."):
            self._pydantic_imported = True
            for alias in node.names:
                if alias.name in self.V1_IMPORT_TARGETS:
                    self._add(
                        node,
                        category="v1_import",
                        symbol=f"{mod}.{alias.name}",
                        severity="auto",
                        message=self.V1_IMPORT_TARGETS[alias.name],
                    )
            if mod == "pydantic.generics":
                self._add(
                    node,
                    category="v1_import",
                    symbol="pydantic.generics",
                    severity="auto",
                    message="`pydantic.generics.GenericModel` removed in v2; use `pydantic.BaseModel`.",
                )
            elif mod == "pydantic.env_settings":
                self._add(
                    node,
                    category="v1_import",
                    symbol="pydantic.env_settings",
                    severity="warning",
                    message="Settings moved to `pydantic_settings`.",
                )
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.name == "pydantic" or alias.name.startswith("pydantic."):
                self._pydantic_imported = True
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for base in node.bases:
            base_name = _extract_name(base)
            if base_name == "BaseSettings":
                self._add(
                    node,
                    category="base_settings",
                    symbol=node.name,
                    severity="auto",
                    message="Class inherits `BaseSettings`; requires `pydantic-settings` package.",
                )
            elif base_name == "GenericModel":
                self._add(
                    node,
                    category="generic_model",
                    symbol=node.name,
                    severity="auto",
                    message="Class inherits `GenericModel`; replace with `BaseModel`.",
                )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute) and self._pydantic_imported:
            attr = node.func.attr
            if attr in self.DEPRECATED_METHODS:
                replacement = self.DEPRECATED_METHODS[attr]
                sev = "auto" if attr not in {"parse_file", "schema_json", "validate"} else "warning"
                self._add(
                    node,
                    category="deprecated_method",
                    symbol=f".{attr}()",
                    severity=sev,
                    message=f"Deprecated v1 method `.{attr}()`; v2 equivalent: `.{replacement}`.",
                )
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if self._pydantic_imported and node.attr in self.DEPRECATED_ATTRS:
            self._add(
                node,
                category="deprecated_attr",
                symbol=node.attr,
                severity="auto" if node.attr in {"__fields__", "__fields_set__"} else "warning",
                message=f"Deprecated v1 attribute `{node.attr}`; use `{self.DEPRECATED_ATTRS[node.attr]}`.",
            )
        self.generic_visit(node)


def _extract_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return _extract_name(node.value)
    return ""
```

## Automated Codemod for Validators, Root Validators, and Config Classes

Rewrites v1 imports, `Config` inner classes to `model_config = ConfigDict(...)`, `@validator` to `@field_validator` + `@classmethod`, `@root_validator` to `@model_validator(mode=...)`, `Field(regex=...)` to `Field(pattern=...)`, and 1:1 deprecated method/dunder calls.

```python
class PydanticV2Codemod(ast.NodeTransformer):
    CONFIG_KEY_MAP: dict[str, str] = {
        "orm_mode": "from_attributes",
        "allow_population_by_field_name": "populate_by_name",
        "anystr_strip_whitespace": "str_strip_whitespace",
        "anystr_lower": "str_to_lower",
        "min_anystr_length": "str_min_length",
        "max_anystr_length": "str_max_length",
        "validate_all": "validate_default",
        "arbitrary_types_allowed": "arbitrary_types_allowed",
        "extra": "extra",
        "frozen": "frozen",
        "use_enum_values": "use_enum_values",
        "validate_assignment": "validate_assignment",
        "title": "title",
        "str_strip_whitespace": "str_strip_whitespace",
        "populate_by_name": "populate_by_name",
        "alias_generator": "alias_generator",
        "schema_extra": "json_schema_extra",
        "copy_on_model_validation": "revalidate_instances",
    }

    AUTO_METHOD_MAP: dict[str, str] = {
        "dict": "model_dump",
        "json": "model_dump_json",
        "parse_obj": "model_validate",
        "parse_raw": "model_validate_json",
        "from_orm": "model_validate",
        "copy": "model_copy",
        "schema": "model_json_schema",
        "construct": "model_construct",
        "update_forward_refs": "model_rebuild",
    }

    AUTO_ATTR_MAP: dict[str, str] = {
        "__fields__": "model_fields",
        "__fields_set__": "model_fields_set",
    }

    def __init__(self) -> None:
        self.applied_transforms: list[str] = []
        self._has_pydantic_import = False
        self._needs_config_dict = False
        self._needs_field_validator = False
        self._needs_model_validator = False
        self._needs_base_model = False
        self._needs_base_settings = False

    def _record(self, desc: str) -> None:
        self.applied_transforms.append(desc)

    def visit_Module(self, node: ast.Module) -> ast.AST:
        self.generic_visit(node)
        new_body: list[ast.stmt] = []
        existing_pydantic_names: set[str] = set()
        pydantic_import_node: ast.ImportFrom | None = None
        has_pydantic_settings = False

        for stmt in node.body:
            if isinstance(stmt, ast.ImportFrom):
                if stmt.module == "pydantic":
                    pydantic_import_node = stmt
                    existing_pydantic_names.update(a.name for a in stmt.names)
                elif stmt.module == "pydantic_settings":
                    has_pydantic_settings = True
            new_body.append(stmt)

        needed_pydantic: list[str] = []
        if self._needs_config_dict and "ConfigDict" not in existing_pydantic_names:
            needed_pydantic.append("ConfigDict")
        if self._needs_field_validator and "field_validator" not in existing_pydantic_names:
            needed_pydantic.append("field_validator")
        if self._needs_model_validator and "model_validator" not in existing_pydantic_names:
            needed_pydantic.append("model_validator")
        if self._needs_base_model and "BaseModel" not in existing_pydantic_names:
            needed_pydantic.append("BaseModel")

        if needed_pydantic:
            if pydantic_import_node is not None:
                for name in needed_pydantic:
                    pydantic_import_node.names.append(ast.alias(name=name, asname=None))
            else:
                imp = ast.ImportFrom(
                    module="pydantic",
                    names=[ast.alias(name=n, asname=None) for n in needed_pydantic],
                    level=0,
                )
                insert_idx = _find_import_insert_index(new_body)
                new_body.insert(insert_idx, imp)

        if self._needs_base_settings and not has_pydantic_settings:
            settings_imp = ast.ImportFrom(
                module="pydantic_settings",
                names=[ast.alias(name="BaseSettings", asname=None)],
                level=0,
            )
            insert_idx = _find_import_insert_index(new_body)
            new_body.insert(insert_idx, settings_imp)

        node.body = new_body
        return node

    def visit_ImportFrom(self, node: ast.ImportFrom) -> ast.AST | None:
        if node.module == "pydantic":
            self._has_pydantic_import = True
            kept: list[ast.alias] = []
            for alias in node.names:
                if alias.name == "BaseSettings":
                    self._needs_base_settings = True
                    self._record("Moved BaseSettings import to pydantic_settings")
                elif alias.name == "validator":
                    self._needs_field_validator = True
                    self._record("Replaced validator import with field_validator")
                elif alias.name == "root_validator":
                    self._needs_model_validator = True
                    self._record("Replaced root_validator import with model_validator")
                elif alias.name == "GenericModel":
                    self._needs_base_model = True
                    self._record("Replaced GenericModel import with BaseModel")
                else:
                    kept.append(alias)
            if not kept:
                return None
            node.names = kept
        elif node.module == "pydantic.generics":
            self._has_pydantic_import = True
            new_names = []
            for alias in node.names:
                if alias.name == "GenericModel":
                    self._needs_base_model = True
                    self._record("Replaced pydantic.generics.GenericModel with BaseModel")
                else:
                    new_names.append(alias)
            if not new_names:
                return None
            node.names = new_names
        elif node.module and node.module.startswith("pydantic."):
            self._has_pydantic_import = True
        return node

    def visit_Import(self, node: ast.Import) -> ast.AST:
        for alias in node.names:
            if alias.name == "pydantic" or alias.name.startswith("pydantic."):
                self._has_pydantic_import = True
        return node
