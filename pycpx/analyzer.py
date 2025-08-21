"""AST analyzer for Python code complexity metrics"""

import ast
from pathlib import Path
from typing import List, Optional

from .ast_helpers import (
    _max_bool_ops_in_expr,
    block_count,
    conditional_branches_count,
    count_cognitive_complexity,
    count_cyclomatic_complexity,
    max_inner_block_lines,
    max_nesting_depth_in_body,
    node_span,
)
from .data_structures import ClassMetrics, FunctionMetrics, ModuleMetrics


class Analyzer(ast.NodeVisitor):
    """AST visitor that analyzes complexity metrics"""

    def __init__(self, source: str):
        self.source = source
        self.classes: List[ClassMetrics] = []
        self.functions: List[FunctionMetrics] = []
        self.methods: List[FunctionMetrics] = []
        self._class_stack: List[str] = []

    def _qual(self, name: str) -> str:
        """Generate qualified name for a function/method"""
        return ".".join(self._class_stack + [name]) if self._class_stack else name

    def _create_function_metrics(self, node, is_async: bool = False) -> FunctionMetrics:
        """Create function metrics for a function/method node"""
        lineno, end = node_span(node, self.source)
        lines = end - lineno + 1
        max_nd = max_nesting_depth_in_body(node.body)
        mx_blk = max_inner_block_lines(node, self.source)
        cond = conditional_branches_count(node)
        max_bool = _max_bool_ops_in_expr(node)
        # Calculate new complexity metrics
        cc = count_cyclomatic_complexity(node)
        cognitive = count_cognitive_complexity(node)

        return FunctionMetrics(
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
            is_async=is_async,
            cyclomatic_complexity=cc,
            cognitive_complexity=cognitive,
            class_name=self._class_stack[-1] if self._class_stack else None,
        )

    def visit_FunctionDef(self, node: ast.FunctionDef):
        fm = self._create_function_metrics(node, is_async=False)
        if self._class_stack:
            self.methods.append(fm)
        else:
            self.functions.append(fm)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        fm = self._create_function_metrics(node, is_async=True)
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


def analyze_module(path: Path) -> Optional[ModuleMetrics]:
    """Analyze a Python module and return its complexity metrics"""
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
