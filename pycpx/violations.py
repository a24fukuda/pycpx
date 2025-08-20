"""Violation detection and reporting"""

from typing import Iterable, List, Optional, cast

from .data_structures import (
    ClassMetrics,
    FunctionMetrics,
    ModuleMetrics,
    Thresholds,
    Violation,
)


def rule_enabled(v: Optional[int]) -> bool:
    """Check if a rule is enabled (threshold is not None and >= 0)"""
    return v is not None and v >= 0


def _violations_for_callable(
    module_path: str, f: FunctionMetrics, t: Thresholds
) -> Iterable[Violation]:
    """Check function/method violations"""
    if (
        rule_enabled(t.max_nesting)
        and f.max_nesting_depth is not None
        and f.max_nesting_depth > cast(int, t.max_nesting)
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
            "threshold": cast(int, t.max_nesting),
        }

    if (
        rule_enabled(t.max_scope)
        and f.scope_lines is not None
        and f.scope_lines > cast(int, t.max_scope)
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
            "threshold": cast(int, t.max_scope),
        }

    if (
        rule_enabled(t.max_inner)
        and f.max_inner_block_lines is not None
        and f.max_inner_block_lines > cast(int, t.max_inner)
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
            "threshold": cast(int, t.max_inner),
        }

    if (
        rule_enabled(t.max_branches)
        and f.conditional_branches is not None
        and f.conditional_branches > cast(int, t.max_branches)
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
            "threshold": cast(int, t.max_branches),
        }

    if (
        rule_enabled(t.max_bool_ops)
        and f.max_bool_ops is not None
        and f.max_bool_ops > cast(int, t.max_bool_ops)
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
            "threshold": cast(int, t.max_bool_ops),
        }

    if (
        rule_enabled(t.max_blocks)
        and f.block_count is not None
        and f.block_count > cast(int, t.max_blocks)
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
            "threshold": cast(int, t.max_blocks),
        }


def _violations_for_class(
    module_path: str, c: ClassMetrics, t: Thresholds
) -> Iterable[Violation]:
    """Check class-level violations"""
    # PCX007: Class Branch Sum
    if rule_enabled(t.max_class_branches_sum) and c.conditional_branches_sum > cast(
        int, t.max_class_branches_sum
    ):
        yield {
            "id": "PCX007",
            "title": "Max class branch sum exceeded",
            "message": f"{c.name}: branch sum {c.conditional_branches_sum} > {t.max_class_branches_sum}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": "class"},
            "metrics": {"conditional_branches_sum": c.conditional_branches_sum},
            "threshold": cast(int, t.max_class_branches_sum),
        }
    # PCX008: Class Max Bool Ops
    if rule_enabled(t.max_class_bool_ops_max) and c.max_bool_ops_max > cast(
        int, t.max_class_bool_ops_max
    ):
        yield {
            "id": "PCX008",
            "title": "Max class boolean operators exceeded",
            "message": f"{c.name}: max boolean ops {c.max_bool_ops_max} > {t.max_class_bool_ops_max}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": "class"},
            "metrics": {"max_bool_ops_max": c.max_bool_ops_max},
            "threshold": cast(int, t.max_class_bool_ops_max),
        }
    # PCX009: Class Block Sum
    if rule_enabled(t.max_class_blocks_sum) and c.block_count_sum > cast(
        int, t.max_class_blocks_sum
    ):
        yield {
            "id": "PCX009",
            "title": "Max class block sum exceeded",
            "message": f"{c.name}: block sum {c.block_count_sum} > {t.max_class_blocks_sum}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": "class"},
            "metrics": {"block_count_sum": c.block_count_sum},
            "threshold": cast(int, t.max_class_blocks_sum),
        }


def _violations_for_module(m: ModuleMetrics, t: Thresholds) -> Iterable[Violation]:
    """Check module-level violations"""
    # PCX010: Module Branch Sum
    if rule_enabled(t.max_module_branches_sum) and m.conditional_branches_sum > cast(
        int, t.max_module_branches_sum
    ):
        yield {
            "id": "PCX010",
            "title": "Max module branch sum exceeded",
            "message": f"{m.path}: branch sum {m.conditional_branches_sum} > {t.max_module_branches_sum}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": "module"},
            "metrics": {"conditional_branches_sum": m.conditional_branches_sum},
            "threshold": cast(int, t.max_module_branches_sum),
        }
    # PCX011: Module Max Bool Ops
    if rule_enabled(t.max_module_bool_ops_max) and m.max_bool_ops_max > cast(
        int, t.max_module_bool_ops_max
    ):
        yield {
            "id": "PCX011",
            "title": "Max module boolean operators exceeded",
            "message": f"{m.path}: max boolean ops {m.max_bool_ops_max} > {t.max_module_bool_ops_max}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": "module"},
            "metrics": {"max_bool_ops_max": m.max_bool_ops_max},
            "threshold": cast(int, t.max_module_bool_ops_max),
        }
    # PCX012: Module Block Sum
    if rule_enabled(t.max_module_blocks_sum) and m.block_count_sum > cast(
        int, t.max_module_blocks_sum
    ):
        yield {
            "id": "PCX012",
            "title": "Max module block sum exceeded",
            "message": f"{m.path}: block sum {m.block_count_sum} > {t.max_module_blocks_sum}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": "module"},
            "metrics": {"block_count_sum": m.block_count_sum},
            "threshold": cast(int, t.max_module_blocks_sum),
        }


def build_violations(
    mods: List[ModuleMetrics], thresholds: Thresholds
) -> List[Violation]:
    """Build list of all violations from module metrics"""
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
