"""AST analysis helper functions"""

import ast
from typing import Iterable, Optional, Tuple, Union

DefNode = Union[ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef]


def node_span(node: ast.AST, source: Optional[str] = None) -> Tuple[int, int]:
    """Get the line number span of an AST node"""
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
    """Calculate maximum nesting depth in a list of statements"""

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
            parts = [stmt.body, stmt.finalbody, stmt.orelse]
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
    """Find the maximum line count of inner blocks within a node"""
    mx = 0
    for ch in ast.walk(node):
        if isinstance(ch, BLOCK_NODE_TYPES):
            s, e = node_span(ch, source)
            ln = e - s + 1
            if ln > mx:
                mx = ln
    return mx


def _max_bool_ops_in_expr(node: ast.AST) -> int:
    """Find the maximum number of boolean operators in any expression"""
    mx = 0
    for ch in ast.walk(node):
        if isinstance(ch, ast.BoolOp) and isinstance(ch.op, (ast.And, ast.Or)):
            ops = max(0, len(getattr(ch, "values", [])) - 1)
            if ops > mx:
                mx = ops
    return mx


def conditional_branches_count(node: ast.AST) -> int:
    """Count conditional branches (if, elif, conditional expressions, match cases)"""

    class V(ast.NodeVisitor):
        def __init__(self):
            self.count = 0

        def visit_If(self, node: ast.If):
            # count if + chained elif
            cur = node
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
            self.generic_visit(node)

        def visit_IfExp(self, node: ast.IfExp):
            self.count += 1
            self.generic_visit(node)

        def visit_Match(self, node: ast.AST):  # Python 3.10+
            if hasattr(ast, "Match") and isinstance(node, getattr(ast, "Match")):
                cases = getattr(node, "cases", [])
                self.count += len(cases)
            self.generic_visit(node)

    v = V()
    v.visit(node)
    return v.count


def block_count(node: ast.AST) -> int:
    """Count block-introducing statements in a node"""

    class V(ast.NodeVisitor):
        def __init__(self, root: ast.AST):
            self.root = root
            self.count = 0

        def generic_visit(self, node: ast.AST):
            super().generic_visit(node)

        def visit_If(self, node: ast.If):
            # count this if
            self.count += 1
            # visit children; chained elif are separate ast.If in orelse
            self.generic_visit(node)

        def visit_For(self, node: ast.For):
            self.count += 1
            self.generic_visit(node)

        def visit_AsyncFor(self, node: ast.AsyncFor):
            self.count += 1
            self.generic_visit(node)

        def visit_While(self, node: ast.While):
            self.count += 1
            self.generic_visit(node)

        def visit_With(self, node: ast.With):
            self.count += 1
            self.generic_visit(node)

        def visit_AsyncWith(self, node: ast.AsyncWith):
            self.count += 1
            self.generic_visit(node)

        def visit_Try(self, node: ast.Try):
            self.count += 1
            self.generic_visit(node)

        def visit_Match(self, node: ast.AST):  # Python 3.10+
            if hasattr(ast, "Match") and isinstance(node, getattr(ast, "Match")):
                self.count += 1
            self.generic_visit(node)

        def visit_FunctionDef(self, node: ast.FunctionDef):
            # Traverse only the root function; skip nested defs
            if node is self.root:
                self.generic_visit(node)
            return

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
            if node is self.root:
                self.generic_visit(node)
            return

        def visit_ClassDef(self, node: ast.ClassDef):
            # Skip class definitions - we only count blocks within the root function
            return

    v = V(node)
    v.visit(node)
    return v.count
