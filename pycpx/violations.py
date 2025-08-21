"""Violation detection and reporting"""

from typing import Iterable, List, Optional, cast

from .data_structures import (
    ClassMetrics,
    FunctionMetrics,
    ModuleMetrics,
    SubjectKind,
    Thresholds,
    Violation,
    ViolationId,
    ViolationMetrics,
)


def rule_enabled(v: Optional[int]) -> bool:
    """Check if a rule is enabled (threshold is not None and >= 0)"""
    return v is not None and v >= 0


def _create_function_violation(
    violation_id: ViolationId,
    title: str,
    metric_key: str,
    metric_display: str,
    module_path: str,
    f: FunctionMetrics,
    actual_value: int,
    threshold: int,
) -> Violation:
    """Create a function/method violation"""
    return {
        "id": violation_id,
        "title": title,
        "message": f"{f.qualname}: {metric_display} {actual_value} > {threshold}",
        "location": {"path": module_path, "start": f.lineno, "end": f.end_lineno},
        "subject": {
            "qualname": f.qualname,
            "kind": SubjectKind.METHOD if f.is_method else SubjectKind.FUNCTION,
        },
        "metrics": cast(ViolationMetrics, {metric_key: actual_value}),
        "threshold": threshold,
    }


def _violations_for_callable(
    module_path: str, f: FunctionMetrics, t: Thresholds
) -> Iterable[Violation]:
    """Check function/method violations"""
    checks = [
        (
            t.max_nesting,
            f.max_nesting_depth,
            ViolationId.PCX001,
            "Max nesting depth exceeded",
            "max_nesting_depth",
            "nesting depth",
        ),
        (
            t.max_scope,
            f.scope_lines,
            ViolationId.PCX002,
            "Max scope lines exceeded",
            "scope_lines",
            "scope lines",
        ),
        (
            t.max_inner,
            f.max_inner_block_lines,
            ViolationId.PCX003,
            "Max inner block lines exceeded",
            "max_inner_block_lines",
            "inner block lines",
        ),
        (
            t.max_branches,
            f.conditional_branches,
            ViolationId.PCX004,
            "Max conditional branches exceeded",
            "conditional_branches",
            "conditional branches",
        ),
        (
            t.max_bool_ops,
            f.max_bool_ops,
            ViolationId.PCX005,
            "Max boolean operators in expression exceeded",
            "max_bool_ops",
            "max boolean ops",
        ),
        (
            t.max_blocks,
            f.block_count,
            ViolationId.PCX006,
            "Max blocks exceeded",
            "block_count",
            "blocks",
        ),
        # New complexity metrics
        (
            t.max_cyclomatic_complexity,
            f.cyclomatic_complexity,
            ViolationId.CCX001,
            "Cyclomatic complexity exceeded",
            "cyclomatic_complexity",
            "cyclomatic complexity",
        ),
        (
            t.max_cognitive_complexity,
            f.cognitive_complexity,
            ViolationId.COG001,
            "Cognitive complexity exceeded",
            "cognitive_complexity",
            "cognitive complexity",
        ),
    ]

    for threshold, actual, violation_id, title, metric_key, metric_display in checks:
        if (
            rule_enabled(threshold)
            and actual is not None
            and actual > cast(int, threshold)
        ):
            yield _create_function_violation(
                violation_id,
                title,
                metric_key,
                metric_display,
                module_path,
                f,
                actual,
                cast(int, threshold),
            )


def _violations_for_class(
    module_path: str, c: ClassMetrics, t: Thresholds
) -> Iterable[Violation]:
    """Check class-level violations"""
    # PCX007: Class Branch Sum
    if rule_enabled(t.max_class_branches_sum) and c.conditional_branches_sum > cast(
        int, t.max_class_branches_sum
    ):
        yield {
            "id": ViolationId.PCX007,
            "title": "Max class branch sum exceeded",
            "message": f"{c.name}: branch sum {c.conditional_branches_sum} > {t.max_class_branches_sum}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": SubjectKind.CLASS},
            "metrics": {"conditional_branches_sum": c.conditional_branches_sum},
            "threshold": cast(int, t.max_class_branches_sum),
        }
    # PCX008: Class Max Bool Ops
    if rule_enabled(t.max_class_bool_ops_max) and c.max_bool_ops_max > cast(
        int, t.max_class_bool_ops_max
    ):
        yield {
            "id": ViolationId.PCX008,
            "title": "Max class boolean operators exceeded",
            "message": f"{c.name}: max boolean ops {c.max_bool_ops_max} > {t.max_class_bool_ops_max}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": SubjectKind.CLASS},
            "metrics": {"max_bool_ops_max": c.max_bool_ops_max},
            "threshold": cast(int, t.max_class_bool_ops_max),
        }
    # PCX009: Class Block Sum
    if rule_enabled(t.max_class_blocks_sum) and c.block_count_sum > cast(
        int, t.max_class_blocks_sum
    ):
        yield {
            "id": ViolationId.PCX009,
            "title": "Max class block sum exceeded",
            "message": f"{c.name}: block sum {c.block_count_sum} > {t.max_class_blocks_sum}",
            "location": {"path": module_path, "start": c.lineno, "end": c.end_lineno},
            "subject": {"qualname": c.name, "kind": SubjectKind.CLASS},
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
            "id": ViolationId.PCX010,
            "title": "Max module branch sum exceeded",
            "message": f"{m.path}: branch sum {m.conditional_branches_sum} > {t.max_module_branches_sum}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": SubjectKind.MODULE},
            "metrics": {"conditional_branches_sum": m.conditional_branches_sum},
            "threshold": cast(int, t.max_module_branches_sum),
        }
    # PCX011: Module Max Bool Ops
    if rule_enabled(t.max_module_bool_ops_max) and m.max_bool_ops_max > cast(
        int, t.max_module_bool_ops_max
    ):
        yield {
            "id": ViolationId.PCX011,
            "title": "Max module boolean operators exceeded",
            "message": f"{m.path}: max boolean ops {m.max_bool_ops_max} > {t.max_module_bool_ops_max}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": SubjectKind.MODULE},
            "metrics": {"max_bool_ops_max": m.max_bool_ops_max},
            "threshold": cast(int, t.max_module_bool_ops_max),
        }
    # PCX012: Module Block Sum
    if rule_enabled(t.max_module_blocks_sum) and m.block_count_sum > cast(
        int, t.max_module_blocks_sum
    ):
        yield {
            "id": ViolationId.PCX012,
            "title": "Max module block sum exceeded",
            "message": f"{m.path}: block sum {m.block_count_sum} > {t.max_module_blocks_sum}",
            "location": {"path": m.path, "start": 1, "end": m.total_lines},
            "subject": {"qualname": m.path, "kind": SubjectKind.MODULE},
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
