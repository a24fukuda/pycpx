"""
PyCpx — Python code complexity analyzer
"""

__version__ = "1.0.0"

from .analyzer import analyze_module
from .cli import run_cli
from .config import load_config, merge_thresholds, merge_excludes
from .data_structures import (
    FunctionMetrics,
    ClassMetrics,
    ModuleMetrics,
    ProjectSummary,
    Thresholds,
    Violation,
)
from .formatters import (
    format_module_table,
    format_class_table,
    format_method_table,
    format_violations_table,
    to_jsonable,
)
from .utils import iter_python_files, summarize_project
from .violations import build_violations

__all__ = [
    "analyze_module",
    "run_cli",
    "load_config",
    "merge_thresholds",
    "merge_excludes",
    "FunctionMetrics",
    "ClassMetrics",
    "ModuleMetrics",
    "ProjectSummary",
    "Thresholds",
    "Violation",
    "format_module_table",
    "format_class_table",
    "format_method_table",
    "format_violations_table",
    "to_jsonable",
    "iter_python_files",
    "summarize_project",
    "build_violations",
]
