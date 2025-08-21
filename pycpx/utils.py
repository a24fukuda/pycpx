"""Utility functions for file handling and project summarization"""

from pathlib import Path
from typing import List, Optional

from .data_structures import ModuleMetrics, ProjectSummary


def iter_python_files(
    root: Path, 
    include_hidden: bool = False, 
    exclude_dirs: Optional[List[str]] = None,
    include_dirs: Optional[List[str]] = None
):
    """Iterate over Python files in a directory tree"""
    if exclude_dirs is None:
        exclude_dirs = [
            ".git",
            ".hg",
            ".svn",
            "__pycache__",
            "site-packages",
            "dist",
            "build",
            ".venv",
            "venv",
            ".mypy_cache",
            ".pytest_cache",
        ]
    
    for p in root.rglob("*.py"):
        parts = p.parts
        if not include_hidden and any(part.startswith(".") for part in parts):
            continue
        if any(seg in exclude_dirs for seg in parts):
            continue
        
        # If include_dirs is specified, only include files in those directories
        if include_dirs is not None:
            if not any(seg in include_dirs for seg in parts):
                continue
        
        yield p


def summarize_project(mods: List[ModuleMetrics]) -> ProjectSummary:
    """Create project summary from module metrics"""
    files_analyzed = len(mods)
    total_lines = sum(m.total_lines for m in mods)
    total_classes = sum(m.num_classes for m in mods)
    total_functions = sum(m.num_functions for m in mods)
    total_methods = sum(m.num_methods for m in mods)
    project_max_nd = max((m.max_nesting_depth for m in mods), default=0)
    m_nd = max(mods, key=lambda m: m.max_nesting_depth, default=None)
    project_max_scope = max((m.max_scope_lines for m in mods), default=0)
    m_scope = max(mods, key=lambda m: m.max_scope_lines, default=None)
    return ProjectSummary(
        files_analyzed,
        total_lines,
        files_analyzed,
        total_classes,
        total_functions,
        total_methods,
        project_max_nd,
        project_max_scope,
        (m_nd.path, m_nd.max_nesting_depth) if m_nd else ("", 0),
        (m_scope.path, m_scope.max_scope_lines) if m_scope else ("", 0),
    )
