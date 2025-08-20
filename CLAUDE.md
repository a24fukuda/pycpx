# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

**Python実行**: 常に `uv run python` を使用すること

### Running the tool
- Basic analysis: `uv run python pycpx.py .`
- Class view: `uv run python pycpx.py . --by-class`
- Method view: `uv run python pycpx.py . --by-method`
- JSON output: `uv run python pycpx.py . --json --details > metrics.json`
- Self-analysis: `uv run python pycpx.py pycpx.py --by-method`
- Version check: `uv run python pycpx.py --version`

### Testing and validation
- Run pytest: `uv run pytest` (using dev dependency)
- Type checking: `uv run pyright` (using dev dependency)
- Linting: `uv run ruff check` (using dev dependency)

## Architecture Overview

**PyCpx** is a Python code complexity analyzer implemented as a single-file CLI tool that analyzes Python source code and reports complexity violations.

### Core Components

**Single-file architecture** (`pycpx.py`):
- **AST Analysis Engine**: Uses Python's `ast` module to parse and analyze code structure
- **Metrics Calculator**: Computes 6 different complexity metrics (nesting depth, scope lines, conditional branches, boolean operators, block count, inner block lines)
- **Violation Detection**: Rule-based system with 12 violation types (PCX001-PCX012) covering function, class, and module levels
- **Configuration System**: Supports `.pycpx.json` and `pyproject.toml` with CLI override capability
- **Multi-format Output**: Table and JSON output modes with optional detailed breakdowns

### Key Data Structures
- `FunctionMetrics` / `ClassMetrics` / `ModuleMetrics`: Hierarchical complexity data
- `Violation`: Structured violation records with location and threshold info
- `Thresholds`: Configuration object for all complexity limits
- `Analyzer`: AST visitor that traverses code and computes metrics

### Configuration Priority
1. CLI arguments (highest priority)  
2. Explicit config file (`--config path`)
3. `.pycpx.json` in current directory
4. `pyproject.toml` [tool.pycpx] section (Python 3.11+ only)

### Exit Behavior
- Exit code 0: No violations found
- Exit code 2: One or more complexity violations detected

## Complexity Rules

### Function/Method Level (PCX001-PCX006)
- **PCX001**: Max nesting depth (default: 4)
- **PCX002**: Max scope lines (default: 200) 
- **PCX003**: Max inner block lines (default: 80)
- **PCX004**: Max conditional branches (default: 8)
- **PCX005**: Max boolean operators in expression (default: 2)
- **PCX006**: Max block count (default: 12)

### Class Aggregate Level (PCX007-PCX009)
- **PCX007**: Class branch sum (default: 30)
- **PCX008**: Class max boolean operators (default: 3)
- **PCX009**: Class block sum (default: 40)

### Module Aggregate Level (PCX010-PCX012)
- **PCX010**: Module branch sum (default: 120)
- **PCX011**: Module max boolean operators (default: 3)
- **PCX012**: Module block sum (default: 200)

## Testing Strategy

The codebase uses pytest for testing. Current test coverage focuses on:
- AST parsing and metrics calculation
- Configuration file loading and merging
- Violation detection and threshold enforcement  
- Output formatting (table and JSON modes)
- Self-analysis regression testing