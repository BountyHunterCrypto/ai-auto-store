# Python unittest-to-pytest AST Migration & Audit Script (.py)

## CLI Runner with Dry-Run, Unified Diff, and In-Place Modes

```python
def discover_python_files(targets: list[Path], pattern: str) -> list[Path]:
    files: list[Path] = []
    for target in targets:
        if target.is_file() and target.suffix == ".py":
            files.append(target)
        elif target.is_dir():
            files.extend(sorted(p for p in target.rglob(pattern) if p.is_file()))
    return sorted(set(files))


def migrate_source(source: str, filepath: Path) -> MigrationResult:
    try:
        tree = ast.parse(source, filename=str(filepath))
    except SyntaxError as exc:
        return MigrationResult(
            filepath=filepath,
            original=source,
            transformed=source,
            changed=False,
            findings=[
                AuditFinding(
                    filepath=str(filepath),
                    line=exc.lineno or 1,
                    col=exc.offset or 0,
                    severity="ERROR",
                    code="SYN001",
                    message=f"SyntaxError prevented AST migration: {exc.msg}",
                    suggestion="Fix syntax error before running AST migration.",
                )
            ],
        )

    findings: list[AuditFinding] = []
    findings.extend(FixtureAuditor(filepath).audit(tree))
    findings.extend(DynamicPatchScanner(filepath).scan(tree))

    transformer = UnittestToPytestTransformer(filepath)
    new_tree = transformer.visit(tree)
    findings.extend(transformer.findings)

    if transformer.needs_pytest_import:
        new_tree = inject_pytest_import(new_tree)

    ast.fix_missing_locations(new_tree)
    transformed = ast.unparse(new_tree) + "\n" if transformer.modified else source
    changed = transformer.modified and (transformed != source)

    return MigrationResult(
        filepath=filepath,
        original=source,
        transformed=transformed,
        changed=changed,
        findings=sorted(findings, key=lambda f: (f.line, f.col, f.code)),
        rewrites=transformer.rewrite_count,
    )


def render_unified_diff(result: MigrationResult) -> str:
    if not result.changed:
        return ""
    diff = difflib.unified_diff(
        result.original.splitlines(keepends=True),
        result.transformed.splitlines(keepends=True),
        fromfile=f"a/{result.filepath}",
        tofile=f"b/{result.filepath}",
    )
    return "".join(diff)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="migrate_unittest.py",
        description="AST-based unittest-to-pytest migrator and audit tool (Python 3.10+).",
    )
    parser.add_argument("paths", nargs="+", type=Path, help="Test files or directories to scan.")
    parser.add_argument("--glob", default="test_*.py", help="Filename glob for directory recursion (default: test_*.py).")

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Analyze and summarize without writing files (default).")
    mode.add_argument("--diff", action="store_true", help="Print unified diffs of AST transformations without writing.")
    mode.add_argument("-i", "--in-place", action="store_true", help="Overwrite modified files in place.")

    parser.add_argument("--backup", action="store_true", help="Create .bak backups when using --in-place.")
    parser.add_argument("--audit-only", action="store_true", help="Skip AST rewrites; emit audit findings only.")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Audit report output format.")
    parser.add_argument("--strict", action="store_true", help="Exit with code 2 if any WARN/MANUAL/ERROR finding exists.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    files = discover_python_files(args.paths, args.glob)
    if not files:
        print(f"No matching Python files found for glob '{args.glob}'.", file=sys.stderr)
        return 1

    results: list[MigrationResult] = []
    for path in files:
        source = path.read_text(encoding="utf-8")
        res = migrate_source(source, path)
        results.append(res)

        if args.audit_only:
            continue
        if args.diff and res.changed:
            sys.stdout.write(render_unified_diff(res))
        elif args.in_place and res.changed:
            if args.backup:
                path.with_suffix(path.suffix + ".bak").write_text(res.original, encoding="utf-8")
            path.write_text(res.transformed, encoding="utf-8")

    print_audit_report(results, output_format=args.format, dry_run=not args.in_place)

    if args.strict and any(f.severity in {"WARN", "MANUAL", "ERROR"} for r in results for f in r.findings):
        return 2
    return 0
```

## AST Transformer for Common unittest Assertions (assertEqual, assertIn, assertIsNone, assertRaises)

```python
def _extract_args(
    call: ast.Call, positional_names: tuple[str, ...]
) -> tuple[list[ast.expr], ast.expr | None] | None:
    """Resolve positional + keyword args (including optional `msg`) into ordered expressions."""
    resolved: dict[str, ast.expr] = {}
    for idx, arg in enumerate(call.args):
        if isinstance(arg, ast.Starred):
            return None
        if idx < len(positional_names):
            resolved[positional_names[idx]] = arg
        elif idx == len(positional_names):
            resolved["msg"] = arg
        else:
            return None

    for kw in call.keywords:
        if kw.arg is None:
            return None
        if kw.arg in positional_names or kw.arg == "msg":
            if kw.arg in resolved:
                return None
            resolved[kw.arg] = kw.value
        else:
            return None

    if not all(name in resolved for name in positional_names):
        return None
    return [resolved[name] for name in positional_names], resolved.get("msg")


def inject_pytest_import(tree: ast.Module) -> ast.Module:
    for node in tree.body:
        if isinstance(node, ast.Import) and any(alias.name == "pytest" for alias in node.names):
            return tree
    insert_at = 0
    if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(tree.body[0].value, ast.Constant):
        if isinstance(tree.body[0].value.value, str):
            insert_at = 1
    while insert_at < len(tree.body):
        stmt = tree.body[insert_at]
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
            insert_at += 1
        else:
            break
    tree.body.insert(insert_at, ast.Import(names=[ast.alias(name="pytest", asname=None)]))
    return tree


class UnittestToPytestTransformer(ast.NodeTransformer):
    """Transforms common unittest assertions and assertRaises blocks to pytest idioms.

    Note: ast.unparse() does not preserve inline comments or custom formatting.
    Inspect output with --diff before running --in-place.
    """

    BINARY_OPS: dict[str, tuple[tuple[str, str], ast.cmpop]] = {
        "assertEqual": (("first", "second"), ast.Eq()),
        "assertNotEqual": (("first", "second"), ast.NotEq()),
        "assertIn": (("member", "container"), ast.In()),
        "assertNotIn": (("member", "container"), ast.NotIn()),
        "assertIs": (("expr1", "expr2"), ast.Is()),
        "assertIsNot": (("expr1", "expr2"), ast.IsNot()),
        "assertGreater": (("a", "b"), ast.Gt()),
        "assertGreaterEqual": (("a", "b"), ast.GtE()),
        "assertLess": (("a", "b"), ast.Lt()),
        "assertLessEqual": (("a", "b"), ast.LtE()),
    }

    NONE_OPS: dict[str, ast.cmpop] = {
        "assertIsNone": ast.Is(),
        "assertIsNotNone": ast.IsNot(),
    }

    def __init__(self, filepath: Path) -> None:
        self.filepath = filepath
        self.modified = False
        self.rewrite_count = 0
        self.needs_pytest_import = False
        self.findings: list[AuditFinding] = []

    @staticmethod
    def _self_method_name(node: ast.AST) -> str | None:
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "self"
        ):
            return node.func.attr
        return None

    def _build_pytest_raises(self, call: ast.Call, method_name: str) -> ast.Call | None:
        if not call.args:
            return None
        exc_expr = call.args[0]
        keywords: list[ast.keyword] = []
        if method_name == "assertRaisesRegex":
            if len(call.args) < 2:
                return None
            keywords.append(ast.keyword(arg="match", value=call.args[1]))
        elif len(call.args) > 1:
            return None

        for kw in call.keywords:
            if kw.arg == "expected_exception":
                exc_expr = kw.value
            elif kw.arg == "expected_regex" and method_name == "assertRaisesRegex":
                keywords.append(ast.keyword(arg="match", value=kw.value))
            elif kw.arg == "msg":
                self.findings.append(
                    AuditFinding(
                        filepath=str(self.filepath),
                        line=call.lineno,
                        col=call.col_offset,
                        severity="INFO",
                        code="AST002",
                        message=f"Dropped unsupported 'msg' argument when converting {method_name} to pytest.raises.",
                        suggestion="Add an explicit `assert ... in str(exc_info.value)` if the failure message matters.",
                    )
                )
            else:
                return None

        self.needs_pytest_import = True
        return ast.Call(
            func=ast.Attribute(value=ast.Name(id="pytest", ctx=ast.Load()), attr="raises", ctx=ast.Load()),
            args=[exc_expr],
            keywords=keywords,
        )

    def visit_With(self, node: ast.With) -> ast.AST:
        self.generic_visit(node)
        for item in node.items:
            method_name = self._self_method_name(item.context_expr)
            if method_name in {"assertRaises", "assertRaisesRegex"} and isinstance(item.context_expr, ast.Call):
                replacement = self._build_pytest_raises(item.context_expr, method_name)
                if replacement is not None:
                    item.context_expr = ast.copy_location(replacement, item.context_expr)
                    self.modified = True
                    self.rewrite_count += 1
        return node

    def visit_Expr(self, node: ast.Expr) -> ast.AST:
        self.generic_visit(node)
        call = node.value
        method_name = self._self_method_name(call)
        if not isinstance(call, ast.Call) or method_name is None:
            return node

        if method_name in self.BINARY_OPS:
            names, op = self.BINARY_OPS[method_name]
            extracted = _extract_args(call, names)
            if extracted is not None:
                (left, right), msg = extracted
                self.modified = True
                self.rewrite_count += 1
                test = ast.Compare(left=left, ops=[op], comparators=[right])
                return ast.copy_location(ast.Assert(test=test, msg=msg), node)

        if method_name in self.NONE_OPS:
            extracted = _extract_args(call, ("obj",))
            if extracted is not None:
                (obj,), msg = extracted
                self.modified = True
                self.rewrite_count += 1
                test = ast.Compare(left=obj, ops=[self.NONE_OPS[method_name]], comparators=[ast.Constant(value=None)])
                return ast.copy_location(ast.Assert(test=test, msg=msg), node)

        if method_name == "assertTrue":
            extracted = _extract_args(call, ("expr",))
            if extracted is not None:
                (expr,), msg = extracted
                self.modified = True
                self.rewrite_count += 1
                return ast.copy_location(ast.Assert(test=expr, msg=msg), node)

        if method_name == "assertFalse":
            extracted = _extract_args(call, ("expr",))
            if extracted is not None:
                (expr,), msg = extracted
                self.modified = True
                self.rewrite_count += 1
                return ast.copy_location(ast.Assert(test=ast.UnaryOp(op=ast.Not(), operand=expr), msg=msg), node)

        # Handle single-statement call form: self.assertRaises(Exc, fn, *args, **kwargs)
        if method_name in {"assertRaises", "assertRaisesRegex"}:
            min_args = 3 if method_name == "assertRaisesRegex" else 2
            if len(call.args) >= min_args:
                exc_expr = call.args[0]
                kw_raises: list[ast.keyword] = []
                if method_name == "assertRaisesRegex":
                    kw_raises.append(ast.keyword(arg="match", value=call.args[1]))
                    target_fn = call.args[2]
                    fn_args = call.args[3:]
                else:
                    target_fn = call.args[1]
                    fn_args = call.args[2:]

                self.needs_pytest_import = True
                self.modified = True
                self.rewrite_count += 1
                ctx_call = ast.Call(
                    func=ast.Attribute(value=ast.Name(id="pytest", ctx=ast.Load()), attr="raises", ctx=ast.Load()),
                    args=[exc_expr],
                    keywords=kw_raises,
                )
                body_call = ast.Expr(value=ast.Call(func=target_fn, args=fn_args, keywords=call.keywords))
                with_stmt = ast.With(
                    items=[ast.withitem(context_expr=ctx_call, optional_vars=None)],
                    body=[body_call],
                )
                return ast.copy_location(with_stmt, node)

        return node
```

## TestCase Class & setUp/tearDown Fixture Audit Warnings

```python
class FixtureAuditor(ast.NodeVisitor):
    """Audits unittest.TestCase subclasses, lifecycle hooks, decorators, and cleanup patterns."""

    TESTCASE_BASES = {"TestCase", "IsolatedAsyncioTestCase", "SimpleTestCase", "TransactionTestCase"}
    LIFECYCLE_HOOKS = {
        "setUp": ("FIX001", "Convert `setUp` to a `@pytest.fixture` function (or `autouse=True` fixture)."),
        "tearDown": ("FIX002", "Convert `tearDown` to a `yield` fixture finalizer."),
        "setUpClass": ("FIX003", "Convert `setUpClass` to `@pytest.fixture(scope='class')`."),
        "tearDownClass": ("FIX004", "Convert `tearDownClass` to a class-scoped `yield` fixture."),
        "asyncSetUp": ("FIX005", "Convert `asyncSetUp` to `@pytest_asyncio.fixture`."),
        "asyncTearDown": ("FIX006", "Convert `asyncTearDown` to an async `yield` fixture."),
    }

    def __init__(self, filepath: Path) -> None:
        self.filepath = filepath
        self.findings: list[AuditFinding] = []
        self._in_testcase = False

    def audit(self, tree: ast.AST) -> list[AuditFinding]:
        self.visit(tree)
        return self.findings

    def _add(self, node: ast.AST, severity: str, code: str, message: str, suggestion: str) -> None:
        self.findings.append(
            AuditFinding(
                filepath=str(self.filepath),
                line=getattr(node, "lineno", 1),
                col=getattr(node, "col_offset", 0),
                severity=severity,
                code=code,
                message=message,
                suggestion=suggestion,
            )
        )

    @staticmethod
    def _base_name(base: ast.expr) -> str:
        if isinstance(base, ast.Name):
            return base.id
        if isinstance(base, ast.Attribute):
            return base.attr
        return ""

    @staticmethod
    def _decorator_name(dec: ast.expr) -> str:
        if isinstance(dec, ast.Call):
            dec = dec.func
        if isinstance(dec, ast.Attribute):
            return dec.attr
        if isinstance(dec, ast.Name):
            return dec.id
        return ""

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        is_testcase = any(self._base_name(b) in self.TESTCASE_BASES for b in node.bases)
        if is_testcase:
            self._add(
                node,
                "WARN",
                "CLS001",
                f"Class `{node.name}` inherits from TestCase.",
                "Drop TestCase inheritance (or flatten methods into functions) once `self.assert*` and fixtures are migrated.",
            )
        self._audit_decorators(node.decorator_list)
        prev = self._in_testcase
        self._in_testcase = is_testcase
        self.generic_visit(node)
        self._in_testcase = prev

    def _audit_decorators(self, decorators: list[ast.expr]) -> None:
        mapping = {
            "skip": "@pytest.mark.skip(reason=...)",
            "skipIf": "@pytest.mark.skipif(condition, reason=...)",
            "skipUnless": "@pytest.mark.skipif(not condition, reason=...)",
            "expectedFailure": "@pytest.mark.xfail",
        }
        for dec in decorators:
            name = self._decorator_name(dec)
            if name in mapping:
                self._add(
                    dec,
                    "WARN",
                    "DEC001",
                    f"unittest decorator `@{name}` detected.",
                    f"Replace with `{mapping[name]}`.",
                )

    def _check_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._audit_decorators(node.decorator_list)
        if not self._in_testcase:
            self.generic_visit(node)
            return

        if node.name in self.LIFECYCLE_HOOKS:
            code, suggestion = self.LIFECYCLE_HOOKS[node.name]
            self._add(
                node,
                "WARN",
                code,
                f"Lifecycle method `{node.name}` mutates TestCase state.",
                suggestion,
            )
            assigned_attrs = self._find_self_assignments(node)
            if assigned_attrs:
                attrs_str = ", ".join(f"self.{a}" for a in sorted(assigned_attrs))
                self._add(
                    node,
                    "MANUAL",
                    "FIX007",
                    f"`{node.name}` assigns instance attributes ({attrs_str}).",
                    "Return values from dedicated @pytest.fixture functions and inject them as test parameters.",
                )
        elif not node.name.startswith("test"):
            self._add(
                node,
                "INFO",
                "CLS002",
                f"Non-test helper method `{node.name}` inside TestCase.",
                "Convert to a module-level helper function or fixture before removing the class.",
            )
        self.generic_visit(node)

    @staticmethod
    def _find_self_assignments(func: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
        attrs: set[str] = set()
        for child in ast.walk(func):
            if isinstance(child, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
                targets = child.targets if isinstance(child, ast.Assign) else [child.target]
                for target in targets:
                    if (
                        isinstance(target, ast.Attribute)
                        and isinstance(target.value, ast.Name)
                        and target.value.id == "self"
                    ):
                        attrs.add(target.attr)
        return attrs

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._check_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._check_function(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if node.func.value.id == "self":
                if node.func.attr == "addCleanup":
                    self._add(
                        node,
                        "MANUAL",
                        "FIX008",
                        "`self.addCleanup(...)` relies on TestCase teardown stack.",
                        "Replace with `yield` fixture teardown or `request.addfinalizer(...)`.",
                    )
                elif node.func.attr == "subTest":
                    self._add(
                        node,
                        "MANUAL",
                        "FIX009",
                        "`self.subTest(...)` detected.",
                        "Convert to `@pytest.mark.parametrize` (or `pytest-subtests` if dynamic).",
                    )
            elif node.func.value.id == "unittest" and node.func.attr == "main":
                self._add(
                    node,
                    "INFO",
                    "RUN001",
                    "`unittest.main()` entrypoint detected.",
                    "Remove runner boilerplate or replace with `pytest.main()`.",
                )
        self.generic_visit(node)
```

## Edge-Case & Dynamic Patching Flagging Report

```python
class DynamicPatchScanner(ast.NodeVisitor):
    """Flags unittest.mock patching hazards, dynamic attributes, and non-trivial assertions."""

    COMPLEX_ASSERTIONS: dict[str, str] = {
        "assertAlmostEqual": "Replace with `assert a == pytest.approx(b, abs=...)`.",
        "assertNotAlmostEqual": "Replace with `assert a != pytest.approx(b, abs=...)`.",
        "assertCountEqual": "Replace with `collections.Counter(a) == collections.Counter(b)` or sorted comparison.",
        "assertDictEqual": "Replace with `assert dict_a == dict_b` (pytest provides rich dict diffs natively).",
        "assertListEqual": "Replace with `assert list_a == list_b`.",
        "assertSetEqual": "Replace with `assert set_a == set_b`.",
        "assertLogs": "Replace with pytest's `caplog` fixture (`with caplog.at_level(...):`).",
        "assertNoLogs": "Replace with `caplog` fixture and `assert not caplog.records`.",
        "assertWarns": "Replace with `with pytest.warns(WarningClass):`.",
        "assertWarnsRegex": "Replace with `with pytest.warns(WarningClass, match=...):`.",
        "assertRegex": "Replace with `assert re.search(pattern, text)`.",
        "assertNotRegex": "Replace with `assert not re.search(pattern, text)`.",
        "fail": "Replace `self.fail(msg)` with `pytest.fail(msg)`.",
    }

    DYNAMIC_BUILTINS = {"getattr", "setattr", "delattr"}

    def __init__(self, filepath: Path) -> None:
        self.filepath = filepath
        self.findings: list[AuditFinding] = []

    def scan(self, tree: ast.AST) -> list[AuditFinding]:
        self.visit(tree)
        return self.findings

    def _add(self, node: ast.AST, severity: str, code: str, message: str, suggestion: str) -> None:
        self.findings.append(
            AuditFinding(
                filepath=str(self.filepath),
                line=getattr(node, "lineno", 1),
                col=getattr(node, "col_offset", 0),
                severity=severity,
                code=code,
                message=message,
                suggestion=suggestion,
            )
        )

    @staticmethod
    def _dotted_name(expr: ast.expr) -> str:
        parts: list[str] = []
        cur: ast.expr = expr
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))

    def _check_patch_decorators(self, func: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        patch_count = 0
        for dec in func.decorator_list:
            target = dec.func if isinstance(dec, ast.Call) else dec
            dotted = self._dotted_name(target)
            if dotted == "patch" or dotted.endswith(".patch") or ".patch." in dotted or dotted.startswith("patch."):
                patch_count += 1
                self._add(
                    dec,
                    "MANUAL",
                    "MOCK001",
                    f"Decorator `@{dotted}` on `{func.name}` injects positional mock parameters.",
                    "Migrate to `monkeypatch` or `mocker` (`pytest-mock`) to avoid parameter-ordering conflicts with pytest fixtures.",
                )
        if patch_count > 0 and len(func.args.args) > patch_count + 1:
            self._add(
                func,
                "WARN",
                "MOCK002",
                f"`{func.name}` combines `@patch` decorators with additional parameters.",
                "Verify pytest fixture injection vs mock positional argument ordering before removing TestCase.",
            )

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._check_patch_decorators(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._check_patch_decorators(node)
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        for target in node.targets:
            if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
                if target.value.id == "self" and target.attr == "maxDiff":
                    self._add(
                        node,
                        "INFO",
                        "EDGE001",
                        "`self.maxDiff` assignment has no effect in pytest.",
                        "Use `-vv` CLI flag for full diffs in pytest.",
                    )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        dotted = self._dotted_name(node.func)

        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if node.func.value.id == "self" and node.func.attr in self.COMPLEX_ASSERTIONS:
                self._add(
                    node,
                    "MANUAL",
                    "EDGE002",
                    f"Complex unittest assertion `self.{node.func.attr}` left untouched.",
                    self.COMPLEX_ASSERTIONS[node.func.attr],
                )

        if dotted in self.DYNAMIC_BUILTINS and node.args:
            if isinstance(node.args[0], ast.Name) and node.args[0].id == "self":
                self._add(
                    node,
