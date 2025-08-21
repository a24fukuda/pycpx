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
    PCX001 = "PCX001"
    PCX002 = "PCX002"
    PCX003 = "PCX003"  # Will be deprecated
    PCX004 = "PCX004"
    PCX005 = "PCX005"
    PCX006 = "PCX006"
    PCX007 = "PCX007"
    PCX008 = "PCX008"
    PCX009 = "PCX009"
    PCX010 = "PCX010"
    PCX011 = "PCX011"
    PCX012 = "PCX012"
    # New complexity metrics
    CCX001 = "CCX001"  # Cyclomatic Complexity
    COG001 = "COG001"  # Cognitive Complexity


@dataclass
class FunctionMetrics:
    qualname: str
    lineno: int
    end_lineno: int
    lines: int
    max_nesting_depth: int
    max_inner_block_lines: int
    conditional_branches: int
    max_bool_ops: int
    block_count: int
    is_method: bool
    is_async: bool
    # New complexity metrics
    cyclomatic_complexity: int
    cognitive_complexity: int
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
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int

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
    max_nesting_depth: int
    max_scope_lines: int
    classes: List[ClassMetrics]
    functions: List[FunctionMetrics]
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int


@dataclass
class ProjectSummary:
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


@dataclass
class Thresholds:
    max_nesting: Optional[int] = 4
    max_scope: Optional[int] = 200
    max_inner: Optional[int] = 80
    max_branches: Optional[int] = 8
    max_bool_ops: Optional[int] = 2
    max_blocks: Optional[int] = 12
    max_class_branches_sum: Optional[int] = 30
    max_class_bool_ops_max: Optional[int] = 3
    max_class_blocks_sum: Optional[int] = 40
    max_module_branches_sum: Optional[int] = 120
    max_module_bool_ops_max: Optional[int] = 3
    max_module_blocks_sum: Optional[int] = 200
    # New complexity thresholds
    max_cyclomatic_complexity: Optional[int] = 10
    max_cognitive_complexity: Optional[int] = 15


# Typed structures for machine-readable outputs
class Location(TypedDict):
    path: str
    start: int
    end: int


class Subject(TypedDict):
    qualname: str
    kind: SubjectKind


class ViolationMetrics(TypedDict, total=False):
    max_nesting_depth: int
    scope_lines: int
    max_inner_block_lines: int
    conditional_branches: int
    max_bool_ops: int
    block_count: int
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int
    # New complexity metrics
    cyclomatic_complexity: int
    cognitive_complexity: int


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
    max_inner_block_lines: int
    conditional_branches: int
    max_bool_ops: int
    block_count: int
    is_method: bool
    is_async: bool
    class_name: Optional[str]
    scope_lines: int
    # New complexity metrics
    cyclomatic_complexity: int
    cognitive_complexity: int


class ClassJSON(TypedDict):
    name: str
    lineno: int
    end_lineno: int
    lines: int
    num_methods: int
    scope_lines: int
    methods: List[FunctionJSON]
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int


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
    conditional_branches_sum: int
    max_bool_ops_max: int
    block_count_sum: int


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
    max_nesting: Optional[int]
    max_scope: Optional[int]
    max_inner: Optional[int]
    max_branches: Optional[int]
    max_bool_ops: Optional[int]
    max_blocks: Optional[int]
    max_class_branches_sum: Optional[int]
    max_class_bool_ops_max: Optional[int]
    max_class_blocks_sum: Optional[int]
    max_module_branches_sum: Optional[int]
    max_module_bool_ops_max: Optional[int]
    max_module_blocks_sum: Optional[int]
    # New complexity thresholds
    max_cyclomatic_complexity: Optional[int]
    max_cognitive_complexity: Optional[int]


class ConfigJSON(TypedDict, total=False):
    thresholds: ConfigThresholds
    exclude_dirs: List[str]  # deprecated, use 'exclude'
    exclude: List[str]
    include: List[str]
    include_hidden: bool
