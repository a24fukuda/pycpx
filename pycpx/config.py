"""Configuration management for PyCpx"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, cast

from .data_structures import ConfigJSON, ConfigThresholds, Thresholds


def _normalize_config(obj: Dict[str, Any]) -> ConfigJSON:
    """Normalize configuration object"""
    out: ConfigJSON = cast(ConfigJSON, {})
    t = obj.get("thresholds") or {}
    if isinstance(t, dict):
        out["thresholds"] = cast(ConfigThresholds, t)
    # Handle legacy exclude_dirs and new exclude/include
    if isinstance(obj.get("exclude_dirs"), list):
        out["exclude_dirs"] = [str(x) for x in cast(List[Any], obj["exclude_dirs"])]
    if isinstance(obj.get("exclude"), list):
        out["exclude"] = [str(x) for x in cast(List[Any], obj["exclude"])]
    if isinstance(obj.get("include"), list):
        out["include"] = [str(x) for x in cast(List[Any], obj["include"])]
    if "include_hidden" in obj:
        out["include_hidden"] = bool(obj["include_hidden"])  # type: ignore[assignment]
    return out


def _load_json_config(path: Path) -> ConfigJSON:
    """Load configuration from JSON file"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return _normalize_config(cast(Dict[str, Any], data))
    except Exception:
        return cast(ConfigJSON, {})


def _load_toml_config(path: Path) -> ConfigJSON:
    """Load configuration from TOML file"""
    try:
        if sys.version_info >= (3, 11):
            import tomllib  # type: ignore[attr-defined]

            data = tomllib.loads(path.read_text(encoding="utf-8"))
            tool = cast(Dict[str, Any], data.get("tool") or {})
            section = cast(Dict[str, Any], tool.get("pycpx") or {})
            return _normalize_config(section)
    except Exception:
        pass
    return cast(ConfigJSON, {})


def load_config(config_path: Optional[Path]) -> ConfigJSON:
    """Load configuration from file"""
    # Explicit path handling
    if config_path:
        if not config_path.exists():
            return cast(ConfigJSON, {})

        if config_path.suffix.lower() == ".json":
            return _load_json_config(config_path)
        if config_path.suffix.lower() == ".toml":
            return _load_toml_config(config_path)
        return cast(ConfigJSON, {})

    # Default search: .pycpx.json then pyproject.toml
    cwd = Path(".").resolve()
    json_path = cwd / ".pycpx.json"
    if json_path.exists():
        return _load_json_config(json_path)

    pyproj = cwd / "pyproject.toml"
    if pyproj.exists():
        return _load_toml_config(pyproj)

    return cast(ConfigJSON, {})


def merge_thresholds(cfg: ConfigJSON, args: argparse.Namespace) -> Thresholds:
    """Merge thresholds from config file and CLI arguments"""
    t_cfg: ConfigThresholds = cast(ConfigThresholds, cfg.get("thresholds", {}))

    def coerce(v):
        if v is None:
            return None
        try:
            return int(v)
        except Exception:
            return None

    t = Thresholds(
        # Scope line thresholds by level
        max_function_scope=coerce(
            t_cfg.get("max_function_scope", t_cfg.get("max_scope", 200))
        ),
        max_class_scope=coerce(t_cfg.get("max_class_scope", 1000)),
        max_module_scope=coerce(t_cfg.get("max_module_scope", 5000)),
        # Complexity thresholds
        max_cyclomatic_complexity=coerce(t_cfg.get("max_cyclomatic_complexity", 10)),
        max_cognitive_complexity=coerce(t_cfg.get("max_cognitive_complexity", 15)),
        # New metric thresholds
        max_argument_complexity=coerce(t_cfg.get("max_argument_complexity", 6)),
        max_naming_complexity=coerce(t_cfg.get("max_naming_complexity", 4)),
    )

    # CLI argument overrides
    cli_overrides = [
        # Scope line overrides
        ("max_function_scope", "max_function_scope"),
        ("max_class_scope", "max_class_scope"),
        ("max_module_scope", "max_module_scope"),
        # Complexity overrides
        ("max_cyclomatic_complexity", "max_cyclomatic_complexity"),
        ("max_cognitive_complexity", "max_cognitive_complexity"),
        # New metric overrides
        ("max_argument_complexity", "max_argument_complexity"),
        ("max_naming_complexity", "max_naming_complexity"),
    ]

    for arg_name, threshold_attr in cli_overrides:
        if getattr(args, arg_name, None) is not None:
            setattr(t, threshold_attr, getattr(args, arg_name))

    return t


def merge_excludes(
    cfg: ConfigJSON, args: argparse.Namespace
) -> Tuple[Optional[List[str]], Optional[bool]]:
    """Merge exclude directories and include_hidden settings"""
    exclude_dirs_cfg = None
    include_hidden_cfg = None

    # Handle new 'exclude' field (preferred)
    if isinstance(cfg.get("exclude"), list):
        exclude_dirs_cfg = [str(x) for x in cast(List[Any], cfg.get("exclude", []))]
    # Fall back to legacy 'exclude_dirs' for backward compatibility
    elif isinstance(cfg.get("exclude_dirs"), list):
        exclude_dirs_cfg = [
            str(x) for x in cast(List[Any], cfg.get("exclude_dirs", []))
        ]

    if "include_hidden" in cfg:
        include_hidden_cfg = bool(cast(Any, cfg["include_hidden"]))
    exclude_dirs = exclude_dirs_cfg or None
    if args.exclude_dir:
        exclude_dirs = (exclude_dirs or []) + args.exclude_dir
    include_hidden = include_hidden_cfg
    if args.include_hidden:
        include_hidden = True
    return exclude_dirs, include_hidden
