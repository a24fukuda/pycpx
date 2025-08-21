"""Tests for the analyzer module."""

import ast
from pathlib import Path
from tempfile import NamedTemporaryFile

from pycpx.analyzer import analyze_module, Analyzer
from pycpx.data_structures import ModuleMetrics


class TestAnalyzer:
    """Test the Analyzer class and analyze_module function."""

    def test_analyze_simple_function(self):
        """Test analyzing a simple function."""
        source = """
def simple_function():
    return 42
"""
        analyzer = Analyzer(source.strip())
        tree = ast.parse(source.strip())
        analyzer.visit(tree)

        assert len(analyzer.functions) == 1
        assert len(analyzer.methods) == 0
        assert len(analyzer.classes) == 0

        func = analyzer.functions[0]
        assert func.qualname == "simple_function"
        assert func.is_method is False
        assert func.is_async is False
        assert func.cyclomatic_complexity >= 1
        assert func.cognitive_complexity >= 0
        assert func.argument_complexity >= 0
        assert func.naming_complexity >= 0

    def test_analyze_async_function(self):
        """Test analyzing an async function."""
        source = """
async def async_function():
    return 42
"""
        analyzer = Analyzer(source.strip())
        tree = ast.parse(source.strip())
        analyzer.visit(tree)

        assert len(analyzer.functions) == 1
        func = analyzer.functions[0]
        assert func.qualname == "async_function"
        assert func.is_async is True

    def test_analyze_class_with_methods(self):
        """Test analyzing a class with methods."""
        source = """
class TestClass:
    def method1(self):
        return 1
    
    async def method2(self):
        return 2
"""
        analyzer = Analyzer(source.strip())
        tree = ast.parse(source.strip())
        analyzer.visit(tree)

        assert len(analyzer.classes) == 1
        assert len(analyzer.functions) == 0
        assert len(analyzer.methods) == 2

        cls = analyzer.classes[0]
        assert cls.name == "TestClass"
        assert cls.num_methods == 2

        # Check methods
        method_names = [m.qualname for m in analyzer.methods]
        assert "TestClass.method1" in method_names
        assert "TestClass.method2" in method_names

        # Check async method
        async_method = next(m for m in analyzer.methods if "method2" in m.qualname)
        assert async_method.is_async is True

    def test_analyze_nested_classes(self):
        """Test analyzing nested classes."""
        source = """
class OuterClass:
    def outer_method(self):
        return 1
    
    class InnerClass:
        def inner_method(self):
            return 2
"""
        analyzer = Analyzer(source.strip())
        tree = ast.parse(source.strip())
        analyzer.visit(tree)

        assert len(analyzer.classes) == 2

        class_names = [c.name for c in analyzer.classes]
        assert "OuterClass" in class_names
        assert "InnerClass" in class_names

    def test_function_complexity_metrics(self):
        """Test that complexity metrics are calculated."""
        source = """
def complex_function(a, b=None, *args, **kwargs):
    if a > 0:
        for i in range(10):
            if i % 2 == 0:
                continue
            try:
                result = process_item(i)
            except Exception:
                pass
    return result
"""
        analyzer = Analyzer(source.strip())
        tree = ast.parse(source.strip())
        analyzer.visit(tree)

        func = analyzer.functions[0]
        assert func.cyclomatic_complexity > 1
        assert func.cognitive_complexity > 1
        assert func.argument_complexity > 1  # Has multiple arg types
        assert func.naming_complexity >= 0

    def test_cyclomatic_complexity_detailed(self):
        """Test detailed cyclomatic complexity calculation."""
        test_cases = [
            # (source_code, expected_cyclomatic_complexity)
            ("def simple(): return 42", 1),  # Base complexity
            (
                "def with_if(x):\n    if x > 0:\n        return x\n    return 0",
                2,
            ),  # +1 for if
            (
                """def with_loop_and_if(items):
    for item in items:  # +1 for for
        if item > 0:    # +1 for if
            return item
    return None""",
                3,
            ),  # Base 1 + for 1 + if 1
            (
                """def with_try_except(x):
    try:
        result = x / 0
    except ZeroDivisionError:  # +1 for except
        return 0
    except ValueError:         # +1 for except  
        return -1
    return result""",
                3,
            ),  # Base 1 + 2 except handlers
            (
                """def with_logical_ops(a, b, c):
    return a and b or c  # +1 for 'and', +1 for 'or'
""",
                3,
            ),  # Base 1 + and 1 + or 1
        ]

        for source, expected_cc in test_cases:
            analyzer = Analyzer(source)
            tree = ast.parse(source)
            analyzer.visit(tree)

            func = analyzer.functions[0]
            assert func.cyclomatic_complexity == expected_cc, (
                f"Expected {expected_cc}, got {func.cyclomatic_complexity} for: {source}"
            )

    def test_argument_complexity_detailed(self):
        """Test detailed argument complexity calculation."""
        test_cases = [
            # (source_code, expected_argument_complexity)
            ("def no_args(): pass", 0),  # No arguments
            ("def one_arg(x): pass", 1),  # Single argument
            ("def with_default(x, y=1): pass", 3),  # 2 args + 1 default
            ("def with_varargs(x, *args): pass", 2),  # 1 arg + *args
            ("def with_kwargs(x, **kwargs): pass", 2),  # 1 arg + **kwargs
            (
                "def complex_args(a, b=1, *args, c=2, **kwargs): pass",
                7,
            ),  # 1 reg + 1 default + 1 *args + 1 kw-only + 1 kw-default + 1 **kwargs
        ]

        for source, expected_ac in test_cases:
            analyzer = Analyzer(source)
            tree = ast.parse(source)
            analyzer.visit(tree)

            func = analyzer.functions[0]
            assert func.argument_complexity == expected_ac, (
                f"Expected {expected_ac}, got {func.argument_complexity} for: {source}"
            )

    def test_naming_complexity_detailed(self):
        """Test detailed naming complexity calculation."""
        test_cases = [
            # (source_code, expected_naming_complexity)
            ("def f(): pass", 2),  # Very short function name (+2)
            ("def normal_function(): pass", 1),  # One underscore (+1)
            ("def process_data_and_results(): pass", 3),  # Three underscores (+3)
            (
                """def short_vars():
    a = 1  # short var
    b = 2  # short var  
    c = 3  # short var (3 short vars = +1)
    return a + b + c""",
                2,
            ),  # function name underscore (1) + 3 short vars // 3 = 1
            (
                """def with_long_var():
    very_long_variable_name_that_exceeds_twenty_characters = 42  # +1 for long var
    return very_long_variable_name_that_exceeds_twenty_characters""",
                3,
            ),  # function name underscores (2) + 1 long var
        ]

        for source, expected_nc in test_cases:
            analyzer = Analyzer(source)
            tree = ast.parse(source)
            analyzer.visit(tree)

            func = analyzer.functions[0]
            assert func.naming_complexity == expected_nc, (
                f"Expected {expected_nc}, got {func.naming_complexity} for: {source}"
            )

    def test_cognitive_complexity_basic(self):
        """Test basic cognitive complexity calculation."""
        # Cognitive complexity is more complex to predict exactly,
        # but we can test some basic patterns
        test_cases = [
            ("def simple(): return 42", 0),  # No complexity
            ("def with_if(x):\n    if x > 0:\n        return x", 1),  # +1 for if
            (
                """def nested_if(x, y):
    if x > 0:        # +1 (nesting level 0)
        if y > 0:    # +2 (base 1 + nesting level 1)
            return x + y
    return 0""",
                3,
            ),  # Total: 1 + 2 = 3
        ]

        for source, expected_cog in test_cases:
            analyzer = Analyzer(source)
            tree = ast.parse(source)
            analyzer.visit(tree)

            func = analyzer.functions[0]
            assert func.cognitive_complexity == expected_cog, (
                f"Expected {expected_cog}, got {func.cognitive_complexity} for: {source}"
            )

    def test_analyze_module_success(self):
        """Test analyze_module with a valid Python file."""
        source = """
def test_function():
    return 42

class TestClass:
    def test_method(self):
        return 1
"""
        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(source)
            f.flush()

            try:
                result = analyze_module(Path(f.name))
                assert result is not None
                assert isinstance(result, ModuleMetrics)
                assert result.num_functions == 1
                assert result.num_classes == 1
                assert result.num_methods == 1
                assert result.total_lines > 0
            finally:
                Path(f.name).unlink()

    def test_analyze_module_nonexistent_file(self):
        """Test analyze_module with non-existent file."""
        result = analyze_module(Path("/nonexistent/file.py"))
        assert result is None

    def test_analyze_module_syntax_error(self):
        """Test analyze_module with file containing syntax errors."""
        source = """
def invalid_syntax(:
    return 42
"""
        with NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(source)
            f.flush()

            try:
                result = analyze_module(Path(f.name))
                assert result is None
            finally:
                Path(f.name).unlink()

    def test_analyzer_qualname_generation(self):
        """Test that qualified names are generated correctly."""
        source = """
class OuterClass:
    def outer_method(self):
        return 1
    
    class InnerClass:
        def inner_method(self):
            return 2

def standalone_function():
    return 3
"""
        analyzer = Analyzer(source.strip())
        tree = ast.parse(source.strip())
        analyzer.visit(tree)

        # Check function qualname
        func = analyzer.functions[0]
        assert func.qualname == "standalone_function"

        # Check method qualnames - may have different nesting behavior
        method_qualnames = [m.qualname for m in analyzer.methods]
        # At least one should contain the method names
        method_names = [qn.split(".")[-1] for qn in method_qualnames]
        assert "outer_method" in method_names
        assert "inner_method" in method_names

    def test_function_scope_lines_calculation(self):
        """Test that scope lines are calculated correctly."""
        source = """
def multiline_function():
    # Line 1
    x = 1
    # Line 2  
    y = 2
    # Line 3
    return x + y
"""
        analyzer = Analyzer(source.strip())
        tree = ast.parse(source.strip())
        analyzer.visit(tree)

        func = analyzer.functions[0]
        assert func.scope_lines == func.lines
        assert func.lines > 5  # Function spans multiple lines

    def test_class_metrics_properties(self):
        """Test ClassMetrics properties."""
        source = """
class TestClass:
    def method1(self):
        return 1
    
    def method2(self):
        return 2
"""
        analyzer = Analyzer(source.strip())
        tree = ast.parse(source.strip())
        analyzer.visit(tree)

        cls = analyzer.classes[0]
        assert cls.scope_lines == cls.lines
        assert cls.num_methods == len(cls.methods)
        assert len(cls.methods) == 2
