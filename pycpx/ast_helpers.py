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
    return _calculate_max_end(node, source, start)


def _calculate_max_end(
    node: ast.AST, source: Optional[str], start: int
) -> Tuple[int, int]:
    """Calculate maximum end line for a node by walking its children"""
    max_end = start
    for child in ast.walk(node):
        max_end = max(max_end, _get_child_end_line(child, source))
    return start, max_end


def _get_child_end_line(child: ast.AST, source: Optional[str]) -> int:
    """Get end line number for a child node"""
    cstart = getattr(child, "lineno", None)
    if cstart is None:
        return 0

    cend = getattr(child, "end_lineno", None)
    if cend is not None:
        return cend

    if source is not None:
        seg = ast.get_source_segment(source, child)
        if seg is not None:
            return cstart + len(seg.splitlines()) - 1

    return cstart


def max_nesting_depth_in_body(nodes: Iterable[ast.stmt]) -> int:
    """Calculate maximum nesting depth in a list of statements"""
    return max((_depth_stmt(s) for s in nodes), default=0)


def _depth_stmt(stmt: ast.stmt) -> int:
    """Calculate nesting depth for a single statement"""
    if isinstance(stmt, ast.If):
        return _depth_conditional_stmt(stmt)
    if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
        return _depth_loop_stmt(stmt)
    if isinstance(stmt, (ast.With, ast.AsyncWith)):
        return 1 + max_nesting_depth_in_body(stmt.body)
    if isinstance(stmt, ast.Try):
        return _depth_try_stmt(stmt)
    if hasattr(ast, "Match") and isinstance(stmt, ast.Match):
        return _depth_match_stmt(stmt)
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return max_nesting_depth_in_body(stmt.body)
    return 0


def _depth_conditional_stmt(stmt: ast.If) -> int:
    """Calculate depth for conditional statements"""
    bodies = [stmt.body, stmt.orelse]
    return 1 + max((max_nesting_depth_in_body(b) for b in bodies if b), default=0)


def _depth_loop_stmt(stmt: Union[ast.For, ast.AsyncFor, ast.While]) -> int:
    """Calculate depth for loop statements"""
    bodies = [stmt.body, stmt.orelse]
    return 1 + max((max_nesting_depth_in_body(b) for b in bodies if b), default=0)


def _depth_try_stmt(stmt: ast.Try) -> int:
    """Calculate depth for try statements"""
    parts = [stmt.body, stmt.finalbody, stmt.orelse]
    parts += [h.body for h in stmt.handlers]
    return 1 + max((max_nesting_depth_in_body(p) for p in parts if p), default=0)


def _depth_match_stmt(stmt: ast.Match) -> int:
    """Calculate depth for match statements"""
    return 1 + max(
        (max_nesting_depth_in_body(c.body) for c in stmt.cases if c.body),
        default=0,
    )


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


def max_block_len(node: ast.AST, source: Optional[str]) -> int:
    """Find the maximum line count of inner blocks within a node"""
    mx = 0
    for ch in ast.walk(node):
        if isinstance(ch, BLOCK_NODE_TYPES):
            s, e = node_span(ch, source)
            ln = e - s + 1
            if ln > mx:
                mx = ln
    return mx


def max_bool_ops(node: ast.AST) -> int:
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


def count_cyclomatic_complexity(
    node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
) -> int:
    """Calculate cyclomatic complexity using McCabe's formula: CC = E - N + 2P

    For a single function, P = 1, so CC = Decision points + 1
    Decision points include: if, elif, for, while, try, except, with, match/case,
    logical operators (and, or), conditional expressions, list/dict/set comprehensions
    """

    class CCVisitor(ast.NodeVisitor):
        def __init__(self, root: Union[ast.FunctionDef, ast.AsyncFunctionDef]):
            self.root = root
            self.complexity = 1  # Base complexity is 1

        def visit_If(self, node: ast.If):
            self.complexity += 1
            self.generic_visit(node)

        def visit_While(self, node: ast.While):
            self.complexity += 1
            self.generic_visit(node)

        def visit_For(self, node: ast.For):
            self.complexity += 1
            self.generic_visit(node)

        def visit_AsyncFor(self, node: ast.AsyncFor):
            self.complexity += 1
            self.generic_visit(node)

        def visit_Try(self, node: ast.Try):
            # Each except handler adds 1
            self.complexity += len(node.handlers)
            self.generic_visit(node)

        def visit_With(self, node: ast.With):
            self.complexity += 1
            self.generic_visit(node)

        def visit_AsyncWith(self, node: ast.AsyncWith):
            self.complexity += 1
            self.generic_visit(node)

        def visit_Match(self, node: ast.Match):
            # Each case adds 1
            self.complexity += len(node.cases)
            self.generic_visit(node)

        def visit_BoolOp(self, node: ast.BoolOp):
            # Each and/or operator adds 1
            self.complexity += len(node.values) - 1
            self.generic_visit(node)

        def visit_IfExp(self, node: ast.IfExp):
            # Conditional expression (ternary) adds 1
            self.complexity += 1
            self.generic_visit(node)

        def visit_ListComp(self, node: ast.ListComp):
            # Each comprehension adds complexity for conditions
            for gen in node.generators:
                if gen.ifs:
                    self.complexity += len(gen.ifs)
            self.generic_visit(node)

        def visit_SetComp(self, node: ast.SetComp):
            for gen in node.generators:
                if gen.ifs:
                    self.complexity += len(gen.ifs)
            self.generic_visit(node)

        def visit_DictComp(self, node: ast.DictComp):
            for gen in node.generators:
                if gen.ifs:
                    self.complexity += len(gen.ifs)
            self.generic_visit(node)

        def visit_GeneratorExp(self, node: ast.GeneratorExp):
            for gen in node.generators:
                if gen.ifs:
                    self.complexity += len(gen.ifs)
            self.generic_visit(node)

        # Don't visit nested functions/classes
        def visit_FunctionDef(self, node: ast.FunctionDef):
            if node is self.root:
                self.generic_visit(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
            if node is self.root:
                self.generic_visit(node)

        def visit_ClassDef(self, node: ast.ClassDef):
            return

    visitor = CCVisitor(node)
    visitor.visit(node)
    return visitor.complexity


def count_cognitive_complexity(
    node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
) -> int:
    """Calculate cognitive complexity based on SonarSource's definition

    Cognitive complexity considers nesting level as a multiplier for complexity.
    Base increment rules:
    - if, elif, else: +1 (+nesting for if/elif)
    - switch/match cases: +1 each
    - for, while: +1 (+nesting)
    - try/catch: +1 per catch (+nesting)
    - Logical operators: +1 each
    - Recursion: +1
    - Lambdas: +nesting
    - Jumps (break, continue): +1
    """

    class CognitiveVisitor(ast.NodeVisitor):
        def __init__(self, root: Union[ast.FunctionDef, ast.AsyncFunctionDef]):
            self.root = root
            self.complexity = 0
            self.nesting_level = 0
            self.root_name = root.name

        def _increment(self, base: int = 1, use_nesting: bool = True):
            """Increment complexity considering nesting level"""
            if use_nesting:
                self.complexity += base + self.nesting_level
            else:
                self.complexity += base

        def visit_If(self, node: ast.If):
            self._increment()  # if gets +1 + nesting

            self.nesting_level += 1
            self.visit(node.test)
            for stmt in node.body:
                self.visit(stmt)
            self.nesting_level -= 1

            self._handle_orelse(node.orelse)

        def _handle_orelse(self, orelse):
            """Handle elif and else clauses"""
            if not orelse:
                return

            if len(orelse) == 1 and isinstance(orelse[0], ast.If):
                # elif clause
                self._increment()
                self.nesting_level += 1
                self.visit(orelse[0])
                self.nesting_level -= 1
            else:
                # else clause
                self._increment(use_nesting=False)
                for stmt in orelse:
                    self.visit(stmt)

        def visit_While(self, node: ast.While):
            self._increment()
            self.nesting_level += 1
            self.generic_visit(node)
            self.nesting_level -= 1

        def visit_For(self, node: ast.For):
            self._increment()
            self.nesting_level += 1
            self.generic_visit(node)
            self.nesting_level -= 1

        def visit_AsyncFor(self, node: ast.AsyncFor):
            self._increment()
            self.nesting_level += 1
            self.generic_visit(node)
            self.nesting_level -= 1

        def visit_Try(self, node: ast.Try):
            # Each except handler adds complexity
            for handler in node.handlers:
                self._increment()
                self.nesting_level += 1
                self.visit(handler)
                self.nesting_level -= 1

            # Visit try body without incrementing nesting
            for stmt in node.body:
                self.visit(stmt)

            # Visit finally without incrementing
            for stmt in node.finalbody:
                self.visit(stmt)

        def visit_Match(self, node: ast.Match):
            # Each case adds 1
            for case in node.cases:
                self._increment()
                self.nesting_level += 1
                self.visit(case)
                self.nesting_level -= 1

        def visit_BoolOp(self, node: ast.BoolOp):
            # Each logical operator sequence adds 1
            self._increment(use_nesting=False)
            self.generic_visit(node)

        def visit_Lambda(self, node: ast.Lambda):
            # Lambda adds nesting level
            self._increment(base=0, use_nesting=True)
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call):
            # Check for recursion
            if isinstance(node.func, ast.Name) and node.func.id == self.root_name:
                self._increment(use_nesting=False)
            elif (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == self.root_name
            ):
                self._increment(use_nesting=False)
            self.generic_visit(node)

        def visit_Break(self, node: ast.Break):
            self._increment(use_nesting=False)

        def visit_Continue(self, node: ast.Continue):
            self._increment(use_nesting=False)

        # Don't visit nested functions/classes
        def visit_FunctionDef(self, node: ast.FunctionDef):
            if node is self.root:
                for stmt in node.body:
                    self.visit(stmt)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
            if node is self.root:
                for stmt in node.body:
                    self.visit(stmt)

        def visit_ClassDef(self, node: ast.ClassDef):
            return

    visitor = CognitiveVisitor(node)
    visitor.visit(node)
    return visitor.complexity


def count_argument_complexity(
    node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
) -> int:
    """Calculate argument complexity score

    Counts complexity based on:
    - Number of arguments (positional, keyword)
    - Default values presence
    - *args/**kwargs usage
    - Type annotations complexity
    """
    args = node.args
    complexity = 0

    # Basic argument count
    complexity += len(args.args)  # Regular args
    complexity += (
        len(args.posonlyargs) if hasattr(args, "posonlyargs") else 0
    )  # Positional-only
    complexity += len(args.kwonlyargs)  # Keyword-only

    # Default values add complexity
    complexity += len(args.defaults)
    complexity += len(args.kw_defaults) if args.kw_defaults else 0

    # *args/**kwargs
    if args.vararg:
        complexity += 1
    if args.kwarg:
        complexity += 1

    return complexity


def count_naming_complexity(node: Union[ast.FunctionDef, ast.AsyncFunctionDef]) -> int:
    """Calculate naming complexity score

    Considers:
    - Function name length and structure
    - Variable name consistency
    - Use of abbreviations vs descriptive names
    """
    complexity = 0

    # Function name complexity
    name = node.name
    if len(name) < 3:  # Very short names
        complexity += 2
    elif len(name) > 25:  # Very long names
        complexity += 1

    # Count underscores (snake_case complexity)
    complexity += name.count("_")

    # Analyze variable names in function
    class NameVisitor(ast.NodeVisitor):
        def __init__(self):
            self.var_names = set()
            self.short_names = 0
            self.long_names = 0

        def visit_Name(self, node: ast.Name):
            if isinstance(node.ctx, ast.Store):  # Only count assignments
                self.var_names.add(node.id)
                if len(node.id) <= 2:
                    self.short_names += 1
                elif len(node.id) > 20:
                    self.long_names += 1

    visitor = NameVisitor()
    visitor.visit(node)

    # Add complexity for extreme name lengths
    complexity += visitor.short_names // 3  # Penalty for too many short names
    complexity += visitor.long_names  # Penalty for very long names

    return complexity
