"""Command-line interface for PyCpx"""

import argparse
import json
import sys
from pathlib import Path
from typing import List

from .analyzer import analyze_module
from .config import load_config, merge_excludes, merge_thresholds
from .data_structures import ModuleMetrics
from .formatters import (
    format_class_table,
    format_method_table,
    format_module_table,
    format_violations_table,
    to_jsonable,
)
from .utils import iter_python_files, summarize_project
from .violations import build_violations


def create_argument_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser"""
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

    # Function/method thresholds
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

    # New complexity metrics
    ap.add_argument(
        "--max-cyclomatic-complexity",
        type=int,
        help="Override threshold for cyclomatic complexity (None disables)",
    )
    ap.add_argument(
        "--max-cognitive-complexity",
        type=int,
        help="Override threshold for cognitive complexity (None disables)",
    )

    ap.add_argument("--version", action="store_true", help="Show PyCpx version")
    return ap


def get_python_files(
    root_path: str, include_hidden: bool, exclude_dirs, include_dirs=None
) -> List[Path]:
    """Get list of Python files to analyze"""
    root = Path(root_path)
    if root.is_file() and root.suffix == ".py":
        return [root]
    else:
        include_hidden_effective = include_hidden
        return list(
            iter_python_files(
                root,
                include_hidden=include_hidden_effective,
                exclude_dirs=exclude_dirs,
                include_dirs=include_dirs,
            )
        )


def analyze_files(files: List[Path]) -> List[ModuleMetrics]:
    """Analyze a list of Python files"""
    modules: List[ModuleMetrics] = []
    for p in files:
        mm = analyze_module(p)
        if mm is not None:
            modules.append(mm)
    return modules


def print_table_output(modules: List[ModuleMetrics], args: argparse.Namespace):
    """Print table format output"""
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


def run_cli():
    """Main CLI entry point"""
    ap = create_argument_parser()
    args = ap.parse_args()

    if args.version:
        print("PyCpx 1.0.0")
        return

    cfg = load_config(Path(args.config) if args.config else None)
    modules = _analyze_project(cfg, args)

    if not modules:
        return

    _output_results(modules, cfg, args)


def _analyze_project(cfg, args):
    """Analyze Python files in the project"""
    exclude_dirs, include_hidden_cfg = merge_excludes(cfg, args)
    include_dirs = _get_include_dirs(cfg)

    files = get_python_files(
        args.path,
        args.include_hidden or bool(include_hidden_cfg),
        exclude_dirs,
        include_dirs,
    )

    if not files:
        print("No Python files found.")
        return None

    modules = analyze_files(files)
    if not modules:
        print("No Python files analyzed.")
        return None

    return modules


def _get_include_dirs(cfg):
    """Get include directories from config"""
    if "include" in cfg and isinstance(cfg.get("include"), list):
        return [str(x) for x in cfg["include"]]
    return None


def _output_results(modules, cfg, args):
    """Output analysis results"""
    thresholds = merge_thresholds(cfg, args)
    violations = build_violations(modules, thresholds)

    if args.json_out:
        _output_json(modules, args, violations)
    else:
        _output_table(modules, args, violations)


def _output_json(modules, args, violations):
    """Output JSON format results"""
    data = to_jsonable(modules, include_details=args.details, violations=violations)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    if violations:
        sys.exit(2)


def _output_table(modules, args, violations):
    """Output table format results"""
    print_table_output(modules, args)
    if violations:
        print("\nViolations:")
        print(format_violations_table(violations))
        sys.exit(2)
