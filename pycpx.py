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

from pathlib import Path
import ast
import argparse
import json
from dataclasses import dataclass, asdict
from typing import List, Optional, Tuple, Iterable, Dict, Any, Union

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
            return 1 + max((max_nesting_depth_in_body(b) for b in bodies if b), default=0)
        if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
            bodies = [stmt.body, stmt.orelse]
            return 1 + max((max_nesting_depth_in_body(b) for b in bodies if b), default=0)
        if isinstance(stmt, (ast.With, ast.AsyncWith)):
            return 1 + max_nesting_depth_in_body(stmt.body)
        if isinstance(stmt, ast.Try):
            parts: List[List[ast.stmt]] = [stmt.body, stmt.finalbody, stmt.orelse]
            parts += [h.body for h in stmt.handlers]
            return 1 + max((max_nesting_depth_in_body(p) for p in parts if p), default=0)
        if hasattr(ast, "Match") and isinstance(stmt, ast.Match):
            return 1 + max((max_nesting_depth_in_body(c.body) for c in stmt.cases if c.body), default=0)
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
    ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try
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

# ---------------- data structures ----------------

@dataclass
class FunctionMetrics:
    qualname: str
    lineno: int
    end_lineno: int
    lines: int
    max_nesting_depth: int
    max_inner_block_lines: int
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
        fm = FunctionMetrics(
            qualname=self._qual(node.name),
            lineno=lineno,
            end_lineno=end,
            lines=lines,
            max_nesting_depth=max_nd,
            max_inner_block_lines=mx_blk,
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
        fm = FunctionMetrics(
            qualname=self._qual(node.name),
            lineno=lineno,
            end_lineno=end,
            lines=lines,
            max_nesting_depth=max_nd,
            max_inner_block_lines=mx_blk,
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
        class_methods = [m for m in self.methods[pre_methods_len:] if m.class_name == node.name]
        cm = ClassMetrics(node.name, lineno, end, lines, len(class_methods), class_methods)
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
    scopes_lines = [c.scope_lines for c in analyzer.classes] + [f.scope_lines for f in analyzer.functions + analyzer.methods]
    max_scope_lines = max(scopes_lines) if scopes_lines else 0

    return ModuleMetrics(str(path), module_lines, len(analyzer.classes), len(analyzer.functions), len(analyzer.methods), module_max_nd, max_scope_lines, analyzer.classes, analyzer.functions)

def iter_python_files(root: Path, include_hidden: bool = False, exclude_dirs: Optional[List[str]] = None):
    if exclude_dirs is None:
        exclude_dirs = [".git", ".hg", ".svn", "__pycache__", "site-packages", "dist", "build", ".venv", "venv", ".mypy_cache", ".pytest_cache"]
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
    return ProjectSummary(files_analyzed, total_lines, files_analyzed, total_classes, total_functions, total_methods, project_max_nd, project_max_scope, (m_nd.path, m_nd.max_nesting_depth) if m_nd else ("", 0), (m_scope.path, m_scope.max_scope_lines) if m_scope else ("", 0))

# ---------------- formatting ----------------

def _format_table(headers: List[str], rows: List[List[str]]) -> str:
    widths = [max(len(h), *(len(r[i]) for r in rows or [[]])) for i, h in enumerate(headers)]
    def fmt_row(cols):
        return " | ".join(c.ljust(widths[i]) for i, c in enumerate(cols))
    line = "-+-".join("-" * w for w in widths)
    out = [fmt_row(headers), line]
    out += [fmt_row(r) for r in rows]
    return "\n".join(out)

def format_module_table(mods: List[ModuleMetrics]) -> str:
    headers = ["Module", "Lines", "Classes", "Functions", "Methods", "MaxNest", "MaxScopeLines"]
    rows = [[m.path, str(m.total_lines), str(m.num_classes), str(m.num_functions), str(m.num_methods), str(m.max_nesting_depth), str(m.max_scope_lines)] for m in mods]
    return _format_table(headers, rows)

def format_class_table(mods: List[ModuleMetrics]) -> str:
    headers = ["Module", "Class", "LineStart", "LineEnd", "ScopeLines", "Methods"]
    rows: List[List[str]] = []
    for m in mods:
        for c in m.classes:
            rows.append([m.path, c.name, str(c.lineno), str(c.end_lineno), str(c.scope_lines), str(c.num_methods)])
    return _format_table(headers, rows)

def format_method_table(mods: List[ModuleMetrics]) -> str:
    headers = ["Module", "QualName", "LineStart", "LineEnd", "ScopeLines", "MaxNest", "MaxInnerBlock"]
    rows: List[List[str]] = []
    for m in mods:
        for f in m.functions:
            rows.append([m.path, f.qualname, str(f.lineno), str(f.end_lineno), str(f.scope_lines), str(f.max_nesting_depth), str(f.max_inner_block_lines)])
        for c in m.classes:
            for f in c.methods:
                rows.append([m.path, f.qualname, str(f.lineno), str(f.end_lineno), str(f.scope_lines), str(f.max_nesting_depth), str(f.max_inner_block_lines)])
    return _format_table(headers, rows)

 

def to_jsonable(mods: List[ModuleMetrics], include_details: bool) -> Dict[str, Any]:
    out = []
    for m in mods:
        d = {"path": m.path, "total_lines": m.total_lines, "num_classes": m.num_classes, "num_functions": m.num_functions, "num_methods": m.num_methods, "max_nesting_depth": m.max_nesting_depth, "max_scope_lines": m.max_scope_lines}
        if include_details:
            d["classes"] = [{
                **asdict(c),
                "scope_lines": c.scope_lines,
                "methods": [{
                    **asdict(f),
                    "scope_lines": f.scope_lines
                } for f in c.methods]
            } for c in m.classes]
            d["functions"] = [{**asdict(f), "scope_lines": f.scope_lines} for f in m.functions]
        out.append(d)
    summary = summarize_project(mods)
    return {"modules": out, "summary": asdict(summary)}

# ---------------- CLI ----------------

def run_cli():
    ap = argparse.ArgumentParser(description="PyCpx: Python code complexity analyzer")
    ap.add_argument("path", nargs="?", default=".", help="Root directory or a Python file (default: current directory)")
    ap.add_argument("--json", dest="json_out", action="store_true", help="Print JSON output")
    ap.add_argument("--details", action="store_true", help="Include detailed per-class/method/function info in JSON")
    ap.add_argument("--by-class", action="store_true", help="Print per-class table")
    ap.add_argument("--by-method", action="store_true", help="Print per-method table")
    ap.add_argument("--include-hidden", action="store_true", help="Include hidden files and directories")
    ap.add_argument("--exclude-dir", action="append", default=None, help="Directory name to exclude (can be repeated)")
    ap.add_argument("--version", action="store_true", help="Show PyCpx version")
    args = ap.parse_args()

    if args.version:
        print("PyCpx 1.0.0")
        return

    root = Path(args.path)
    if root.is_file() and root.suffix == ".py":
        files = [root]
    else:
        files = list(iter_python_files(root, include_hidden=args.include_hidden, exclude_dirs=args.exclude_dir))

    modules: List[ModuleMetrics] = []
    for p in files:
        mm = analyze_module(p)
        if mm is not None:
            modules.append(mm)

    if not modules:
        print("No Python files analyzed.")
        return

    # CSV output option removed per specification

    if args.json_out:
        data = to_jsonable(modules, include_details=args.details)
        print(json.dumps(data, ensure_ascii=False, indent=2))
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
    print(f"  project_max_nesting_depth: {summary.project_max_nesting_depth} (in {summary.module_max_nesting[0]})")
    print(f"  project_max_scope_lines: {summary.project_max_scope_lines} (in {summary.module_max_scope[0]})")

if __name__ == "__main__":
    run_cli()
