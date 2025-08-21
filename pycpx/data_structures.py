"""Data structures for PyCpx complexity analysis"""

from dataclasses import dataclass
from enum import StrEnum
from typing import List, Optional, Tuple, TypedDict


class SubjectKind(StrEnum):
    METHOD = "method"
    FUNCTION = "function"
    CLASS = "class"
    MODULE = "module"


class ViolationId(StrEnum):
    PCX002 = "PCX002"  # Max Function Scope Lines
    PCX013 = "PCX013"  # Max Class Scope Lines
    PCX014 = "PCX014"  # Max Module Scope Lines
    # Complexity metrics
    CCX001 = "CCX001"  # Cyclomatic Complexity (includes nesting)
    COG001 = "COG001"  # Cognitive Complexity
    # New metrics
    ARG001 = "ARG001"  # Argument Complexity
    NAM001 = "NAM001"  # Naming Complexity


@dataclass
class FunctionMetrics:
    qualname: str
    lineno: int
    end_lineno: int
    lines: int
    is_method: bool
    is_async: bool
    # Complexity metrics
    cyclomatic_complexity: int
    cognitive_complexity: int
    # New metrics
    argument_complexity: int
    naming_complexity: int
    class_name: Optional[str] = None

    @property
    def scope_lines(self) -> int:
        return self.lines


@dataclass
class ClassMetrics:
    name: str
    lineno: int
    end_lineno: int
    lines: int
    num_methods: int
    methods: List[FunctionMetrics]

    @property
    def scope_lines(self) -> int:
        return self.lines


@dataclass
class ModuleMetrics:
    path: str
    total_lines: int
    num_classes: int
    num_functions: int
    num_methods: int
    max_scope_lines: int
    classes: List[ClassMetrics]
    functions: List[FunctionMetrics]


@dataclass
class ProjectSummary:
    files_analyzed: int
    total_lines: int
    total_modules: int
    total_classes: int
    total_functions: int
    total_methods: int
    project_max_scope_lines: int
    module_max_scope: Tuple[str, int]


@dataclass
class Thresholds:
    # Scope line thresholds by level
    max_function_scope: Optional[int] = 200
    max_class_scope: Optional[int] = 1000
    max_module_scope: Optional[int] = 5000
    # Complexity thresholds
    max_cyclomatic_complexity: Optional[int] = 10
    max_cognitive_complexity: Optional[int] = 15
    # New metric thresholds
    max_argument_complexity: Optional[int] = 6
    max_naming_complexity: Optional[int] = 4


# Typed structures for machine-readable outputs
class Location(TypedDict):
    path: str
    start: int
    end: int


class Subject(TypedDict):
    qualname: str
    kind: SubjectKind


class ViolationMetrics(TypedDict, total=False):
    scope_lines: int
    # Complexity metrics
    cyclomatic_complexity: int
    cognitive_complexity: int
    # New metrics
    argument_complexity: int
    naming_complexity: int


class Violation(TypedDict):
    id: ViolationId
    title: str
    message: str
    location: Location
    subject: Subject
    metrics: ViolationMetrics
    threshold: int


class FunctionJSON(TypedDict):
    qualname: str
    lineno: int
    end_lineno: int
    lines: int
    max_nesting_depth: int
    max_bool_ops: int
    is_method: bool
    is_async: bool
    class_name: Optional[str]
    scope_lines: int
    # Complexity metrics
    cyclomatic_complexity: int
    cognitive_complexity: int
    # New metrics
    argument_complexity: int
    naming_complexity: int


class ClassJSON(TypedDict):
    name: str
    lineno: int
    end_lineno: int
    lines: int
    num_methods: int
    scope_lines: int
    methods: List[FunctionJSON]
    max_bool_ops_max: int


class ModuleJSON(TypedDict, total=False):
    path: str
    total_lines: int
    num_classes: int
    num_functions: int
    num_methods: int
    max_nesting_depth: int
    max_scope_lines: int
    classes: List[ClassJSON]
    functions: List[FunctionJSON]
    max_bool_ops_max: int


class SummaryJSON(TypedDict):
    files_analyzed: int
    total_lines: int
    total_modules: int
    total_classes: int
    total_functions: int
    total_methods: int
    project_max_nesting_depth: int
    project_max_scope_lines: int
    module_max_nesting: Tuple[str, int]
    module_max_scope: Tuple[str, int]


class OutputJSON(TypedDict, total=False):
    modules: List[ModuleJSON]
    summary: SummaryJSON
    violations: List[Violation]


# Configuration file structures
class ConfigThresholds(TypedDict, total=False):
    # Legacy fields
    max_nesting: Optional[int]
    max_scope: Optional[int]
    max_bool_ops: Optional[int]
    max_class_bool_ops_max: Optional[int]
    max_module_bool_ops_max: Optional[int]
    # New scope threshold fields
    max_function_scope: Optional[int]
    max_class_scope: Optional[int]
    max_module_scope: Optional[int]
    # Complexity thresholds
    max_cyclomatic_complexity: Optional[int]
    max_cognitive_complexity: Optional[int]
    # New metric thresholds
    max_argument_complexity: Optional[int]
    max_naming_complexity: Optional[int]


class ConfigJSON(TypedDict, total=False):
    thresholds: ConfigThresholds
    exclude_dirs: List[str]  # deprecated, use 'exclude'
    exclude: List[str]
    include: List[str]
    include_hidden: bool
