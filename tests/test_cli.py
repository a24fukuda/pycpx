"""Tests for the CLI module."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from unittest.mock import patch, MagicMock

import pytest

from pycpx.cli import (
    create_argument_parser,
    get_python_files,
    analyze_files,
    print_table_output,
    run_cli,
)
from pycpx.data_structures import ModuleMetrics, FunctionMetrics
from pycpx.utils import FileSearchConfig


class TestCreateArgumentParser:
    """Test argument parser creation."""

    def test_create_argument_parser_basic(self):
        """Test basic argument parser creation."""
        parser = create_argument_parser()
        assert isinstance(parser, argparse.ArgumentParser)

        # Test default arguments
        args = parser.parse_args([])
        assert args.path == "."
        assert args.json_out is False
        assert args.details is False
        assert args.by_class is False
        assert args.by_method is False
        assert args.include_hidden is False
        assert args.exclude_dir is None
        assert args.config is None
        assert args.version is False

    def test_create_argument_parser_all_args(self):
        """Test parser with all arguments."""
        parser = create_argument_parser()

        args = parser.parse_args(
            [
                "src/",
                "--json",
                "--details",
                "--by-class",
                "--by-method",
                "--include-hidden",
                "--exclude-dir",
                "test",
                "--exclude-dir",
                "venv",
                "--config",
                "config.json",
                "--max-function-scope",
                "150",
                "--max-class-scope",
                "2000",
                "--max-module-scope",
                "10000",
                "--max-cyclomatic-complexity",
                "8",
                "--max-cognitive-complexity",
                "12",
                "--max-argument-complexity",
                "5",
                "--max-naming-complexity",
                "3",
                "--version",
            ]
        )

        assert args.path == "src/"
        assert args.json_out is True
        assert args.details is True
        assert args.by_class is True
        assert args.by_method is True
        assert args.include_hidden is True
        assert args.exclude_dir == ["test", "venv"]
        assert args.config == "config.json"
        assert args.max_function_scope == 150
        assert args.max_class_scope == 2000
        assert args.max_module_scope == 10000
        assert args.max_cyclomatic_complexity == 8
        assert args.max_cognitive_complexity == 12
        assert args.max_argument_complexity == 5
        assert args.max_naming_complexity == 3
        assert args.version is True

    def test_create_argument_parser_optional_path(self):
        """Test parser with optional path argument."""
        parser = create_argument_parser()

        # No path specified - should use default
        args = parser.parse_args([])
        assert args.path == "."

        # Path specified
        args = parser.parse_args(["custom_path"])
        assert args.path == "custom_path"


class TestGetPythonFiles:
    """Test get_python_files function."""

    def test_get_python_files_single_file(self):
        """Test getting single Python file."""
        with NamedTemporaryFile(suffix=".py", delete=False) as f:
            f.write(b"# test file")
            f.flush()

            try:
                config = FileSearchConfig()
                files = get_python_files(f.name, config)
                assert len(files) == 1
                assert files[0].name.endswith(".py")
            finally:
                Path(f.name).unlink()

    def test_get_python_files_directory(self):
        """Test getting Python files from directory."""
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create Python files
            (temp_path / "file1.py").write_text("# file 1")
            (temp_path / "file2.py").write_text("# file 2")

            # Create subdirectory with Python file
            sub_dir = temp_path / "sub"
            sub_dir.mkdir()
            (sub_dir / "file3.py").write_text("# file 3")

            # Create non-Python file
            (temp_path / "readme.txt").write_text("readme")

            config = FileSearchConfig()
            files = get_python_files(str(temp_path), config)

            file_names = [f.name for f in files]
            assert "file1.py" in file_names
            assert "file2.py" in file_names
            assert "file3.py" in file_names
            assert "readme.txt" not in file_names

    def test_get_python_files_nonexistent_path(self):
        """Test getting files from nonexistent path."""
        config = FileSearchConfig()
        files = get_python_files("/nonexistent/path", config)
        assert len(files) == 0


class TestAnalyzeFiles:
    """Test analyze_files function."""

    def test_analyze_files_success(self):
        """Test successful file analysis."""
        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write("""
def test_function():
    return 42

class TestClass:
    def test_method(self):
        return 1
""")
            f.flush()

            try:
                files = [Path(f.name)]
                modules = analyze_files(files)

                assert len(modules) == 1
                module = modules[0]
                assert isinstance(module, ModuleMetrics)
                assert module.num_functions == 1
                assert module.num_classes == 1
                assert module.num_methods == 1
            finally:
                Path(f.name).unlink()

    def test_analyze_files_with_invalid_file(self):
        """Test analysis with invalid file."""
        files = [Path("/nonexistent/file.py")]
        modules = analyze_files(files)
        assert len(modules) == 0

    def test_analyze_files_mixed_valid_invalid(self):
        """Test analysis with mix of valid and invalid files."""
        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write("def valid_function(): pass")
            f.flush()

            try:
                files = [Path(f.name), Path("/nonexistent/file.py")]
                modules = analyze_files(files)

                # Should get only the valid file
                assert len(modules) == 1
                assert modules[0].num_functions == 1
            finally:
                Path(f.name).unlink()


class TestPrintTableOutput:
    """Test print_table_output function."""

    def create_sample_module(self):
        """Create sample module for testing."""
        func = FunctionMetrics(
            qualname="test_func",
            lineno=1,
            end_lineno=10,
            lines=10,
            is_method=False,
            is_async=False,
            cyclomatic_complexity=3,
            cognitive_complexity=2,
            argument_complexity=1,
            naming_complexity=1,
        )

        return ModuleMetrics(
            path="test.py",
            total_lines=50,
            num_classes=0,
            num_functions=1,
            num_methods=0,
            max_scope_lines=10,
            classes=[],
            functions=[func],
        )

    @patch("builtins.print")
    def test_print_table_output_basic(self, mock_print):
        """Test basic table output."""
        modules = [self.create_sample_module()]
        args = argparse.Namespace(by_class=False, by_method=False)

        print_table_output(modules, args)

        # Should print module table and project summary
        assert mock_print.call_count >= 2

        # Check that module table was printed
        calls = [str(call) for call in mock_print.call_args_list]
        table_printed = any("Module" in call for call in calls)
        assert table_printed

    @patch("builtins.print")
    def test_print_table_output_with_class_table(self, mock_print):
        """Test table output with class table."""
        modules = [self.create_sample_module()]
        args = argparse.Namespace(by_class=True, by_method=False)

        print_table_output(modules, args)

        # Should print additional class table - check if "Per-Class" appears in any call
        all_calls_str = " ".join(str(call) for call in mock_print.call_args_list)
        assert "Per-Class" in all_calls_str

    @patch("builtins.print")
    def test_print_table_output_with_method_table(self, mock_print):
        """Test table output with method table."""
        modules = [self.create_sample_module()]
        args = argparse.Namespace(by_class=False, by_method=True)

        print_table_output(modules, args)

        # Should print additional method table
        calls = [str(call) for call in mock_print.call_args_list]
        method_table_printed = any("Per-Method" in call for call in calls)
        assert method_table_printed


class TestRunCLI:
    """Test run_cli function."""

    @patch("sys.argv", ["pycpx", "--version"])
    @patch("builtins.print")
    def test_run_cli_version(self, mock_print):
        """Test CLI version output."""
        run_cli()
        mock_print.assert_called_with("PyCpx 1.0.0")

    @patch("sys.argv", ["pycpx", "/nonexistent/path"])
    @patch("builtins.print")
    def test_run_cli_no_files_found(self, mock_print):
        """Test CLI with no files found."""
        run_cli()
        mock_print.assert_called_with("No Python files found.")

    @patch("sys.argv", ["pycpx"])
    @patch("pycpx.cli._analyze_project")
    @patch("pycpx.cli._output_results")
    def test_run_cli_normal_execution(self, mock_output, mock_analyze):
        """Test normal CLI execution flow."""
        # Mock successful analysis
        mock_modules = [MagicMock()]
        mock_analyze.return_value = mock_modules

        run_cli()

        # Should call analysis and output
        mock_analyze.assert_called_once()
        mock_output.assert_called_once()

    def test_run_cli_integration_with_temp_file(self):
        """Integration test with temporary file."""
        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write("""
def simple_function():
    return 42
""")
            f.flush()

            try:
                with patch("sys.argv", ["pycpx", f.name]):
                    with patch("builtins.print") as mock_print:
                        run_cli()

                        # Should print module table and summary
                        calls = [str(call) for call in mock_print.call_args_list]
                        module_table_printed = any("Module" in call for call in calls)
                        summary_printed = any(
                            "Project summary" in call for call in calls
                        )

                        assert module_table_printed
                        assert summary_printed
            finally:
                Path(f.name).unlink()

    def test_run_cli_json_output(self):
        """Test CLI with JSON output."""
        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write("def test(): pass")
            f.flush()

            try:
                with patch("sys.argv", ["pycpx", f.name, "--json"]):
                    with patch("builtins.print") as mock_print:
                        run_cli()

                        # Should print JSON output
                        output = mock_print.call_args[0][0]

                        # Should be valid JSON
                        parsed = json.loads(output)
                        assert "modules" in parsed
                        assert "summary" in parsed
            finally:
                Path(f.name).unlink()

    @patch("sys.argv", ["pycpx"])
    @patch("pycpx.cli._analyze_project")
    def test_run_cli_no_modules_analyzed(self, mock_analyze):
        """Test CLI when no modules are analyzed."""
        mock_analyze.return_value = None

        # Should not raise exception
        run_cli()

    def test_run_cli_exit_code_with_violations(self):
        """Test that CLI exits with code 2 when violations are found."""
        # Create a file with violations
        violation_source = """
def overly_complex_function_with_very_long_name_that_exceeds_limits(
    param1, param2=None, param3=None, param4=None, param5=None,
    *args, **kwargs):
    # This function has multiple violations:
    # - Too many arguments (ARG001)
    # - Function name too long (NAM001)  
    # - High complexity due to nested conditions
    if param1:
        if param2:
            if param3:
                if param4:
                    if param5:
                        for i in range(100):
                            if i % 2:
                                for j in range(50):
                                    if j % 3:
                                        result = complex_calculation(i, j)
                                        if result > 0:
                                            return result
    return None
"""

        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(violation_source)
            f.flush()

            try:
                with patch("sys.argv", ["pycpx", f.name]):
                    with pytest.raises(SystemExit) as exc_info:
                        run_cli()

                    # Should exit with code 2 for violations
                    assert exc_info.value.code == 2
            finally:
                Path(f.name).unlink()

    def test_run_cli_exit_code_no_violations(self):
        """Test that CLI exits with code 0 when no violations found."""
        clean_source = '''
def simple_function():
    """A simple function with no violations."""
    return 42

class SimpleClass:
    """A simple class with no violations."""
    
    def simple_method(self):
        """A simple method."""
        return self
'''

        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(clean_source)
            f.flush()

            try:
                with patch("sys.argv", ["pycpx", f.name]):
                    # Should not raise SystemExit (exit code 0)
                    run_cli()
            finally:
                Path(f.name).unlink()

    def test_run_cli_json_output_with_violations(self):
        """Test JSON output includes violations and exits with code 2."""
        violation_source = """
def function_with_too_many_arguments(a, b, c, d, e, f, g, h, i, j):
    return a + b + c + d + e + f + g + h + i + j
"""

        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(violation_source)
            f.flush()

            try:
                with patch("sys.argv", ["pycpx", f.name, "--json"]):
                    with patch("builtins.print") as mock_print:
                        with pytest.raises(SystemExit) as exc_info:
                            run_cli()

                        # Should exit with code 2
                        assert exc_info.value.code == 2

                        # Should print JSON with violations
                        output = mock_print.call_args[0][0]
                        parsed = json.loads(output)

                        assert "violations" in parsed
                        assert len(parsed["violations"]) > 0
            finally:
                Path(f.name).unlink()
