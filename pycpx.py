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
from typing import (
    Any,
    Dict,
    Iterable,
    List,
    Literal,
    Optional,
    Tuple,
    TypedDict,
    Union,
    cast,
)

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


def _max_bool_ops_in_expr(node: ast.AST) -> int:
    mx = 0
    for ch in ast.walk(node):
        if isinstance(ch, ast.BoolOp) and isinstance(ch.op, (ast.And, ast.Or)):
            ops = max(0, len(getattr(ch, "values", [])) - 1)
            if ops > mx:
                mx = ops
    return mx


def conditional_branches_count(node: ast.AST) -> int:
    class V(ast.NodeVisitor):
        def __init__(self):
            self.count = 0

        def visit_If(self, n: ast.If):
            # count if + chained elif
            cur = n
            first = True
            while True:
                if first:
                    self.count += 1
                    first = False
                else:
                    # elif counted as 1
                    self.count += 1
                if (
                    cur.orelse
                    and len(cur.orelse) == 1
                    and isinstance(cur.orelse[0], ast.If)
                ):
                    cur = cur.orelse[0]
                    continue
                break
            self.generic_visit(n)

        def visit_IfExp(self, n: ast.IfExp):
            self.count += 1
            self.generic_visit(n)

        def visit_Match(self, n: ast.AST):  # Python 3.10+
            if hasattr(ast, "Match") and isinstance(n, getattr(ast, "Match")):
                cases = getattr(n, "cases", [])
                self.count += len(cases)
            self.generic_visit(n)

    v = V()
    v.visit(node)
    return v.count


def block_count(node: ast.AST) -> int:
    class V(ast.NodeVisitor):
        def __init__(self, root: ast.AST):
            self.root = root
            self.count = 0

        def generic_visit(self, n: ast.AST):
            super().generic_visit(n)

        def visit_If(self, n: ast.If):
            # count this if
            self.count += 1
            # visit children; chained elif are separate ast.If in orelse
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

        def visit_With(self, n: ast.With):
            self.count += 1
            self.generic_visit(n)

        def visit_AsyncWith(self, n: ast.AsyncWith):
            self.count += 1
            self.generic_visit(n)

        def visit_Try(self, n: ast.Try):
            self.count += 1
            self.generic_visit(n)

        def visit_Match(self, n: ast.AST):  # Python 3.10+
            if hasattr(ast, "Match") and isinstance(n, getattr(ast, "Match")):
                self.count += 1
            self.generic_visit(n)

        def visit_FunctionDef(self, n: ast.FunctionDef):
            # Traverse only the root function; skip nested defs
            if n is self.root:
                self.generic_visit(n)
            return

        def visit_AsyncFunctionDef(self, n: ast.AsyncFunctionDef):
            if n is self.root:
                self.generic_visit(n)
            return

        def visit_ClassDef(self, n: ast.ClassDef):
            return

    v = V(node)
    v.visit(node)
    return v.count


# ---------------- data structures ----------------


@dataclass
class FunctionMetrics:
    qualname: str
    lineno: int
    end_lineno: int
    lines: int
    max_nesting_depth: int
    max_inner_block_lines: int
    conditional_branches: int
    max_bool_ops: int
    block_count: int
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
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int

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
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int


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
    kind: Literal["method", "function", "class", "module"]


class ViolationMetrics(TypedDict, total=False):
    max_nesting_depth: int
    scope_lines: int
    max_inner_block_lines: int
    conditional_branches: int
    max_bool_ops: int
    block_count: int
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int


class Violation(TypedDict):
    id: Literal[
        "PCX001",
        "PCX002",
        "PCX003",
        "PCX004",
        "PCX005",
        "PCX006",
        "PCX007",
        "PCX008",
        "PCX009",
        "PCX010",
        "PCX011",
        "PCX012",
    ]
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
    conditional_branches: int
    max_bool_ops: int
    block_count: int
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
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int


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
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int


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
    max_branches: Optional[int]
    max_bool_ops: Optional[int]
    max_blocks: Optional[int]
    max_class_branches_sum: Optional[int]
    max_class_bool_ops_max: Optional[int]
    max_class_blocks_sum: Optional[int]
    max_module_branches_sum: Optional[int]
    max_module_bool_ops_max: Optional[int]
    max_module_blocks_sum: Optional[int]


class ConfigJSON(TypedDict, total=False):
    thresholds: ConfigThresholds
    exclude_dirs: List[str]
    include_hidden: bool


@dataclass
class Thresholds:
    max_nesting: Optional[int] = 4
    max_scope: Optional[int] = 200
    max_inner: Optional[int] = 80
    max_branches: Optional[int] = 8
    max_bool_ops: Optional[int] = 2
    max_blocks: Optional[int] = 12
    # Class/module aggregate thresholds
    max_class_branches_sum: Optional[int] = 30
    max_class_bool_ops_max: Optional[int] = 3
    max_class_blocks_sum: Optional[int] = 40
    max_module_branches_sum: Optional[int] = 120
    max_module_bool_ops_max: Optional[int] = 3
    max_module_blocks_sum: Optional[int] = 200


def load_config(config_path: Optional[Path]) -> ConfigJSON:
    def normalize(obj: Dict[str, Any]) -> ConfigJSON:
        out: ConfigJSON = cast(ConfigJSON, {})
        t = obj.get("thresholds") or {}
        if isinstance(t, dict):
            out["thresholds"] = cast(ConfigThresholds, t)
        if isinstance(obj.get("exclude_dirs"), list):
            out["exclude_dirs"] = [str(x) for x in cast(List[Any], obj["exclude_dirs"])]
        if "include_hidden" in obj:
            out["include_hidden"] = bool(obj["include_hidden"])  # type: ignore[assignment]
        return out

    # Explicit path handling
    if config_path:
        p = config_path
        if p.suffix.lower() == ".json" and p.exists():
            try:
                return normalize(
                    cast(Dict[str, Any], json.loads(p.read_text(encoding="utf-8")))
                )
            except Exception:
                return cast(ConfigJSON, {})
        if p.suffix.lower() == ".toml" and p.exists():
            try:
                if sys.version_info >= (3, 11):
                    import tomllib  # type: ignore[attr-defined]

                    data = tomllib.loads(p.read_text(encoding="utf-8"))
                    tool = cast(Dict[str, Any], data.get("tool") or {})
                    section = cast(Dict[str, Any], tool.get("pycpx") or {})
                    return normalize(section)
            except Exception:
                return cast(ConfigJSON, {})
        return cast(ConfigJSON, {})

    # Default search: .pycpx.json then pyproject.toml
    cwd = Path(".").resolve()
    json_path = cwd / ".pycpx.json"
    if json_path.exists():
        try:
            return normalize(
                cast(Dict[str, Any], json.loads(json_path.read_text(encoding="utf-8")))
            )
        except Exception:
            return cast(ConfigJSON, {})
    pyproj = cwd / "pyproject.toml"
    if pyproj.exists() and sys.version_info >= (3, 11):
        try:
            import tomllib  # type: ignore[attr-defined]

            data = tomllib.loads(pyproj.read_text(encoding="utf-8"))
            tool = cast(Dict[str, Any], data.get("tool") or {})
            section = cast(Dict[str, Any], tool.get("pycpx") or {})
            return normalize(section)
        except Exception:
            return cast(ConfigJSON, {})
    return cast(ConfigJSON, {})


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
        max_branches=coerce(t_cfg.get("max_branches", 8)),
        max_bool_ops=coerce(t_cfg.get("max_bool_ops", 2)),
        max_blocks=coerce(t_cfg.get("max_blocks", 12)),
        max_class_branches_sum=coerce(t_cfg.get("max_class_branches_sum", 30)),
        max_class_bool_ops_max=coerce(t_cfg.get("max_class_bool_ops_max", 3)),
        max_class_blocks_sum=coerce(t_cfg.get("max_class_blocks_sum", 40)),
        max_module_branches_sum=coerce(t_cfg.get("max_module_branches_sum", 120)),
        max_module_bool_ops_max=coerce(t_cfg.get("max_module_bool_ops_max", 3)),
        max_module_blocks_sum=coerce(t_cfg.get("max_module_blocks_sum", 200)),
    )
    if getattr(args, "max_nesting", None) is not None:
        t.max_nesting = args.max_nesting
    if getattr(args, "max_scope", None) is not None:
        t.max_scope = args.max_scope
    if getattr(args, "max_inner", None) is not None:
        t.max_inner = args.max_inner
    if getattr(args, "max_branches", None) is not None:
        t.max_branches = args.max_branches
    if getattr(args, "max_bool_ops", None) is not None:
        t.max_bool_ops = args.max_bool_ops
    if getattr(args, "max_blocks", None) is not None:
        t.max_blocks = args.max_blocks
    # Class/module overrides
    if getattr(args, "max_class_branches", None) is not None:
        t.max_class_branches_sum = args.max_class_branches
    if getattr(args, "max_class_bool_ops", None) is not None:
        t.max_class_bool_ops_max = args.max_class_bool_ops
    if getattr(args, "max_class_blocks", None) is not None:
        t.max_class_blocks_sum = args.max_class_blocks
    if getattr(args, "max_module_branches", None) is not None:
        t.max_module_branches_sum = args.max_module_branches
    if getattr(args, "max_module_bool_ops", None) is not None:
        t.max_module_bool_ops_max = args.max_module_bool_ops
    if getattr(args, "max_module_blocks", None) is not None:
        t.max_module_blocks_sum = args.max_module_blocks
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
    if (
        rule_enabled(t.max_branches)
        and f.conditional_branches is not None
        and f.conditional_branches > t.max_branches
    ):
        yield {
            "id": "PCX004",
            "title": "Max conditional branches exceeded",
            "message": f"{f.qualname}: conditional branches {f.conditional_branches} > {t.max_branches}",
            "location": {"path": module_path, "start": f.lineno, "end": f.end_lineno},
            "subject": {
                "qualname": f.qualname,
                "kind": "method" if f.is_method else "function",
            },
            "metrics": {"conditional_branches": f.conditional_branches},
            "threshold": t.max_branches,  # type: ignore[arg-type]
        }
    if (
        rule_enabled(t.max_bool_ops)
        and f.max_bool_ops is not None
        and f.max_bool_ops > t.max_bool_ops
    ):
        yield {
            "id": "PCX005",
            "title": "Max boolean operators in expression exceeded",
            "message": f"{f.qualname}: max boolean ops {f.max_bool_ops} > {t.max_bool_ops}",
            "location": {"path": module_path, "start": f.lineno, "end": f.end_lineno},
            "subject": {
                "qualname": f.qualname,
                "kind": "method" if f.is_method else "function",
            },
            "metrics": {"max_bool_ops": f.max_bool_ops},
            "threshold": t.max_bool_ops,  # type: ignore[arg-type]
        }
    if (
        rule_enabled(t.max_blocks)
        and f.block_count is not None
        and f.block_count > t.max_blocks
    ):
        yield {
            "id": "PCX006",
            "title": "Max blocks exceeded",
            "message": f"{f.qualname}: blocks {f.block_count} > {t.max_blocks}",
            "location": {"path": module_path, "start": f.lineno, "end": f.end_lineno},
            "subject": {
                "qualname": f.qualname,
                "kind": "method" if f.is_method else "function",
            },
            "metrics": {"block_count": f.block_count},
            "threshold": t.max_blocks,  # type: ignore[arg-type]
        }
    return


def _violations_for_class(
    module_path: str, c: "ClassMetrics", t: Thresholds
) -> Iterable[Violation]:
    # PCX007: Class Branch Sum
    if (
        rule_enabled(t.max_class_branches_sum)
        and c.conditional_branches_sum > t.max_class_branches_sum
    ):  # type: ignore[operator]
        yield {
            "id": "PCX007",
            "title": "Max class branch sum exceeded",
            "message": f"{c.name}: branch sum {c.conditional_branches_sum} > {t.max_class_branches_sum}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": "class"},
            "metrics": {"conditional_branches_sum": c.conditional_branches_sum},
            "threshold": int(t.max_class_branches_sum or 0),
        }
    # PCX008: Class Max Bool Ops
    if (
        rule_enabled(t.max_class_bool_ops_max)
        and c.max_bool_ops_max > t.max_class_bool_ops_max
    ):  # type: ignore[operator]
        yield {
            "id": "PCX008",
            "title": "Max class boolean operators exceeded",
            "message": f"{c.name}: max boolean ops {c.max_bool_ops_max} > {t.max_class_bool_ops_max}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": "class"},
            "metrics": {"max_bool_ops_max": c.max_bool_ops_max},
            "threshold": int(t.max_class_bool_ops_max or 0),
        }
    # PCX009: Class Block Sum
    if (
        rule_enabled(t.max_class_blocks_sum)
        and c.block_count_sum > t.max_class_blocks_sum
    ):  # type: ignore[operator]
        yield {
            "id": "PCX009",
            "title": "Max class block sum exceeded",
            "message": f"{c.name}: block sum {c.block_count_sum} > {t.max_class_blocks_sum}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": "class"},
            "metrics": {"block_count_sum": c.block_count_sum},
            "threshold": int(t.max_class_blocks_sum or 0),
        }
    return


def _violations_for_module(m: "ModuleMetrics", t: Thresholds) -> Iterable[Violation]:
    # PCX010: Module Branch Sum
    if (
        rule_enabled(t.max_module_branches_sum)
        and m.conditional_branches_sum > t.max_module_branches_sum
    ):  # type: ignore[operator]
        yield {
            "id": "PCX010",
            "title": "Max module branch sum exceeded",
            "message": f"{m.path}: branch sum {m.conditional_branches_sum} > {t.max_module_branches_sum}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": "module"},
            "metrics": {"conditional_branches_sum": m.conditional_branches_sum},
            "threshold": int(t.max_module_branches_sum or 0),
        }
    # PCX011: Module Max Bool Ops
    if (
        rule_enabled(t.max_module_bool_ops_max)
        and m.max_bool_ops_max > t.max_module_bool_ops_max
    ):  # type: ignore[operator]
        yield {
            "id": "PCX011",
            "title": "Max module boolean operators exceeded",
            "message": f"{m.path}: max boolean ops {m.max_bool_ops_max} > {t.max_module_bool_ops_max}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": "module"},
            "metrics": {"max_bool_ops_max": m.max_bool_ops_max},
            "threshold": int(t.max_module_bool_ops_max or 0),
        }
    # PCX012: Module Block Sum
    if (
        rule_enabled(t.max_module_blocks_sum)
        and m.block_count_sum > t.max_module_blocks_sum
    ):  # type: ignore[operator]
        yield {
            "id": "PCX012",
            "title": "Max module block sum exceeded",
            "message": f"{m.path}: block sum {m.block_count_sum} > {t.max_module_blocks_sum}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": "module"},
            "metrics": {"block_count_sum": m.block_count_sum},
            "threshold": int(t.max_module_blocks_sum or 0),
        }
    return


def build_violations(
    mods: List["ModuleMetrics"], thresholds: Thresholds
) -> List[Violation]:
    violations: List[Violation] = []
    for m in mods:
        # function-level
        for f in m.functions:
            violations += list(_violations_for_callable(m.path, f, thresholds))
        for c in m.classes:
            for f in c.methods:
                violations += list(_violations_for_callable(m.path, f, thresholds))
        # class aggregate
        for c in m.classes:
            violations += list(_violations_for_class(m.path, c, thresholds))
        # module aggregate
        violations += list(_violations_for_module(m, thresholds))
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
        cond = conditional_branches_count(node)
        max_bool = _max_bool_ops_in_expr(node)
        fm = FunctionMetrics(
            qualname=self._qual(node.name),
            lineno=lineno,
            end_lineno=end,
            lines=lines,
            max_nesting_depth=max_nd,
            max_inner_block_lines=mx_blk,
            conditional_branches=cond,
            max_bool_ops=max_bool,
            block_count=block_count(node),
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
        cond = conditional_branches_count(node)
        max_bool = _max_bool_ops_in_expr(node)
        fm = FunctionMetrics(
            qualname=self._qual(node.name),
            lineno=lineno,
            end_lineno=end,
            lines=lines,
            max_nesting_depth=max_nd,
            max_inner_block_lines=mx_blk,
            conditional_branches=cond,
            max_bool_ops=max_bool,
            block_count=block_count(node),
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
            sum(m.conditional_branches for m in class_methods),
            max((m.max_bool_ops for m in class_methods), default=0),
            sum(m.block_count for m in class_methods),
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
        sum(f.conditional_branches for f in analyzer.functions)
        + sum(m.conditional_branches for m in analyzer.methods),
        max(
            [0]
            + [f.max_bool_ops for f in analyzer.functions]
            + [m.max_bool_ops for m in analyzer.methods]
        ),
        sum(f.block_count for f in analyzer.functions)
        + sum(m.block_count for m in analyzer.methods),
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
            continue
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
        "BranchSum",
        "MaxBoolOps",
        "BlockSum",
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
            str(m.conditional_branches_sum),
            str(m.max_bool_ops_max),
            str(m.block_count_sum),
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
        "BranchSum",
        "MaxBoolOps",
        "BlockSum",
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
                    str(c.conditional_branches_sum),
                    str(c.max_bool_ops_max),
                    str(c.block_count_sum),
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
        "CondBranches",
        "MaxBoolOps",
        "Blocks",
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
                    str(f.conditional_branches),
                    str(f.max_bool_ops),
                    str(f.block_count),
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
                        str(f.conditional_branches),
                        str(f.max_bool_ops),
                        str(f.block_count),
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
        elif rule == "PCX004":
            val = str(v.get("metrics", {}).get("conditional_branches", ""))
        elif rule == "PCX005":
            val = str(v.get("metrics", {}).get("max_bool_ops", ""))
        elif rule == "PCX006":
            val = str(v.get("metrics", {}).get("block_count", ""))
        elif rule == "PCX007":
            val = str(v.get("metrics", {}).get("conditional_branches_sum", ""))
        elif rule == "PCX008":
            val = str(v.get("metrics", {}).get("max_bool_ops_max", ""))
        elif rule == "PCX009":
            val = str(v.get("metrics", {}).get("block_count_sum", ""))
        elif rule == "PCX010":
            val = str(v.get("metrics", {}).get("conditional_branches_sum", ""))
        elif rule == "PCX011":
            val = str(v.get("metrics", {}).get("max_bool_ops_max", ""))
        elif rule == "PCX012":
            val = str(v.get("metrics", {}).get("block_count_sum", ""))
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
            "conditional_branches_sum": m.conditional_branches_sum,
            "max_bool_ops_max": m.max_bool_ops_max,
            "block_count_sum": m.block_count_sum,
        }
        if include_details:
            d["classes"] = [  # type: ignore[index]
                {
                    **asdict(c),
                    "scope_lines": c.scope_lines,
                    "conditional_branches_sum": c.conditional_branches_sum,
                    "max_bool_ops_max": c.max_bool_ops_max,
                    "block_count_sum": c.block_count_sum,
                    "methods": [
                        {
                            **asdict(f),
                            "scope_lines": f.scope_lines,
                            "conditional_branches": f.conditional_branches,
                            "max_bool_ops": f.max_bool_ops,
                            "block_count": f.block_count,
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
                    "conditional_branches": f.conditional_branches,
                    "max_bool_ops": f.max_bool_ops,
                    "block_count": f.block_count,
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
    ap.add_argument(
        "--max-branches",
        type=int,
        help="Override threshold for max conditional branches (None disables)",
    )
    ap.add_argument(
        "--max-bool-ops",
        type=int,
        help="Override threshold for max boolean operators in an expression (None disables)",
    )
    ap.add_argument(
        "--max-blocks",
        type=int,
        help="Override threshold for max blocks in a function/method (None disables)",
    )
    # Class/module aggregate threshold overrides
    ap.add_argument(
        "--max-class-branches",
        type=int,
        help="Override threshold for class branch sum (None disables)",
    )
    ap.add_argument(
        "--max-class-bool-ops",
        type=int,
        help="Override threshold for class max boolean operators (None disables)",
    )
    ap.add_argument(
        "--max-class-blocks",
        type=int,
        help="Override threshold for class block sum (None disables)",
    )
    ap.add_argument(
        "--max-module-branches",
        type=int,
        help="Override threshold for module branch sum (None disables)",
    )
    ap.add_argument(
        "--max-module-bool-ops",
        type=int,
        help="Override threshold for module max boolean operators (None disables)",
    )
    ap.add_argument(
        "--max-module-blocks",
        type=int,
        help="Override threshold for module block sum (None disables)",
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
