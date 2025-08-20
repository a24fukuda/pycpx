#!/usr/bin/env python3
"""
PyCpx — Python code complexity analyzer

Measures complexity metrics of Python code:
- Module: classes/functions/methods counts, total_lines, max_nesting_depth, max_scope_lines
- Class: scope_lines, num_methods, methods info
- Method/Function: scope_lines, max_nesting_depth, max_inner_block_lines

Usage examples:
  python pycpx.py .
  python pycpx.py src --by-class
  python pycpx.py src --by-method
  python pycpx.py . --json --details > metrics.json
"""

import argparse
import ast
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, List, Literal, Optional, Tuple, TypedDict, Union, cast

# ---------------- helpers ----------------

DefNode = Union[ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef]


def node_span(node: ast.AST, source: Optional[str] = None) -> Tuple[int, int]:
    start = getattr(node, "lineno", None) or 1
    end = getattr(node, "end_lineno", None)
    if end is not None:
        return start, end
    max_end = start
    for child in ast.walk(node):
        cstart = getattr(child, "lineno", None)
        cend = getattr(child, "end_lineno", None)
        if cstart is not None:
            if cend is None and source is not None:
                seg = ast.get_source_segment(source, child)
                if seg is not None:
                    cend = cstart + len(seg.splitlines()) - 1
            if cend is None:
                cend = cstart
            if cend > max_end:
                max_end = cend
    return start, max_end


def max_nesting_depth_in_body(nodes: Iterable[ast.stmt]) -> int:
    def depth_stmt(stmt: ast.stmt) -> int:
        if isinstance(stmt, ast.If):
            bodies = [stmt.body, stmt.orelse]
            return 1 + max(
                (max_nesting_depth_in_body(b) for b in bodies if b), default=0
            )
        if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
            bodies = [stmt.body, stmt.orelse]
            return 1 + max(
                (max_nesting_depth_in_body(b) for b in bodies if b), default=0
            )
        if isinstance(stmt, (ast.With, ast.AsyncWith)):
            return 1 + max_nesting_depth_in_body(stmt.body)
        if isinstance(stmt, ast.Try):
            parts: List[List[ast.stmt]] = [stmt.body, stmt.finalbody, stmt.orelse]
            parts += [h.body for h in stmt.handlers]
            return 1 + max(
                (max_nesting_depth_in_body(p) for p in parts if p), default=0
            )
        if hasattr(ast, "Match") and isinstance(stmt, ast.Match):
            return 1 + max(
                (max_nesting_depth_in_body(c.body) for c in stmt.cases if c.body),
                default=0,
            )
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return max_nesting_depth_in_body(stmt.body)
        if isinstance(stmt, ast.ClassDef):
            return max((max_nesting_depth_in_body([b]) for b in stmt.body), default=0)
        return 0

    max_depth = 0
    for s in nodes:
        d = depth_stmt(s)
        max_depth = d if d > max_depth else max_depth
    return max_depth


BLOCK_NODE_TYPES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Try,
)
if hasattr(ast, "Match"):
    BLOCK_NODE_TYPES = BLOCK_NODE_TYPES + (ast.Match,)


def max_inner_block_lines(node: ast.AST, source: Optional[str]) -> int:
    mx = 0
    for ch in ast.walk(node):
        if isinstance(ch, BLOCK_NODE_TYPES):
            s, e = node_span(ch, source)
            ln = e - s + 1
            if ln > mx:
                mx = ln
    return mx


def _count_bool_ops(node: ast.AST) -> int:
    cnt = 0
    for ch in ast.walk(node):
        if isinstance(ch, ast.BoolOp) and isinstance(ch.op, (ast.And, ast.Or)):
            # n operands => n-1 boolean operators
            cnt += max(0, len(getattr(ch, 'values', [])) - 1)
    return cnt


def cyclomatic_complexity(node: ast.AST) -> int:
    # Base complexity starts at 1
    c = 1

    class V(ast.NodeVisitor):
        def __init__(self):
            self.count = 0

        def generic_visit(self, n: ast.AST):
            super().generic_visit(n)

        def visit_If(self, n: ast.If):
            self.count += 1
            self.generic_visit(n)

        def visit_For(self, n: ast.For):
            self.count += 1
            self.generic_visit(n)

        def visit_AsyncFor(self, n: ast.AsyncFor):
            self.count += 1
            self.generic_visit(n)

        def visit_While(self, n: ast.While):
            self.count += 1
            self.generic_visit(n)

        def visit_Try(self, n: ast.Try):
            # each except handler increases complexity
            self.count += len(n.handlers)
            self.generic_visit(n)

        def visit_IfExp(self, n: ast.IfExp):
            self.count += 1
            self.generic_visit(n)

        def visit_ListComp(self, n: ast.ListComp):
            self.count += sum(len(g.ifs) for g in n.generators)
            self.generic_visit(n)

        def visit_SetComp(self, n: ast.SetComp):
            self.count += sum(len(g.ifs) for g in n.generators)
            self.generic_visit(n)

        def visit_DictComp(self, n: ast.DictComp):
            self.count += sum(len(g.ifs) for g in n.generators)
            self.generic_visit(n)

        def visit_GeneratorExp(self, n: ast.GeneratorExp):
            self.count += sum(len(g.ifs) for g in n.generators)
            self.generic_visit(n)

        def visit_BoolOp(self, n: ast.BoolOp):
            if isinstance(n.op, (ast.And, ast.Or)):
                self.count += max(0, len(n.values) - 1)
            self.generic_visit(n)

        def visit_Match(self, n: ast.AST):  # type: ignore[no-redef]
            if hasattr(ast, 'Match') and isinstance(n, getattr(ast, 'Match')):
                cases = getattr(n, 'cases', [])
                self.count += len(cases)
            self.generic_visit(n)

        def visit_FunctionDef(self, n: ast.FunctionDef):
            # do not traverse into nested function/class defs for this scope
            return

        def visit_AsyncFunctionDef(self, n: ast.AsyncFunctionDef):
            return

        def visit_ClassDef(self, n: ast.ClassDef):
            return

    v = V()
    v.visit(node)
    c += v.count
    return c


def cognitive_complexity(node: ast.AST) -> int:
    def block(stmts: Iterable[ast.stmt], nesting: int) -> int:
        total = 0
        for s in stmts:
            if isinstance(s, ast.If):
                # if ... elif ... else chain handling
                cur = s
                first = True
                while True:
                    if first:
                        total_nonlocal = 1 + nesting
                        total += total_nonlocal
                        total += block(cur.body, nesting + 1)
                        first = False
                    else:
                        # elif: add 1, do not increase nesting level
                        total += 1
                        total += block(cur.body, nesting + 1)
                    # chain or else
                    if cur.orelse and len(cur.orelse) == 1 and isinstance(cur.orelse[0], ast.If):
                        cur = cur.orelse[0]
                        continue
                    else:
                        if cur.orelse:
                            total += block(cur.orelse, nesting + 1)
                        break
                continue
            if isinstance(s, (ast.For, ast.AsyncFor, ast.While)):
                total += 1 + nesting
                total += block(s.body, nesting + 1)
                if getattr(s, 'orelse', None):
                    total += block(s.orelse, nesting + 1)
                continue
            if isinstance(s, ast.Try):
                total += 1 + nesting
                total += block(s.body, nesting + 1)
                for h in s.handlers:
                    total += 1 + nesting
                    total += block(h.body, nesting + 1)
                if s.orelse:
                    total += block(s.orelse, nesting + 1)
                if s.finalbody:
                    total += block(s.finalbody, nesting + 1)
                continue
            # avoid traversing nested defs
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            # generic walk for remaining statements (no additional cognitive points)
            for child in ast.iter_child_nodes(s):
                if isinstance(child, ast.stmt):
                    total += block([child], nesting)
        return total

    return block(getattr(node, 'body', []), 0)


# ---------------- data structures ----------------


@dataclass
class FunctionMetrics:
    qualname: str
    lineno: int
    end_lineno: int
    lines: int
    max_nesting_depth: int
    max_inner_block_lines: int
    cyclomatic: int
    cognitive: int
    is_method: bool
    is_async: bool
    class_name: Optional[str] = None

    @property
    def scope_lines(self) -> int:
        return self.lines


@dataclass
class ClassMetrics:
    name: str
    lineno: int
    end_lineno: int
    lines: int
    num_methods: int
    methods: List[FunctionMetrics]
    cyclomatic_sum: int
    cognitive_sum: int

    @property
    def scope_lines(self) -> int:
        return self.lines


@dataclass
class ModuleMetrics:
    path: str
    total_lines: int
    num_classes: int
    num_functions: int
    num_methods: int
    max_nesting_depth: int
    max_scope_lines: int
    classes: List[ClassMetrics]
    functions: List[FunctionMetrics]
    cyclomatic_sum: int
    cognitive_sum: int


@dataclass
class ProjectSummary:
    files_analyzed: int
    total_lines: int
    total_modules: int
    total_classes: int
    total_functions: int
    total_methods: int
    project_max_nesting_depth: int
    project_max_scope_lines: int
    module_max_nesting: Tuple[str, int]
    module_max_scope: Tuple[str, int]


# ---------------- configuration & rules ----------------

# Typed structures for machine-readable outputs


class Location(TypedDict):
    path: str
    start: int
    end: int


class Subject(TypedDict):
    qualname: str
    kind: Literal["method", "function"]


class ViolationMetrics(TypedDict, total=False):
    max_nesting_depth: int
    scope_lines: int
    max_inner_block_lines: int


class Violation(TypedDict):
    id: Literal["PCX001", "PCX002", "PCX003"]
    title: str
    message: str
    location: Location
    subject: Subject
    metrics: ViolationMetrics
    threshold: int


class FunctionJSON(TypedDict):
    qualname: str
    lineno: int
    end_lineno: int
    lines: int
    max_nesting_depth: int
    max_inner_block_lines: int
    cyclomatic: int
    cognitive: int
    is_method: bool
    is_async: bool
    class_name: Optional[str]
    scope_lines: int


class ClassJSON(TypedDict):
    name: str
    lineno: int
    end_lineno: int
    lines: int
    num_methods: int
    scope_lines: int
    methods: List[FunctionJSON]
    cyclomatic_sum: int
    cognitive_sum: int


class ModuleJSON(TypedDict, total=False):
    path: str
    total_lines: int
    num_classes: int
    num_functions: int
    num_methods: int
    max_nesting_depth: int
    max_scope_lines: int
    classes: List[ClassJSON]
    functions: List[FunctionJSON]
    cyclomatic_sum: int
    cognitive_sum: int


class SummaryJSON(TypedDict):
    files_analyzed: int
    total_lines: int
    total_modules: int
    total_classes: int
    total_functions: int
    total_methods: int
    project_max_nesting_depth: int
    project_max_scope_lines: int
    module_max_nesting: Tuple[str, int]
    module_max_scope: Tuple[str, int]


class OutputJSON(TypedDict, total=False):
    modules: List[ModuleJSON]
    summary: SummaryJSON
    violations: List[Violation]


# Configuration file structures
class ConfigThresholds(TypedDict, total=False):
    max_nesting: Optional[int]
    max_scope: Optional[int]
    max_inner: Optional[int]


class ConfigJSON(TypedDict, total=False):
    thresholds: ConfigThresholds
    exclude_dirs: List[str]
    include_hidden: bool


@dataclass
class Thresholds:
    max_nesting: Optional[int] = 4
    max_scope: Optional[int] = 200
    max_inner: Optional[int] = 80


def load_config(config_path: Optional[Path]) -> ConfigJSON:
    cfg: ConfigJSON = cast(ConfigJSON, {})
    p = None
    if config_path:
        p = config_path
    else:
        default = Path(".").resolve() / ".pycpx.json"
        if default.exists():
            p = default
    if p and p.exists():
        try:
            cfg = cast(ConfigJSON, json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            cfg = cast(ConfigJSON, {})
    return cfg


def merge_thresholds(cfg: ConfigJSON, args: argparse.Namespace) -> Thresholds:
    t_cfg: ConfigThresholds = cast(ConfigThresholds, cfg.get("thresholds", {}))

    def coerce(v):
        if v is None:
            return None
        try:
            return int(v)
        except Exception:
            return None

    t = Thresholds(
        max_nesting=coerce(t_cfg.get("max_nesting", 4)),
        max_scope=coerce(t_cfg.get("max_scope", 200)),
        max_inner=coerce(t_cfg.get("max_inner", 80)),
    )
    if getattr(args, "max_nesting", None) is not None:
        t.max_nesting = args.max_nesting
    if getattr(args, "max_scope", None) is not None:
        t.max_scope = args.max_scope
    if getattr(args, "max_inner", None) is not None:
        t.max_inner = args.max_inner
    return t


def merge_excludes(
    cfg: ConfigJSON, args: argparse.Namespace
) -> Tuple[Optional[List[str]], Optional[bool]]:
    exclude_dirs_cfg = None
    include_hidden_cfg = None
    if isinstance(cfg.get("exclude_dirs"), list):
        exclude_dirs_cfg = [str(x) for x in cast(List[Any], cfg["exclude_dirs"])]
    if "include_hidden" in cfg:
        include_hidden_cfg = bool(cast(Any, cfg["include_hidden"]))
    exclude_dirs = exclude_dirs_cfg or None
    if args.exclude_dir:
        exclude_dirs = (exclude_dirs or []) + args.exclude_dir
    include_hidden = include_hidden_cfg
    if args.include_hidden:
        include_hidden = True
    return exclude_dirs, include_hidden


def rule_enabled(v: Optional[int]) -> bool:
    return v is not None and v >= 0


def _violations_for_callable(
    module_path: str, f: "FunctionMetrics", t: Thresholds
) -> Iterable[Violation]:
    if (
        rule_enabled(t.max_nesting)
        and f.max_nesting_depth is not None
        and f.max_nesting_depth > t.max_nesting
    ):
        yield {
            "id": "PCX001",
            "title": "Max nesting depth exceeded",
            "message": f"{f.qualname}: nesting depth {f.max_nesting_depth} > {t.max_nesting}",
            "location": {"path": module_path, "start": f.lineno, "end": f.end_lineno},
            "subject": {
                "qualname": f.qualname,
                "kind": "method" if f.is_method else "function",
            },
            "metrics": {"max_nesting_depth": f.max_nesting_depth},
            "threshold": t.max_nesting,
        }
    if (
        rule_enabled(t.max_scope)
        and f.scope_lines is not None
        and f.scope_lines > t.max_scope
    ):
        yield {
            "id": "PCX002",
            "title": "Max scope lines exceeded",
            "message": f"{f.qualname}: scope lines {f.scope_lines} > {t.max_scope}",
            "location": {"path": module_path, "start": f.lineno, "end": f.end_lineno},
            "subject": {
                "qualname": f.qualname,
                "kind": "method" if f.is_method else "function",
            },
            "metrics": {"scope_lines": f.scope_lines},
            "threshold": t.max_scope,
        }
    if (
        rule_enabled(t.max_inner)
        and f.max_inner_block_lines is not None
        and f.max_inner_block_lines > t.max_inner
    ):
        yield {
            "id": "PCX003",
            "title": "Max inner block lines exceeded",
            "message": f"{f.qualname}: inner block lines {f.max_inner_block_lines} > {t.max_inner}",
            "location": {"path": module_path, "start": f.lineno, "end": f.end_lineno},
            "subject": {
                "qualname": f.qualname,
                "kind": "method" if f.is_method else "function",
            },
            "metrics": {"max_inner_block_lines": f.max_inner_block_lines},
            "threshold": t.max_inner,
        }
    return []


def build_violations(
    mods: List["ModuleMetrics"], thresholds: Thresholds
) -> List[Violation]:
    violations: List[Violation] = []
    for m in mods:
        for f in m.functions:
            violations += list(_violations_for_callable(m.path, f, thresholds))
        for c in m.classes:
            for f in c.methods:
                violations += list(_violations_for_callable(m.path, f, thresholds))
    return violations


# ---------------- analyzer ----------------


class Analyzer(ast.NodeVisitor):
    def __init__(self, source: str):
        self.source = source
        self.classes: List[ClassMetrics] = []
        self.functions: List[FunctionMetrics] = []
        self.methods: List[FunctionMetrics] = []
        self._class_stack: List[str] = []

    def _qual(self, name: str) -> str:
        return ".".join(self._class_stack + [name]) if self._class_stack else name

    def visit_FunctionDef(self, node: ast.FunctionDef):
        lineno, end = node_span(node, self.source)
        lines = end - lineno + 1
        max_nd = max_nesting_depth_in_body(node.body)
        mx_blk = max_inner_block_lines(node, self.source)
        cyc = cyclomatic_complexity(node)
        cog = cognitive_complexity(node)
        fm = FunctionMetrics(
            qualname=self._qual(node.name),
            lineno=lineno,
            end_lineno=end,
            lines=lines,
            max_nesting_depth=max_nd,
            max_inner_block_lines=mx_blk,
            cyclomatic=cyc,
            cognitive=cog,
            is_method=bool(self._class_stack),
            is_async=False,
            class_name=self._class_stack[-1] if self._class_stack else None,
        )
        if self._class_stack:
            self.methods.append(fm)
        else:
            self.functions.append(fm)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        lineno, end = node_span(node, self.source)
        lines = end - lineno + 1
        max_nd = max_nesting_depth_in_body(node.body)
        mx_blk = max_inner_block_lines(node, self.source)
        cyc = cyclomatic_complexity(node)
        cog = cognitive_complexity(node)
        fm = FunctionMetrics(
            qualname=self._qual(node.name),
            lineno=lineno,
            end_lineno=end,
            lines=lines,
            max_nesting_depth=max_nd,
            max_inner_block_lines=mx_blk,
            cyclomatic=cyc,
            cognitive=cog,
            is_method=bool(self._class_stack),
            is_async=True,
            class_name=self._class_stack[-1] if self._class_stack else None,
        )
        if self._class_stack:
            self.methods.append(fm)
        else:
            self.functions.append(fm)
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef):
        lineno, end = node_span(node, self.source)
        lines = end - lineno + 1
        self._class_stack.append(node.name)
        pre_methods_len = len(self.methods)
        self.generic_visit(node)
        class_methods = [
            m for m in self.methods[pre_methods_len:] if m.class_name == node.name
        ]
        cm = ClassMetrics(
            node.name,
            lineno,
            end,
            lines,
            len(class_methods),
            class_methods,
            sum(m.cyclomatic for m in class_methods),
            sum(m.cognitive for m in class_methods),
        )
        self.classes.append(cm)
        self._class_stack.pop()


# ---------------- per-file & project ----------------


def analyze_module(path: Path) -> Optional[ModuleMetrics]:
    try:
        source = path.read_text(encoding="utf-8")
    except Exception:
        return None
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError:
        return None

    analyzer = Analyzer(source)
    analyzer.visit(tree)

    module_lines = len(source.splitlines())
    module_max_nd = max(
        max_nesting_depth_in_body(getattr(tree, "body", [])),
        max((f.max_nesting_depth for f in analyzer.functions), default=0),
        max((m.max_nesting_depth for m in analyzer.methods), default=0),
    )
    scopes_lines = [c.scope_lines for c in analyzer.classes] + [
        f.scope_lines for f in analyzer.functions + analyzer.methods
    ]
    max_scope_lines = max(scopes_lines) if scopes_lines else 0

    return ModuleMetrics(
        str(path),
        module_lines,
        len(analyzer.classes),
        len(analyzer.functions),
        len(analyzer.methods),
        module_max_nd,
        max_scope_lines,
        analyzer.classes,
        analyzer.functions,
        sum(f.cyclomatic for f in analyzer.functions) + sum(m.cyclomatic for m in analyzer.methods),
        sum(f.cognitive for f in analyzer.functions) + sum(m.cognitive for m in analyzer.methods),
    )


def iter_python_files(
    root: Path, include_hidden: bool = False, exclude_dirs: Optional[List[str]] = None
):
    if exclude_dirs is None:
        exclude_dirs = [
            ".git",
            ".hg",
            ".svn",
            "__pycache__",
            "site-packages",
            "dist",
            "build",
            ".venv",
            "venv",
            ".mypy_cache",
            ".pytest_cache",
        ]
    for p in root.rglob("*.py"):
        parts = p.parts
        if not include_hidden and any(part.startswith(".") for part in parts):
            pass
        if any(seg in exclude_dirs for seg in parts):
            continue
        yield p


def summarize_project(mods: List[ModuleMetrics]) -> ProjectSummary:
    files_analyzed = len(mods)
    total_lines = sum(m.total_lines for m in mods)
    total_classes = sum(m.num_classes for m in mods)
    total_functions = sum(m.num_functions for m in mods)
    total_methods = sum(m.num_methods for m in mods)
    project_max_nd = max((m.max_nesting_depth for m in mods), default=0)
    m_nd = max(mods, key=lambda m: m.max_nesting_depth, default=None)
    project_max_scope = max((m.max_scope_lines for m in mods), default=0)
    m_scope = max(mods, key=lambda m: m.max_scope_lines, default=None)
    return ProjectSummary(
        files_analyzed,
        total_lines,
        files_analyzed,
        total_classes,
        total_functions,
        total_methods,
        project_max_nd,
        project_max_scope,
        (m_nd.path, m_nd.max_nesting_depth) if m_nd else ("", 0),
        (m_scope.path, m_scope.max_scope_lines) if m_scope else ("", 0),
    )


# ---------------- formatting ----------------


def _format_table(headers: List[str], rows: List[List[str]]) -> str:
    widths = [
        max(len(h), *(len(r[i]) for r in rows or [[]])) for i, h in enumerate(headers)
    ]

    def fmt_row(cols):
        return " | ".join(c.ljust(widths[i]) for i, c in enumerate(cols))

    line = "-+-".join("-" * w for w in widths)
    out = [fmt_row(headers), line]
    out += [fmt_row(r) for r in rows]
    return "\n".join(out)


def format_module_table(mods: List[ModuleMetrics]) -> str:
    headers = [
        "Module",
        "Lines",
        "Classes",
        "Functions",
        "Methods",
        "MaxNest",
        "MaxScopeLines",
        "CycloSum",
        "CognSum",
    ]
    rows = [
        [
            m.path,
            str(m.total_lines),
            str(m.num_classes),
            str(m.num_functions),
            str(m.num_methods),
            str(m.max_nesting_depth),
            str(m.max_scope_lines),
            str(m.cyclomatic_sum),
            str(m.cognitive_sum),
        ]
        for m in mods
    ]
    return _format_table(headers, rows)


def format_class_table(mods: List[ModuleMetrics]) -> str:
    headers = [
        "Module",
        "Class",
        "LineStart",
        "LineEnd",
        "ScopeLines",
        "Methods",
        "CycloSum",
        "CognSum",
    ]
    rows: List[List[str]] = []
    for m in mods:
        for c in m.classes:
            rows.append(
                [
                    m.path,
                    c.name,
                    str(c.lineno),
                    str(c.end_lineno),
                    str(c.scope_lines),
                    str(c.num_methods),
                    str(c.cyclomatic_sum),
                    str(c.cognitive_sum),
                ]
            )
    return _format_table(headers, rows)


def format_method_table(mods: List[ModuleMetrics]) -> str:
    headers = [
        "Module",
        "QualName",
        "LineStart",
        "LineEnd",
        "ScopeLines",
        "MaxNest",
        "MaxInnerBlock",
        "Cyclo",
        "Cogn",
    ]
    rows: List[List[str]] = []
    for m in mods:
        for f in m.functions:
            rows.append(
                [
                    m.path,
                    f.qualname,
                    str(f.lineno),
                    str(f.end_lineno),
                    str(f.scope_lines),
                    str(f.max_nesting_depth),
                    str(f.max_inner_block_lines),
                    str(f.cyclomatic),
                    str(f.cognitive),
                ]
            )
        for c in m.classes:
            for f in c.methods:
                rows.append(
                    [
                        m.path,
                        f.qualname,
                        str(f.lineno),
                        str(f.end_lineno),
                        str(f.scope_lines),
                        str(f.max_nesting_depth),
                        str(f.max_inner_block_lines),
                        str(f.cyclomatic),
                        str(f.cognitive),
                    ]
                )
    return _format_table(headers, rows)


def format_violations_table(violations: List[Violation]) -> str:
    headers = [
        "Rule",
        "Module",
        "QualName",
        "LineStart",
        "LineEnd",
        "Value",
        "Threshold",
    ]
    rows: List[List[str]] = []
    for v in violations:
        rule = v.get("id", "")
        module = v.get("location", {}).get("path", "")
        qual = v.get("subject", {}).get("qualname", "")
        start = str(v.get("location", {}).get("start", ""))
        end = str(v.get("location", {}).get("end", ""))
        val = ""
        if rule == "PCX001":
            val = str(v.get("metrics", {}).get("max_nesting_depth", ""))
        elif rule == "PCX002":
            val = str(v.get("metrics", {}).get("scope_lines", ""))
        elif rule == "PCX003":
            val = str(v.get("metrics", {}).get("max_inner_block_lines", ""))
        thr = str(v.get("threshold", ""))
        rows.append([rule, module, qual, start, end, val, thr])
    return _format_table(headers, rows)


def to_jsonable(
    mods: List[ModuleMetrics],
    include_details: bool,
    violations: Optional[List[Violation]] = None,
) -> OutputJSON:
    out = []
    for m in mods:
        d: ModuleJSON = {
            "path": m.path,
            "total_lines": m.total_lines,
            "num_classes": m.num_classes,
            "num_functions": m.num_functions,
            "num_methods": m.num_methods,
            "max_nesting_depth": m.max_nesting_depth,
            "max_scope_lines": m.max_scope_lines,
            "cyclomatic_sum": m.cyclomatic_sum,
            "cognitive_sum": m.cognitive_sum,
        }
        if include_details:
            d["classes"] = [  # type: ignore[index]
                {
                    **asdict(c),
                    "scope_lines": c.scope_lines,
                    "cyclomatic_sum": c.cyclomatic_sum,
                    "cognitive_sum": c.cognitive_sum,
                    "methods": [
                        {
                            **asdict(f),
                            "scope_lines": f.scope_lines,
                            "cyclomatic": f.cyclomatic,
                            "cognitive": f.cognitive,
                        }
                        for f in c.methods
                    ],
                }
                for c in m.classes
            ]
            d["functions"] = [  # type: ignore[index]
                {
                    **asdict(f),
                    "scope_lines": f.scope_lines,
                    "cyclomatic": f.cyclomatic,
                    "cognitive": f.cognitive,
                }
                for f in m.functions
            ]
        out.append(d)
    summary = summarize_project(mods)
    res: OutputJSON = {"modules": out, "summary": asdict(summary)}  # type: ignore[arg-type]
    if violations is not None:
        res["violations"] = violations
    return res


# ---------------- CLI ----------------


def run_cli():
    ap = argparse.ArgumentParser(description="PyCpx: Python code complexity analyzer")
    ap.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Root directory or a Python file (default: current directory)",
    )
    ap.add_argument(
        "--json", dest="json_out", action="store_true", help="Print JSON output"
    )
    ap.add_argument(
        "--details",
        action="store_true",
        help="Include detailed per-class/method/function info in JSON",
    )
    ap.add_argument("--by-class", action="store_true", help="Print per-class table")
    ap.add_argument("--by-method", action="store_true", help="Print per-method table")
    ap.add_argument(
        "--include-hidden",
        action="store_true",
        help="Include hidden files and directories",
    )
    ap.add_argument(
        "--exclude-dir",
        action="append",
        default=None,
        help="Directory name to exclude (can be repeated)",
    )
    ap.add_argument("--config", type=str, help="Path to .pycpx.json config file")
    ap.add_argument(
        "--max-nesting",
        type=int,
        help="Override threshold for max nesting depth (None disables)",
    )
    ap.add_argument(
        "--max-scope",
        type=int,
        help="Override threshold for max scope lines (None disables)",
    )
    ap.add_argument(
        "--max-inner",
        type=int,
        help="Override threshold for max inner block lines (None disables)",
    )
    ap.add_argument("--version", action="store_true", help="Show PyCpx version")
    args = ap.parse_args()

    if args.version:
        print("PyCpx 1.0.0")
        return

    # Load configuration
    cfg = load_config(Path(args.config) if args.config else None)

    # Resolve excludes and include_hidden
    exclude_dirs, include_hidden_cfg = merge_excludes(cfg, args)

    root = Path(args.path)
    if root.is_file() and root.suffix == ".py":
        files = [root]
    else:
        include_hidden_effective = args.include_hidden or bool(include_hidden_cfg)
        files = list(
            iter_python_files(
                root,
                include_hidden=include_hidden_effective,
                exclude_dirs=exclude_dirs,
            )
        )

    modules: List[ModuleMetrics] = []
    for p in files:
        mm = analyze_module(p)
        if mm is not None:
            modules.append(mm)

    if not modules:
        print("No Python files analyzed.")
        return

    # CSV output option removed per specification

    # Build violations according to thresholds
    thresholds = merge_thresholds(cfg, args)
    violations = build_violations(modules, thresholds)

    if args.json_out:
        data = to_jsonable(modules, include_details=args.details, violations=violations)
        print(json.dumps(data, ensure_ascii=False, indent=2))
        if violations:
            sys.exit(2)
        return

    print(format_module_table(modules))
    if args.by_class:
        print("\nPer-Class:")
        print(format_class_table(modules))
    if args.by_method:
        print("\nPer-Method:")
        print(format_method_table(modules))

    summary = summarize_project(modules)
    print("\nProject summary:")
    print(f"  files_analyzed: {summary.files_analyzed}")
    print(f"  total_lines: {summary.total_lines}")
    print(f"  total_modules: {summary.total_modules}")
    print(f"  total_classes: {summary.total_classes}")
    print(f"  total_functions: {summary.total_functions}")
    print(f"  total_methods: {summary.total_methods}")
    print(
        f"  project_max_nesting_depth: {summary.project_max_nesting_depth} (in {summary.module_max_nesting[0]})"
    )
    print(
        f"  project_max_scope_lines: {summary.project_max_scope_lines} (in {summary.module_max_scope[0]})"
    )

    if violations:
        print("\nViolations:")
        print(format_violations_table(violations))
        sys.exit(2)


if __name__ == "__main__":
    run_cli()
