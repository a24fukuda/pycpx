"""Output formatting functions"""

from dataclasses import asdict
from typing import List, Optional, cast

from .data_structures import (
    ModuleMetrics,
    OutputJSON,
    SummaryJSON,
    Violation,
)
from .utils import summarize_project


def _format_table(headers: List[str], rows: List[List[str]]) -> str:
    """Format data as a table"""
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
    """Format module metrics as a table"""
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
    """Format class metrics as a table"""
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
    """Format method/function metrics as a table"""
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
        "CyclomaticCC",
        "CognitiveCC",
    ]
    rows: List[List[str]] = []

    def add_function_row(m: ModuleMetrics, f):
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
                str(f.cyclomatic_complexity),
                str(f.cognitive_complexity),
            ]
        )

    for m in mods:
        for f in m.functions:
            add_function_row(m, f)
        for c in m.classes:
            for f in c.methods:
                add_function_row(m, f)

    return _format_table(headers, rows)


def format_violations_table(violations: List[Violation]) -> str:
    """Format violations as a table"""
    headers = [
        "Rule",
        "Module",
        "QualName",
        "LineStart",
        "LineEnd",
        "Value",
        "Threshold",
    ]

    # Mapping from rule ID to metric key
    rule_metric_map = {
        "PCX001": "max_nesting_depth",
        "PCX002": "scope_lines",
        "PCX003": "max_inner_block_lines",
        "PCX004": "conditional_branches",
        "PCX005": "max_bool_ops",
        "PCX006": "block_count",
        "PCX007": "conditional_branches_sum",
        "PCX008": "max_bool_ops_max",
        "PCX009": "block_count_sum",
        "PCX010": "conditional_branches_sum",
        "PCX011": "max_bool_ops_max",
        "PCX012": "block_count_sum",
    }

    rows: List[List[str]] = []
    for v in violations:
        rule = v.get("id", "")
        module = v.get("location", {}).get("path", "")
        qual = v.get("subject", {}).get("qualname", "")
        start = str(v.get("location", {}).get("start", ""))
        end = str(v.get("location", {}).get("end", ""))

        # Get the metric value using the rule mapping
        metric_key = rule_metric_map.get(rule, "")
        val = str(v.get("metrics", {}).get(metric_key, "")) if metric_key else ""
        thr = str(v.get("threshold", ""))

        rows.append([rule, module, qual, start, end, val, thr])

    return _format_table(headers, rows)


def to_jsonable(
    mods: List[ModuleMetrics],
    include_details: bool,
    violations: Optional[List[Violation]] = None,
) -> OutputJSON:
    """Convert module metrics to JSON-serializable format"""
    out = []
    for m in mods:
        d = {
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
            d["classes"] = [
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
            d["functions"] = [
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
    res: OutputJSON = {"modules": out, "summary": cast(SummaryJSON, asdict(summary))}
    if violations is not None:
        res["violations"] = violations
    return res
