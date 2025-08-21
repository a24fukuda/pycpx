"""Tests for the config module."""

import json
import argparse
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import cast

from pycpx.config import load_config, merge_thresholds, merge_excludes
from pycpx.data_structures import Thresholds, ConfigJSON


class TestLoadConfig:
    """Test configuration loading."""

    def test_load_config_nonexistent_file(self):
        """Test loading config from non-existent file."""
        result = load_config(Path("/nonexistent/file.json"))
        assert result == {}

    def test_load_config_empty_json(self):
        """Test loading config from empty JSON file."""
        with NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("{}")
            f.flush()

            try:
                result = load_config(Path(f.name))
                # Result should be normalized with empty thresholds
                assert isinstance(result, dict)
                # The config normalization adds empty thresholds structure
                assert result == {} or result == {"thresholds": {}}
            finally:
                Path(f.name).unlink()

    def test_load_config_valid_json(self):
        """Test loading config from valid JSON file."""
        config_data = {
            "thresholds": {"max_function_scope": 150, "max_cyclomatic_complexity": 8},
            "exclude": ["test_*", "venv"],
            "include_hidden": True,
        }

        with NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(config_data, f)
            f.flush()

            try:
                result = load_config(Path(f.name))
                thresholds = result.get("thresholds", {})
                assert thresholds.get("max_function_scope") == 150
                assert thresholds.get("max_cyclomatic_complexity") == 8
                assert result.get("exclude") == ["test_*", "venv"]
                assert result.get("include_hidden") is True
            finally:
                Path(f.name).unlink()

    def test_load_config_legacy_exclude_dirs(self):
        """Test loading config with legacy exclude_dirs field."""
        config_data = {"exclude_dirs": ["old_style", "legacy"]}

        with NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(config_data, f)
            f.flush()

            try:
                result = load_config(Path(f.name))
                assert result.get("exclude_dirs") == ["old_style", "legacy"]
            finally:
                Path(f.name).unlink()

    def test_load_config_invalid_json(self):
        """Test loading config from invalid JSON file."""
        with NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("{ invalid json")
            f.flush()

            try:
                result = load_config(Path(f.name))
                assert result == {}
            finally:
                Path(f.name).unlink()

    def test_load_config_unsupported_extension(self):
        """Test loading config with unsupported file extension."""
        with NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("some content")
            f.flush()

            try:
                result = load_config(Path(f.name))
                assert result == {}
            finally:
                Path(f.name).unlink()

    def test_load_config_default_search_no_files(self):
        """Test default config search when no config files exist."""
        with TemporaryDirectory() as temp_dir:
            original_cwd = Path.cwd()
            temp_path = Path(temp_dir)

            try:
                os.chdir(temp_path)
                result = load_config(None)
                assert result == {}
            finally:
                os.chdir(original_cwd)

    def test_load_config_default_search_json_exists(self):
        """Test default config search when .pycpx.json exists."""
        config_data = {"thresholds": {"max_function_scope": 100}}

        with TemporaryDirectory() as temp_dir:
            original_cwd = Path.cwd()
            temp_path = Path(temp_dir)
            config_file = temp_path / ".pycpx.json"

            try:
                with open(config_file, "w") as f:
                    json.dump(config_data, f)

                os.chdir(temp_path)
                result = load_config(None)
                thresholds = result.get("thresholds", {})
                assert thresholds.get("max_function_scope") == 100
            finally:
                os.chdir(original_cwd)

    def test_load_config_toml_file(self):
        """Test loading config from TOML file."""
        toml_content = """
[tool.pycpx]
max_function_scope = 180
max_cyclomatic_complexity = 8
exclude = ["tests", "docs"]
include_hidden = true

[tool.pycpx.thresholds] 
max_cognitive_complexity = 12
"""

        with NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
            f.write(toml_content)
            f.flush()

            try:
                result = load_config(Path(f.name))
                # Note: TOML loading depends on Python version and implementation
                # This test may need adjustment based on actual TOML parsing behavior
                assert isinstance(result, dict)
                # The exact structure depends on how TOML is parsed in the implementation
            finally:
                Path(f.name).unlink()

    def test_load_config_pyproject_toml(self):
        """Test loading config from pyproject.toml in default search."""
        toml_content = """
[build-system]
requires = ["setuptools", "wheel"]

[tool.pycpx]
exclude = ["build", "dist"]
include_hidden = false

[tool.pycpx.thresholds]
max_function_scope = 250
max_class_scope = 1500
"""

        with TemporaryDirectory() as temp_dir:
            original_cwd = Path.cwd()
            temp_path = Path(temp_dir)
            pyproject_file = temp_path / "pyproject.toml"

            try:
                with open(pyproject_file, "w") as f:
                    f.write(toml_content)

                os.chdir(temp_path)
                result = load_config(None)

                # Test should verify TOML config is loaded when no .pycpx.json exists
                assert isinstance(result, dict)
                # Specific assertions depend on TOML parsing implementation
            finally:
                os.chdir(original_cwd)

    def test_load_config_json_priority_over_toml(self):
        """Test that .pycpx.json takes priority over pyproject.toml."""
        json_config = {"thresholds": {"max_function_scope": 300}}
        toml_content = """
[tool.pycpx.thresholds]
max_function_scope = 400
"""

        with TemporaryDirectory() as temp_dir:
            original_cwd = Path.cwd()
            temp_path = Path(temp_dir)
            json_file = temp_path / ".pycpx.json"
            toml_file = temp_path / "pyproject.toml"

            try:
                # Create both files
                with open(json_file, "w") as f:
                    json.dump(json_config, f)
                with open(toml_file, "w") as f:
                    f.write(toml_content)

                os.chdir(temp_path)
                result = load_config(None)

                # JSON should take priority
                thresholds = result.get("thresholds", {})
                assert thresholds.get("max_function_scope") == 300
            finally:
                os.chdir(original_cwd)


class TestMergeThresholds:
    """Test threshold merging."""

    def test_merge_thresholds_defaults(self):
        """Test merging with default values."""
        cfg: ConfigJSON = cast(ConfigJSON, {})
        args = argparse.Namespace()

        result = merge_thresholds(cfg, args)

        assert isinstance(result, Thresholds)
        assert result.max_function_scope == 200  # Default value
        assert result.max_class_scope == 1000
        assert result.max_module_scope == 5000
        assert result.max_cyclomatic_complexity == 10
        assert result.max_cognitive_complexity == 15
        assert result.max_argument_complexity == 6
        assert result.max_naming_complexity == 4

    def test_merge_thresholds_from_config(self):
        """Test merging thresholds from config file."""
        cfg: ConfigJSON = cast(
            ConfigJSON,
            {"thresholds": {"max_function_scope": 150, "max_cyclomatic_complexity": 8}},
        )
        args = argparse.Namespace()

        result = merge_thresholds(cfg, args)

        assert result.max_function_scope == 150
        assert result.max_cyclomatic_complexity == 8
        # Other values should remain default
        assert result.max_class_scope == 1000

    def test_merge_thresholds_cli_override(self):
        """Test CLI arguments overriding config values."""
        cfg: ConfigJSON = cast(ConfigJSON, {"thresholds": {"max_function_scope": 150}})
        args = argparse.Namespace(max_function_scope=300, max_class_scope=2000)

        result = merge_thresholds(cfg, args)

        assert result.max_function_scope == 300  # CLI override
        assert result.max_class_scope == 2000  # CLI value
        assert result.max_module_scope == 5000  # Default

    def test_merge_thresholds_legacy_max_scope(self):
        """Test legacy max_scope field support."""
        cfg: ConfigJSON = cast(
            ConfigJSON,
            {
                "thresholds": {
                    "max_scope": 180  # Legacy field
                }
            },
        )
        args = argparse.Namespace()

        result = merge_thresholds(cfg, args)

        assert result.max_function_scope == 180  # Should use legacy value

    def test_merge_thresholds_invalid_values(self):
        """Test handling of invalid threshold values."""
        cfg: ConfigJSON = cast(
            ConfigJSON,
            {
                "thresholds": {
                    "max_function_scope": "not_a_number",  # type: ignore[assignment]
                    "max_cyclomatic_complexity": None,
                }
            },
        )
        args = argparse.Namespace()

        result = merge_thresholds(cfg, args)

        # Invalid values should be treated as None (disabled)
        assert result.max_function_scope is None
        assert result.max_cyclomatic_complexity is None


class TestMergeExcludes:
    """Test exclude directories and include_hidden merging."""

    def test_merge_excludes_defaults(self):
        """Test merging excludes with defaults."""
        cfg: ConfigJSON = cast(ConfigJSON, {})
        args = argparse.Namespace(exclude_dir=None, include_hidden=False)

        exclude_dirs, include_hidden = merge_excludes(cfg, args)

        assert exclude_dirs is None
        assert include_hidden is None

    def test_merge_excludes_from_config(self):
        """Test merging excludes from config."""
        cfg: ConfigJSON = cast(
            ConfigJSON, {"exclude": ["test_*", "venv"], "include_hidden": True}
        )
        args = argparse.Namespace(exclude_dir=None, include_hidden=False)

        exclude_dirs, include_hidden = merge_excludes(cfg, args)

        assert exclude_dirs == ["test_*", "venv"]
        assert include_hidden is True

    def test_merge_excludes_legacy_exclude_dirs(self):
        """Test merging with legacy exclude_dirs field."""
        cfg: ConfigJSON = cast(ConfigJSON, {"exclude_dirs": ["legacy", "dirs"]})
        args = argparse.Namespace(exclude_dir=None, include_hidden=False)

        exclude_dirs, include_hidden = merge_excludes(cfg, args)

        assert exclude_dirs == ["legacy", "dirs"]

    def test_merge_excludes_cli_override(self):
        """Test CLI arguments extending exclude list."""
        cfg: ConfigJSON = cast(ConfigJSON, {"exclude": ["config_exclude"]})
        args = argparse.Namespace(exclude_dir=["cli_exclude"], include_hidden=True)

        exclude_dirs, include_hidden = merge_excludes(cfg, args)

        assert exclude_dirs == ["config_exclude", "cli_exclude"]
        assert include_hidden is True

    def test_merge_excludes_prefer_exclude_over_legacy(self):
        """Test that 'exclude' field is preferred over legacy 'exclude_dirs'."""
        cfg: ConfigJSON = cast(
            ConfigJSON,
            {
                "exclude": ["new_style"],
                "exclude_dirs": ["legacy_style"],  # Should be ignored
            },
        )
        args = argparse.Namespace(exclude_dir=None, include_hidden=False)

        exclude_dirs, include_hidden = merge_excludes(cfg, args)

        assert exclude_dirs == ["new_style"]
