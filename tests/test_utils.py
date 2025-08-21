"""Tests for the utils module."""

from pathlib import Path
from tempfile import TemporaryDirectory

from pycpx.utils import iter_python_files, summarize_project, FileSearchConfig
from pycpx.data_structures import ModuleMetrics, FunctionMetrics, ClassMetrics


class TestFileSearchConfig:
    """Test FileSearchConfig data structure."""

    def test_default_values(self):
        """Test default configuration values."""
        config = FileSearchConfig()
        assert config.include_hidden is False
        assert config.exclude_dirs is None
        assert config.include_dirs is None

    def test_custom_values(self):
        """Test custom configuration values."""
        config = FileSearchConfig(
            include_hidden=True,
            exclude_dirs=["test", "venv"],
            include_dirs=["src", "lib"],
        )
        assert config.include_hidden is True
        assert config.exclude_dirs == ["test", "venv"]
        assert config.include_dirs == ["src", "lib"]


class TestIterPythonFiles:
    """Test iter_python_files function."""

    def create_test_structure(self, temp_dir):
        """Create a test directory structure."""
        base = Path(temp_dir)

        # Create regular Python files
        (base / "main.py").write_text("# main file")
        (base / "utils.py").write_text("# utils file")

        # Create subdirectory with Python files
        src_dir = base / "src"
        src_dir.mkdir()
        (src_dir / "module1.py").write_text("# module1")
        (src_dir / "module2.py").write_text("# module2")

        # Create hidden directory with Python files
        hidden_dir = base / ".hidden"
        hidden_dir.mkdir()
        (hidden_dir / "hidden.py").write_text("# hidden file")

        # Create excluded directory
        test_dir = base / "tests"
        test_dir.mkdir()
        (test_dir / "test_main.py").write_text("# test file")

        # Create __pycache__ directory
        pycache_dir = base / "__pycache__"
        pycache_dir.mkdir()
        (pycache_dir / "cached.py").write_text("# cached file")

        # Create non-Python files
        (base / "README.md").write_text("# readme")
        (base / "config.json").write_text("{}")

        return base

    def test_iter_python_files_basic(self):
        """Test basic Python file iteration."""
        with TemporaryDirectory() as temp_dir:
            base = self.create_test_structure(temp_dir)

            files = list(iter_python_files(base))
            file_names = [f.name for f in files]

            # Should include regular Python files
            assert "main.py" in file_names
            assert "utils.py" in file_names
            assert "module1.py" in file_names
            assert "module2.py" in file_names

            # Should exclude hidden files by default
            assert "hidden.py" not in file_names

            # Should exclude default excluded directories
            # Note: "tests" is not in default excludes, but "__pycache__" is
            assert "cached.py" not in file_names
            # test_main.py will be included since "tests" is not excluded by default

            # Should not include non-Python files
            assert "README.md" not in file_names
            assert "config.json" not in file_names

    def test_iter_python_files_include_hidden(self):
        """Test including hidden files."""
        with TemporaryDirectory() as temp_dir:
            base = self.create_test_structure(temp_dir)
            config = FileSearchConfig(include_hidden=True)

            files = list(iter_python_files(base, config))
            file_names = [f.name for f in files]

            # Should include hidden files
            assert "hidden.py" in file_names

    def test_iter_python_files_custom_exclude(self):
        """Test custom exclude directories."""
        with TemporaryDirectory() as temp_dir:
            base = self.create_test_structure(temp_dir)

            # Create additional directory to exclude
            extra_dir = base / "extra"
            extra_dir.mkdir()
            (extra_dir / "extra.py").write_text("# extra file")

            config = FileSearchConfig(exclude_dirs=["extra"])

            files = list(iter_python_files(base, config))
            file_names = [f.name for f in files]

            # Should exclude custom directory
            assert "extra.py" not in file_names

            # Should still include regular files
            assert "main.py" in file_names

    def test_iter_python_files_include_dirs(self):
        """Test include directories filter."""
        with TemporaryDirectory() as temp_dir:
            base = self.create_test_structure(temp_dir)
            config = FileSearchConfig(include_dirs=["src"])

            files = list(iter_python_files(base, config))
            file_names = [f.name for f in files]

            # Should only include files from specified directories
            assert "module1.py" in file_names
            assert "module2.py" in file_names

            # Should exclude files from other directories
            assert "main.py" not in file_names
            assert "utils.py" not in file_names

    def test_iter_python_files_empty_directory(self):
        """Test iteration in empty directory."""
        with TemporaryDirectory() as temp_dir:
            files = list(iter_python_files(Path(temp_dir)))
            assert len(files) == 0

    def test_iter_python_files_nonexistent_directory(self):
        """Test iteration in nonexistent directory."""
        files = list(iter_python_files(Path("/nonexistent/directory")))
        assert len(files) == 0

    def test_iter_python_files_default_excludes(self):
        """Test default exclude directories."""
        with TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)

            # Create directories that should be excluded by default
            excluded_dirs = [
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

            for dir_name in excluded_dirs:
                dir_path = base / dir_name
                dir_path.mkdir()
                (dir_path / "file.py").write_text("# excluded file")

            # Create regular file
            (base / "main.py").write_text("# main file")

            files = list(iter_python_files(base))
            file_names = [f.name for f in files]

            # Should only include the main file
            assert len(file_names) == 1
            assert "main.py" in file_names


class TestSummarizeProject:
    """Test summarize_project function."""

    def create_sample_metrics(self):
        """Create sample module metrics for testing."""
        # Module 1: 2 classes, 1 function, 3 methods
        func1 = FunctionMetrics(
            qualname="standalone_func",
            lineno=1,
            end_lineno=20,
            lines=20,
            is_method=False,
            is_async=False,
            cyclomatic_complexity=3,
            cognitive_complexity=2,
            argument_complexity=1,
            naming_complexity=1,
        )

        method1 = FunctionMetrics(
            qualname="Class1.method1",
            lineno=30,
            end_lineno=50,
            lines=21,
            is_method=True,
            is_async=False,
            cyclomatic_complexity=2,
            cognitive_complexity=1,
            argument_complexity=1,
            naming_complexity=1,
            class_name="Class1",
        )

        method2 = FunctionMetrics(
            qualname="Class1.method2",
            lineno=55,
            end_lineno=75,
            lines=21,
            is_method=True,
            is_async=True,
            cyclomatic_complexity=4,
            cognitive_complexity=3,
            argument_complexity=2,
            naming_complexity=1,
            class_name="Class1",
        )

        method3 = FunctionMetrics(
            qualname="Class2.method3",
            lineno=85,
            end_lineno=105,
            lines=21,
            is_method=True,
            is_async=False,
            cyclomatic_complexity=3,
            cognitive_complexity=2,
            argument_complexity=1,
            naming_complexity=2,
            class_name="Class2",
        )

        class1 = ClassMetrics(
            name="Class1",
            lineno=25,
            end_lineno=80,
            lines=56,
            num_methods=2,
            methods=[method1, method2],
        )

        class2 = ClassMetrics(
            name="Class2",
            lineno=82,
            end_lineno=110,
            lines=29,
            num_methods=1,
            methods=[method3],
        )

        module1 = ModuleMetrics(
            path="module1.py",
            total_lines=150,
            num_classes=2,
            num_functions=1,
            num_methods=3,
            max_scope_lines=56,
            classes=[class1, class2],
            functions=[func1],
        )

        # Module 2: 1 class, 2 functions, 1 method
        func2 = FunctionMetrics(
            qualname="func2",
            lineno=1,
            end_lineno=15,
            lines=15,
            is_method=False,
            is_async=False,
            cyclomatic_complexity=2,
            cognitive_complexity=1,
            argument_complexity=1,
            naming_complexity=1,
        )

        func3 = FunctionMetrics(
            qualname="func3",
            lineno=20,
            end_lineno=40,
            lines=21,
            is_method=False,
            is_async=True,
            cyclomatic_complexity=5,
            cognitive_complexity=4,
            argument_complexity=3,
            naming_complexity=2,
        )

        method4 = FunctionMetrics(
            qualname="Class3.method4",
            lineno=50,
            end_lineno=80,
            lines=31,
            is_method=True,
            is_async=False,
            cyclomatic_complexity=6,
            cognitive_complexity=5,
            argument_complexity=2,
            naming_complexity=1,
            class_name="Class3",
        )

        class3 = ClassMetrics(
            name="Class3",
            lineno=45,
            end_lineno=85,
            lines=41,
            num_methods=1,
            methods=[method4],
        )

        module2 = ModuleMetrics(
            path="module2.py",
            total_lines=100,
            num_classes=1,
            num_functions=2,
            num_methods=1,
            max_scope_lines=41,
            classes=[class3],
            functions=[func2, func3],
        )

        return [module1, module2]

    def test_summarize_project_empty(self):
        """Test summarizing empty project."""
        summary = summarize_project([])

        assert summary.files_analyzed == 0
        assert summary.total_lines == 0
        assert summary.total_modules == 0
        assert summary.total_classes == 0
        assert summary.total_functions == 0
        assert summary.total_methods == 0
        assert summary.project_max_scope_lines == 0
        assert summary.module_max_scope == ("", 0)

    def test_summarize_project_with_modules(self):
        """Test summarizing project with modules."""
        modules = self.create_sample_metrics()
        summary = summarize_project(modules)

        assert summary.files_analyzed == 2
        assert summary.total_lines == 250  # 150 + 100
        assert summary.total_modules == 2
        assert summary.total_classes == 3  # 2 + 1
        assert summary.total_functions == 3  # 1 + 2
        assert summary.total_methods == 4  # 3 + 1
        assert summary.project_max_scope_lines == 56  # Max from module1
        assert summary.module_max_scope == ("module1.py", 56)

    def test_summarize_project_single_module(self):
        """Test summarizing project with single module."""
        modules = self.create_sample_metrics()[:1]  # Only first module
        summary = summarize_project(modules)

        assert summary.files_analyzed == 1
        assert summary.total_lines == 150
        assert summary.total_modules == 1
        assert summary.total_classes == 2
        assert summary.total_functions == 1
        assert summary.total_methods == 3
        assert summary.project_max_scope_lines == 56
        assert summary.module_max_scope == ("module1.py", 56)

    def test_summarize_project_max_scope_calculation(self):
        """Test that max scope lines are calculated correctly."""
        # Create module with specific max scope
        module = ModuleMetrics(
            path="test.py",
            total_lines=200,
            num_classes=0,
            num_functions=0,
            num_methods=0,
            max_scope_lines=75,
            classes=[],
            functions=[],
        )

        summary = summarize_project([module])

        assert summary.project_max_scope_lines == 75
        assert summary.module_max_scope == ("test.py", 75)

    def test_summarize_project_multiple_modules_max_scope(self):
        """Test max scope selection with multiple modules."""
        module1 = ModuleMetrics(
            path="small.py",
            total_lines=50,
            num_classes=0,
            num_functions=0,
            num_methods=0,
            max_scope_lines=25,
            classes=[],
            functions=[],
        )

        module2 = ModuleMetrics(
            path="large.py",
            total_lines=300,
            num_classes=0,
            num_functions=0,
            num_methods=0,
            max_scope_lines=150,
            classes=[],
            functions=[],
        )

        module3 = ModuleMetrics(
            path="medium.py",
            total_lines=100,
            num_classes=0,
            num_functions=0,
            num_methods=0,
            max_scope_lines=80,
            classes=[],
            functions=[],
        )

        summary = summarize_project([module1, module2, module3])

        assert summary.project_max_scope_lines == 150
        assert summary.module_max_scope == ("large.py", 150)
