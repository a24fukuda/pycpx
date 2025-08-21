"""Tests for the formatters module."""

import json

from pycpx.formatters import (
    format_module_table,
    format_class_table,
    format_method_table,
    format_violations_table,
    to_jsonable,
)
from pycpx.data_structures import (
    FunctionMetrics,
    ClassMetrics,
    ModuleMetrics,
    ViolationId,
    SubjectKind,
)


class TestTableFormatters:
    """Test table formatting functions."""

    def create_sample_function_metrics(self, name="test_func", **kwargs):
        """Helper to create FunctionMetrics for testing."""
        defaults = {
            "qualname": name,
            "lineno": 1,
            "end_lineno": 10,
            "lines": 10,
            "is_method": False,
            "is_async": False,
            "cyclomatic_complexity": 3,
            "cognitive_complexity": 2,
            "argument_complexity": 1,
            "naming_complexity": 1,
            "class_name": None,
        }
        defaults.update(kwargs)
        return FunctionMetrics(**defaults)

    def create_sample_class_metrics(self, name="TestClass", **kwargs):
        """Helper to create ClassMetrics for testing."""
        defaults = {
            "name": name,
            "lineno": 1,
            "end_lineno": 50,
            "lines": 50,
            "num_methods": 0,
            "methods": [],
        }
        defaults.update(kwargs)
        return ClassMetrics(**defaults)

    def create_sample_module_metrics(self, path="test.py", **kwargs):
        """Helper to create ModuleMetrics for testing."""
        defaults = {
            "path": path,
            "total_lines": 100,
            "num_classes": 0,
            "num_functions": 0,
            "num_methods": 0,
            "max_scope_lines": 50,
            "classes": [],
            "functions": [],
        }
        defaults.update(kwargs)
        return ModuleMetrics(**defaults)

    def test_format_module_table_empty(self):
        """Test formatting empty module list."""
        result = format_module_table([])
        assert "Module" in result
        assert "Lines" in result
        assert "Classes" in result
        assert "Functions" in result
        assert "Methods" in result
        assert "MaxScopeLines" in result
        # Empty table should still render headers and separators
        lines = result.split("\n")
        assert len(lines) >= 2  # At least header and separator

    def test_format_module_table_single_module(self):
        """Test formatting single module."""
        module = self.create_sample_module_metrics(
            path="example.py",
            total_lines=200,
            num_classes=2,
            num_functions=3,
            num_methods=5,
            max_scope_lines=150,
        )

        result = format_module_table([module])
        lines = result.split("\n")

        # Check table structure
        assert len(lines) == 3  # Header + separator + data row

        # Check header row contains all expected columns
        header_row = lines[0]
        expected_headers = [
            "Module",
            "Lines",
            "Classes",
            "Functions",
            "Methods",
            "MaxScopeLines",
        ]
        for header in expected_headers:
            assert header in header_row

        # Check separator row (should contain dashes and pipes)
        separator_row = lines[1]
        assert "-" in separator_row and "+" in separator_row

        # Check data row contains expected values
        data_row = lines[2]
        expected_values = ["example.py", "200", "2", "3", "5", "150"]
        for value in expected_values:
            assert value in data_row

    def test_format_table_structure_consistency(self):
        """Test that table structure is consistent."""
        # Test with multiple modules
        modules = [
            self.create_sample_module_metrics(
                path="module1.py",
                total_lines=100,
                num_classes=1,
                num_functions=2,
                num_methods=3,
                max_scope_lines=50,
            ),
            self.create_sample_module_metrics(
                path="module2.py",
                total_lines=200,
                num_classes=2,
                num_functions=4,
                num_methods=6,
                max_scope_lines=80,
            ),
        ]

        result = format_module_table(modules)
        lines = result.split("\n")

        # Should have header + separator + 2 data rows
        assert len(lines) == 4

        # All non-separator rows should have same number of columns (indicated by pipe separators)
        non_separator_lines = [
            line
            for line in lines
            if line.strip() and not set(line.strip()) <= {"-", "+"}
        ]
        pipe_counts = [line.count("|") for line in non_separator_lines]
        assert len(set(pipe_counts)) == 1  # All should be the same

        # Check that both modules are represented
        table_text = "\n".join(lines)
        assert "module1.py" in table_text
        assert "module2.py" in table_text

    def test_format_class_table_empty(self):
        """Test formatting empty class list."""
        module = self.create_sample_module_metrics()
        result = format_class_table([module])

        assert "Module" in result
        assert "Class" in result
        assert "LineStart" in result
        assert "LineEnd" in result
        assert "ScopeLines" in result
        assert "Methods" in result
        # Empty table should still render headers
        lines = result.split("\n")
        assert len(lines) >= 2

    def test_format_class_table_with_classes(self):
        """Test formatting classes."""
        cls = self.create_sample_class_metrics(
            name="ExampleClass", lineno=10, end_lineno=60, lines=51, num_methods=3
        )
        module = self.create_sample_module_metrics(
            path="example.py", classes=[cls], num_classes=1
        )

        result = format_class_table([module])
        lines = result.split("\n")

        # Find data row
        data_row = lines[2]
        assert "example.py" in data_row
        assert "ExampleClass" in data_row
        assert "10" in data_row
        assert "60" in data_row
        assert "51" in data_row
        assert "3" in data_row

    def test_format_method_table_empty(self):
        """Test formatting empty method/function list."""
        module = self.create_sample_module_metrics()
        result = format_method_table([module])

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
        for header in headers:
            assert header in result
        # Empty table should still render headers
        lines = result.split("\n")
        assert len(lines) >= 2

    def test_format_method_table_with_functions(self):
        """Test formatting functions."""
        func = self.create_sample_function_metrics(
            qualname="example_function",
            lineno=5,
            end_lineno=25,
            lines=21,
            cyclomatic_complexity=4,
            cognitive_complexity=3,
            argument_complexity=2,
            naming_complexity=1,
        )
        module = self.create_sample_module_metrics(
            path="example.py", functions=[func], num_functions=1
        )

        result = format_method_table([module])
        lines = result.split("\n")

        data_row = lines[2]
        assert "example.py" in data_row
        assert "example_function" in data_row
        assert "5" in data_row
        assert "25" in data_row
        assert "21" in data_row
        assert "4" in data_row
        assert "3" in data_row
        assert "2" in data_row
        assert "1" in data_row

    def test_format_method_table_with_methods(self):
        """Test formatting methods."""
        method = self.create_sample_function_metrics(
            qualname="TestClass.test_method", is_method=True, class_name="TestClass"
        )
        cls = self.create_sample_class_metrics(methods=[method])
        module = self.create_sample_module_metrics(classes=[cls])

        result = format_method_table([module])
        assert "TestClass.test_method" in result

    def test_format_violations_table_empty(self):
        """Test formatting empty violations list."""
        result = format_violations_table([])

        headers = [
            "Rule",
            "Module",
            "QualName",
            "LineStart",
            "LineEnd",
            "Value",
            "Threshold",
        ]
        for header in headers:
            assert header in result
        # Empty table should still render headers
        lines = result.split("\n")
        assert len(lines) >= 2

    def test_format_violations_table_with_violations(self):
        """Test formatting violations."""
        from pycpx.data_structures import Violation
        from typing import cast, List

        violations = cast(
            List[Violation],
            [
                {
                    "id": ViolationId.PCX002,
                    "title": "Max function scope lines exceeded",
                    "message": "test_func: function scope lines 150 > 100",
                    "location": {"path": "test.py", "start": 1, "end": 150},
                    "subject": {"qualname": "test_func", "kind": SubjectKind.FUNCTION},
                    "metrics": {"scope_lines": 150},
                    "threshold": 100,
                }
            ],
        )

        result = format_violations_table(violations)
        lines = result.split("\n")

        data_row = lines[2]
        assert "PCX002" in data_row
        assert "test.py" in data_row
        assert "test_func" in data_row
        assert "1" in data_row
        assert "150" in data_row
        assert "100" in data_row

    def test_format_violations_table_different_metrics(self):
        """Test formatting violations with different metric types."""
        from pycpx.data_structures import Violation
        from typing import cast, List

        violations = cast(
            List[Violation],
            [
                {
                    "id": ViolationId.CCX001,
                    "title": "Cyclomatic complexity exceeded",
                    "message": "complex_func: cyclomatic complexity 15 > 10",
                    "location": {"path": "test.py", "start": 1, "end": 50},
                    "subject": {
                        "qualname": "complex_func",
                        "kind": SubjectKind.FUNCTION,
                    },
                    "metrics": {"cyclomatic_complexity": 15},
                    "threshold": 10,
                },
                {
                    "id": ViolationId.COG001,
                    "title": "Cognitive complexity exceeded",
                    "message": "another_func: cognitive complexity 20 > 15",
                    "location": {"path": "test.py", "start": 51, "end": 100},
                    "subject": {
                        "qualname": "another_func",
                        "kind": SubjectKind.FUNCTION,
                    },
                    "metrics": {"cognitive_complexity": 20},
                    "threshold": 15,
                },
            ],
        )

        result = format_violations_table(violations)

        assert "CCX001" in result
        assert "COG001" in result
        assert "complex_func" in result
        assert "another_func" in result
        assert "15" in result
        assert "20" in result


class TestJSONFormatter:
    """Test JSON formatting function."""

    def create_sample_data(self):
        """Create sample data for JSON testing."""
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

        method = FunctionMetrics(
            qualname="TestClass.test_method",
            lineno=15,
            end_lineno=25,
            lines=11,
            is_method=True,
            is_async=True,
            cyclomatic_complexity=4,
            cognitive_complexity=3,
            argument_complexity=2,
            naming_complexity=1,
            class_name="TestClass",
        )

        cls = ClassMetrics(
            name="TestClass",
            lineno=12,
            end_lineno=30,
            lines=19,
            num_methods=1,
            methods=[method],
        )

        module = ModuleMetrics(
            path="test.py",
            total_lines=100,
            num_classes=1,
            num_functions=1,
            num_methods=1,
            max_scope_lines=19,
            classes=[cls],
            functions=[func],
        )

        return module

    def test_to_jsonable_basic(self):
        """Test basic JSON conversion without details."""
        module = self.create_sample_data()

        result = to_jsonable([module], include_details=False)

        assert "modules" in result
        assert "summary" in result
        assert len(result["modules"]) == 1

        modules_list = result.get("modules", [])
        module_json = modules_list[0]
        assert module_json.get("path") == "test.py"
        assert module_json.get("total_lines") == 100
        assert module_json.get("num_classes") == 1
        assert module_json.get("num_functions") == 1
        assert module_json.get("num_methods") == 1
        assert module_json.get("max_scope_lines") == 19

        # Should not include details
        assert "classes" not in module_json
        assert "functions" not in module_json

    def test_to_jsonable_with_details(self):
        """Test JSON conversion with detailed information."""
        module = self.create_sample_data()

        result = to_jsonable([module], include_details=True)

        modules_list = result.get("modules", [])
        module_json = modules_list[0]

        # Should include details
        assert "classes" in module_json
        assert "functions" in module_json

        # Check function details
        func_json = module_json["functions"][0]
        assert func_json["qualname"] == "test_func"
        assert func_json["lines"] == 10
        assert func_json["is_method"] is False
        assert func_json["is_async"] is False
        assert func_json["cyclomatic_complexity"] == 3
        assert func_json["scope_lines"] == 10

        # Check class details
        class_json = module_json["classes"][0]
        assert class_json["name"] == "TestClass"
        assert class_json["lines"] == 19
        assert class_json["num_methods"] == 1
        assert class_json["scope_lines"] == 19

        # Check method details
        method_json = class_json["methods"][0]
        assert method_json["qualname"] == "TestClass.test_method"
        assert method_json["is_method"] is True
        assert method_json["is_async"] is True
        assert method_json["class_name"] == "TestClass"

    def test_to_jsonable_with_violations(self):
        """Test JSON conversion with violations."""
        from pycpx.data_structures import Violation
        from typing import cast, List

        module = self.create_sample_data()
        violations = cast(
            List[Violation],
            [
                {
                    "id": ViolationId.PCX002,
                    "title": "Max function scope lines exceeded",
                    "message": "test_func: function scope lines 150 > 100",
                    "location": {"path": "test.py", "start": 1, "end": 150},
                    "subject": {"qualname": "test_func", "kind": SubjectKind.FUNCTION},
                    "metrics": {"scope_lines": 150},
                    "threshold": 100,
                }
            ],
        )

        result = to_jsonable([module], include_details=False, violations=violations)

        assert "violations" in result
        violations_list = result.get("violations", [])
        assert len(violations_list) == 1
        assert violations_list[0]["id"] == ViolationId.PCX002

    def test_to_jsonable_summary(self):
        """Test that summary information is included correctly."""
        module1 = ModuleMetrics(
            path="module1.py",
            total_lines=100,
            num_classes=1,
            num_functions=2,
            num_methods=3,
            max_scope_lines=50,
            classes=[],
            functions=[],
        )

        module2 = ModuleMetrics(
            path="module2.py",
            total_lines=200,
            num_classes=2,
            num_functions=1,
            num_methods=4,
            max_scope_lines=80,
            classes=[],
            functions=[],
        )

        result = to_jsonable([module1, module2], include_details=False)

        summary = result.get("summary", {})
        assert summary["files_analyzed"] == 2
        assert summary["total_lines"] == 300
        assert summary["total_modules"] == 2
        assert summary["total_classes"] == 3
        assert summary["total_functions"] == 3
        assert summary["total_methods"] == 7
        assert summary["project_max_scope_lines"] == 80

    def test_to_jsonable_is_serializable(self):
        """Test that the result is JSON serializable."""
        module = self.create_sample_data()

        result = to_jsonable([module], include_details=True)

        # Should not raise an exception
        json_str = json.dumps(result)
        assert len(json_str) > 0

        # Should be able to parse back
        parsed = json.loads(json_str)
        assert parsed["modules"][0]["path"] == "test.py"
