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
    if not rows:
        # For empty rows, just use header lengths
        widths = [len(h) for h in headers]
    else:
        widths = [
            max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(headers)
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
        "MaxScopeLines",
    ]
    rows = [
        [
            m.path,
            str(m.total_lines),
            str(m.num_classes),
            str(m.num_functions),
            str(m.num_methods),
            str(m.max_scope_lines),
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
        "CyclomaticCC",
        "CognitiveCC",
        "ArgComplexity",
        "NamingComplexity",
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
                str(f.cyclomatic_complexity),
                str(f.cognitive_complexity),
                str(f.argument_complexity),
                str(f.naming_complexity),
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
        "PCX002": "scope_lines",
        "PCX013": "scope_lines",
        "PCX014": "scope_lines",
        "CCX001": "cyclomatic_complexity",
        "COG001": "cognitive_complexity",
        "ARG001": "argument_complexity",
        "NAM001": "naming_complexity",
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
            "max_scope_lines": m.max_scope_lines,
        }
        if include_details:
            d["classes"] = [
                {
                    **asdict(c),
                    "scope_lines": c.scope_lines,
                    "methods": [
                        {
                            **asdict(f),
                            "scope_lines": f.scope_lines,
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
                }
                for f in m.functions
            ]
        out.append(d)

    summary = summarize_project(mods)
    res: OutputJSON = {"modules": out, "summary": cast(SummaryJSON, asdict(summary))}
    if violations is not None:
        res["violations"] = violations
    return res
