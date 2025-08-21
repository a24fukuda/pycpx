"""Utility functions for file handling and project summarization"""

from pathlib import Path
from typing import List, Optional
from dataclasses import dataclass

from .data_structures import ModuleMetrics, ProjectSummary


@dataclass
class FileSearchConfig:
    include_hidden: bool = False
    exclude_dirs: Optional[List[str]] = None
    include_dirs: Optional[List[str]] = None


def iter_python_files(root: Path, config: Optional[FileSearchConfig] = None):
    """Iterate over Python files in a directory tree"""
    if config is None:
        config = FileSearchConfig()

    exclude_dirs = _get_exclude_dirs(config)

    for p in root.rglob("*.py"):
        if _should_include_file(p, config, exclude_dirs):
            yield p


def _get_exclude_dirs(config: FileSearchConfig) -> List[str]:
    """Get list of directories to exclude"""
    return config.exclude_dirs or [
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


def _should_include_file(
    path: Path, config: FileSearchConfig, exclude_dirs: List[str]
) -> bool:
    """Check if a file should be included based on configuration"""
    parts = path.parts

    # Check hidden files
    if not config.include_hidden and any(part.startswith(".") for part in parts):
        return False

    # Check excluded directories
    if any(seg in exclude_dirs for seg in parts):
        return False

    # Check included directories
    if config.include_dirs is not None:
        if not any(seg in config.include_dirs for seg in parts):
            return False

    return True


def summarize_project(mods: List[ModuleMetrics]) -> ProjectSummary:
    """Create project summary from module metrics"""
    files_analyzed = len(mods)
    total_lines = sum(m.total_lines for m in mods)
    total_classes = sum(m.num_classes for m in mods)
    total_functions = sum(m.num_functions for m in mods)
    total_methods = sum(m.num_methods for m in mods)
    project_max_scope = max((m.max_scope_lines for m in mods), default=0)
    m_scope = max(mods, key=lambda m: m.max_scope_lines, default=None)
    return ProjectSummary(
        files_analyzed,
        total_lines,
        files_analyzed,
        total_classes,
        total_functions,
        total_methods,
        project_max_scope,
        (m_scope.path, m_scope.max_scope_lines) if m_scope else ("", 0),
    )
