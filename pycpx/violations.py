"""Violation detection and reporting"""

from dataclasses import dataclass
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


@dataclass
class ViolationContext:
    module_path: str
    func_metrics: FunctionMetrics
    actual_value: int
    threshold: int


def rule_enabled(v: Optional[int]) -> bool:
    """Check if a rule is enabled (threshold is not None and >= 0)"""
    return v is not None and v >= 0


def _create_function_violation(
    violation_id: ViolationId,
    title: str,
    metric_key: str,
    metric_display: str,
    context: ViolationContext,
) -> Violation:
    """Create a function/method violation"""
    f = context.func_metrics
    return {
        "id": violation_id,
        "title": title,
        "message": f"{f.qualname}: {metric_display} {context.actual_value} > {context.threshold}",
        "location": {
            "path": context.module_path,
            "start": f.lineno,
            "end": f.end_lineno,
        },
        "subject": {
            "qualname": f.qualname,
            "kind": SubjectKind.METHOD if f.is_method else SubjectKind.FUNCTION,
        },
        "metrics": cast(ViolationMetrics, {metric_key: context.actual_value}),
        "threshold": context.threshold,
    }


def _violations_for_callable(
    module_path: str, f: FunctionMetrics, t: Thresholds
) -> Iterable[Violation]:
    """Check function/method violations"""
    checks = [
        (
            t.max_scope,
            f.scope_lines,
            ViolationId.PCX002,
            "Max scope lines exceeded",
            "scope_lines",
            "scope lines",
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
        # New metrics
        (
            t.max_argument_complexity,
            f.argument_complexity,
            ViolationId.ARG001,
            "Argument complexity exceeded",
            "argument_complexity",
            "argument complexity",
        ),
        (
            t.max_naming_complexity,
            f.naming_complexity,
            ViolationId.NAM001,
            "Naming complexity exceeded",
            "naming_complexity",
            "naming complexity",
        ),
    ]

    for threshold, actual, violation_id, title, metric_key, metric_display in checks:
        if (
            rule_enabled(threshold)
            and actual is not None
            and actual > cast(int, threshold)
        ):
            context = ViolationContext(module_path, f, actual, cast(int, threshold))
            yield _create_function_violation(
                violation_id, title, metric_key, metric_display, context
            )


def _violations_for_class(
    module_path: str, c: ClassMetrics, t: Thresholds
) -> Iterable[Violation]:
    """Check class-level violations"""
    # No class-level violations currently implemented
    return []


def _violations_for_module(m: ModuleMetrics, t: Thresholds) -> Iterable[Violation]:
    """Check module-level violations"""
    # No module-level violations currently implemented
    return []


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
