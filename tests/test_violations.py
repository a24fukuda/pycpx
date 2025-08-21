"""Tests for the violations module."""

from pycpx.violations import build_violations, rule_enabled
from pycpx.data_structures import (
    FunctionMetrics,
    ClassMetrics,
    ModuleMetrics,
    Thresholds,
    ViolationId,
    SubjectKind,
)


class TestRuleEnabled:
    """Test rule_enabled function."""

    def test_rule_enabled_none(self):
        """Test rule_enabled with None value (disabled)."""
        assert rule_enabled(None) is False

    def test_rule_enabled_negative(self):
        """Test rule_enabled with negative value (disabled)."""
        assert rule_enabled(-1) is False

    def test_rule_enabled_zero(self):
        """Test rule_enabled with zero value (enabled)."""
        assert rule_enabled(0) is True

    def test_rule_enabled_positive(self):
        """Test rule_enabled with positive value (enabled)."""
        assert rule_enabled(10) is True


class TestBuildViolations:
    """Test build_violations function."""

    def create_sample_function_metrics(
        self,
        name="test_func",
        scope_lines=50,
        cyclomatic=5,
        cognitive=3,
        argument=2,
        naming=1,
        is_method=False,
        class_name=None,
    ):
        """Helper to create FunctionMetrics for testing."""
        return FunctionMetrics(
            qualname=f"{class_name}.{name}" if class_name else name,
            lineno=1,
            end_lineno=scope_lines,
            lines=scope_lines,
            is_method=is_method,
            is_async=False,
            cyclomatic_complexity=cyclomatic,
            cognitive_complexity=cognitive,
            argument_complexity=argument,
            naming_complexity=naming,
            class_name=class_name,
        )

    def create_sample_class_metrics(
        self, name="TestClass", scope_lines=200, methods=None
    ):
        """Helper to create ClassMetrics for testing."""
        if methods is None:
            methods = []
        return ClassMetrics(
            name=name,
            lineno=1,
            end_lineno=scope_lines,
            lines=scope_lines,
            num_methods=len(methods),
            methods=methods,
        )

    def create_sample_module_metrics(
        self, path="test.py", functions=None, classes=None, total_lines=100
    ):
        """Helper to create ModuleMetrics for testing."""
        if functions is None:
            functions = []
        if classes is None:
            classes = []

        max_scope = max(
            [f.scope_lines for f in functions] + [c.scope_lines for c in classes] + [0]
        )

        return ModuleMetrics(
            path=path,
            total_lines=total_lines,
            num_classes=len(classes),
            num_functions=len(functions),
            num_methods=sum(len(c.methods) for c in classes),
            max_scope_lines=max_scope,
            classes=classes,
            functions=functions,
        )

    def test_no_violations_under_thresholds(self):
        """Test no violations when all metrics are under thresholds."""
        func = self.create_sample_function_metrics(
            scope_lines=50, cyclomatic=5, cognitive=3, argument=2, naming=1
        )
        module = self.create_sample_module_metrics(functions=[func])

        thresholds = Thresholds(
            max_function_scope=100,
            max_cyclomatic_complexity=10,
            max_cognitive_complexity=10,
            max_argument_complexity=5,
            max_naming_complexity=5,
            max_class_scope=1000,
            max_module_scope=5000,
        )

        violations = build_violations([module], thresholds)
        assert len(violations) == 0

    def test_function_scope_violation(self):
        """Test function scope lines violation."""
        func = self.create_sample_function_metrics(scope_lines=150)
        module = self.create_sample_module_metrics(functions=[func])

        thresholds = Thresholds(max_function_scope=100)

        violations = build_violations([module], thresholds)
        assert len(violations) == 1

        violation = violations[0]
        assert violation["id"] == ViolationId.PCX002
        assert violation["title"] == "Max function scope lines exceeded"
        assert violation["subject"]["qualname"] == "test_func"
        assert violation["subject"]["kind"] == SubjectKind.FUNCTION
        assert violation["metrics"].get("scope_lines") == 150
        assert violation["threshold"] == 100

    def test_cyclomatic_complexity_violation(self):
        """Test cyclomatic complexity violation."""
        func = self.create_sample_function_metrics(cyclomatic=15)
        module = self.create_sample_module_metrics(functions=[func])

        thresholds = Thresholds(max_cyclomatic_complexity=10)

        violations = build_violations([module], thresholds)
        assert len(violations) == 1

        violation = violations[0]
        assert violation["id"] == ViolationId.CCX001
        assert violation["title"] == "Cyclomatic complexity exceeded"
        assert violation["metrics"].get("cyclomatic_complexity") == 15
        assert violation["threshold"] == 10

    def test_cognitive_complexity_violation(self):
        """Test cognitive complexity violation."""
        func = self.create_sample_function_metrics(cognitive=20)
        module = self.create_sample_module_metrics(functions=[func])

        thresholds = Thresholds(max_cognitive_complexity=15)

        violations = build_violations([module], thresholds)
        assert len(violations) == 1

        violation = violations[0]
        assert violation["id"] == ViolationId.COG001
        assert violation["title"] == "Cognitive complexity exceeded"

    def test_argument_complexity_violation(self):
        """Test argument complexity violation."""
        func = self.create_sample_function_metrics(argument=8)
        module = self.create_sample_module_metrics(functions=[func])

        thresholds = Thresholds(max_argument_complexity=6)

        violations = build_violations([module], thresholds)
        assert len(violations) == 1

        violation = violations[0]
        assert violation["id"] == ViolationId.ARG001
        assert violation["title"] == "Argument complexity exceeded"

    def test_naming_complexity_violation(self):
        """Test naming complexity violation."""
        func = self.create_sample_function_metrics(naming=6)
        module = self.create_sample_module_metrics(functions=[func])

        thresholds = Thresholds(max_naming_complexity=4)

        violations = build_violations([module], thresholds)
        assert len(violations) == 1

        violation = violations[0]
        assert violation["id"] == ViolationId.NAM001
        assert violation["title"] == "Naming complexity exceeded"

    def test_method_violation(self):
        """Test method violations are detected correctly."""
        method = self.create_sample_function_metrics(
            name="test_method", scope_lines=150, is_method=True, class_name="TestClass"
        )
        cls = self.create_sample_class_metrics(methods=[method])
        module = self.create_sample_module_metrics(classes=[cls])

        thresholds = Thresholds(max_function_scope=100)

        violations = build_violations([module], thresholds)
        assert len(violations) == 1

        violation = violations[0]
        assert violation["subject"]["qualname"] == "TestClass.test_method"
        assert violation["subject"]["kind"] == SubjectKind.METHOD

    def test_class_scope_violation(self):
        """Test class scope lines violation."""
        cls = self.create_sample_class_metrics(scope_lines=1500)
        module = self.create_sample_module_metrics(classes=[cls])

        thresholds = Thresholds(max_class_scope=1000)

        violations = build_violations([module], thresholds)
        assert len(violations) == 1

        violation = violations[0]
        assert violation["id"] == ViolationId.PCX013
        assert violation["title"] == "Max class scope lines exceeded"
        assert violation["subject"]["qualname"] == "TestClass"
        assert violation["subject"]["kind"] == SubjectKind.CLASS
        assert violation["metrics"].get("scope_lines") == 1500
        assert violation["threshold"] == 1000

    def test_module_scope_violation(self):
        """Test module scope lines violation."""
        module = self.create_sample_module_metrics(total_lines=6000)

        thresholds = Thresholds(max_module_scope=5000)

        violations = build_violations([module], thresholds)
        assert len(violations) == 1

        violation = violations[0]
        assert violation["id"] == ViolationId.PCX014
        assert violation["title"] == "Max module scope lines exceeded"
        assert violation["subject"]["qualname"] == "test.py"
        assert violation["subject"]["kind"] == SubjectKind.MODULE
        assert violation["metrics"].get("scope_lines") == 6000
        assert violation["threshold"] == 5000

    def test_multiple_violations(self):
        """Test multiple violations in one module."""
        # Function with multiple violations
        func = self.create_sample_function_metrics(
            scope_lines=250,  # Over 200 default
            cyclomatic=15,  # Over 10 default
            cognitive=20,  # Over 15 default
        )
        module = self.create_sample_module_metrics(functions=[func])

        thresholds = Thresholds()  # Use defaults

        violations = build_violations([module], thresholds)

        # Should have exactly 3 violations
        assert len(violations) == 3

        # Check violation types
        violation_ids = [v["id"] for v in violations]
        expected_violations = {
            ViolationId.PCX002,
            ViolationId.CCX001,
            ViolationId.COG001,
        }
        assert set(violation_ids) == expected_violations

    def test_boundary_values(self):
        """Test boundary values for thresholds."""
        # Test exactly at threshold (should not violate)
        func_at_threshold = self.create_sample_function_metrics(
            scope_lines=200,  # Exactly at default threshold
            cyclomatic=10,  # Exactly at default threshold
            cognitive=15,  # Exactly at default threshold
        )
        module = self.create_sample_module_metrics(functions=[func_at_threshold])

        thresholds = Thresholds()  # Use defaults
        violations = build_violations([module], thresholds)

        # Should have no violations at threshold
        assert len(violations) == 0

        # Test just over threshold (should violate)
        func_over_threshold = self.create_sample_function_metrics(
            scope_lines=201,  # Just over threshold
            cyclomatic=11,  # Just over threshold
            cognitive=16,  # Just over threshold
        )
        module = self.create_sample_module_metrics(functions=[func_over_threshold])

        violations = build_violations([module], thresholds)

        # Should have exactly 3 violations
        assert len(violations) == 3
        violation_ids = [v["id"] for v in violations]
        expected_violations = {
            ViolationId.PCX002,
            ViolationId.CCX001,
            ViolationId.COG001,
        }
        assert set(violation_ids) == expected_violations

    def test_disabled_rules(self):
        """Test that disabled rules (None values) don't generate violations."""
        func = self.create_sample_function_metrics(
            scope_lines=1000, cyclomatic=50, cognitive=100
        )
        module = self.create_sample_module_metrics(functions=[func])

        # All rules disabled
        thresholds = Thresholds(
            max_function_scope=None,
            max_cyclomatic_complexity=None,
            max_cognitive_complexity=None,
            max_argument_complexity=None,
            max_naming_complexity=None,
            max_class_scope=None,
            max_module_scope=None,
        )

        violations = build_violations([module], thresholds)
        assert len(violations) == 0

    def test_violation_location_info(self):
        """Test that violations contain correct location information."""
        func = self.create_sample_function_metrics(scope_lines=250)
        module = self.create_sample_module_metrics(
            path="/path/to/test.py", functions=[func]
        )

        thresholds = Thresholds(max_function_scope=200)

        violations = build_violations([module], thresholds)
        violation = violations[0]

        assert violation["location"]["path"] == "/path/to/test.py"
        assert violation["location"]["start"] == 1
        assert violation["location"]["end"] == 250

    def test_violation_messages(self):
        """Test that violation messages are properly formatted."""
        test_cases = [
            # (function_name, scope_lines, threshold_value)
            ("simple_func", 250, 200),
            ("complex_function", 180, 130),
        ]

        for func_name, scope_lines, threshold_value in test_cases:
            func = self.create_sample_function_metrics(
                name=func_name, scope_lines=scope_lines
            )
            module = self.create_sample_module_metrics(functions=[func])

            thresholds = Thresholds(max_function_scope=threshold_value)

            violations = build_violations([module], thresholds)
            assert len(violations) == 1

            violation = violations[0]
            expected_content = (
                f"{func_name}: function scope lines {scope_lines} > {threshold_value}"
            )
            assert expected_content in violation["message"]
            assert violation["subject"]["qualname"] == func_name

    def test_violation_titles_and_ids_consistency(self):
        """Test that violation IDs match their titles consistently."""
        expected_mappings = {
            ViolationId.PCX002: "Max function scope lines exceeded",
            ViolationId.PCX013: "Max class scope lines exceeded",
            ViolationId.PCX014: "Max module scope lines exceeded",
            ViolationId.CCX001: "Cyclomatic complexity exceeded",
            ViolationId.COG001: "Cognitive complexity exceeded",
            ViolationId.ARG001: "Argument complexity exceeded",
            ViolationId.NAM001: "Naming complexity exceeded",
        }

        # Create violations for each type
        func = self.create_sample_function_metrics(
            scope_lines=250, cyclomatic=15, cognitive=20, argument=8, naming=6
        )
        cls = self.create_sample_class_metrics(scope_lines=1200)
        module = self.create_sample_module_metrics(
            functions=[func], classes=[cls], total_lines=6000
        )

        thresholds = Thresholds(
            max_function_scope=200,
            max_cyclomatic_complexity=10,
            max_cognitive_complexity=15,
            max_argument_complexity=6,
            max_naming_complexity=4,
            max_class_scope=1000,
            max_module_scope=5000,
        )

        violations = build_violations([module], thresholds)

        # Check that each violation has correct ID-title mapping
        for violation in violations:
            violation_id = violation["id"]
            violation_title = violation["title"]

            assert violation_id in expected_mappings
            assert violation_title == expected_mappings[violation_id]
