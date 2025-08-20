# PyCpx  Python Code Complexity Analyzer

PyCpx is a Python code complexity analyzer that measures various complexity metrics at module, class, and function levels.

## Features

- **Multi-level Analysis**: Analyze complexity at module, class, and method/function levels
- **12 Complexity Rules**: Comprehensive violation detection (PCX001-PCX012)
- **Flexible Configuration**: Support for `.pycpx.json` and `pyproject.toml` configuration
- **Multiple Output Formats**: Table and JSON output with optional detailed breakdowns
- **Type Safe**: Fully type-checked with pyright
- **Modern Python**: Supports Python 3.11+

## Installation

```bash
# Install from source
pip install .

# Or install in development mode
pip install -e .
```

## Quick Start

```bash
# Analyze current directory
pycpx .

# Analyze with class details
pycpx . --by-class

# Analyze with method details  
pycpx . --by-method

# JSON output with details
pycpx . --json --details

# Check version
pycpx --version
```

## Complexity Rules

### Function/Method Level
- **PCX001**: Max nesting depth (default: 4)
- **PCX002**: Max scope lines (default: 200)
- **PCX003**: Max inner block lines (default: 80)
- **PCX004**: Max conditional branches (default: 8)
- **PCX005**: Max boolean operators in expression (default: 2)
- **PCX006**: Max block count (default: 12)

### Class Level
- **PCX007**: Class branch sum (default: 30)
- **PCX008**: Class max boolean operators (default: 3)
- **PCX009**: Class block sum (default: 40)

### Module Level
- **PCX010**: Module branch sum (default: 120)
- **PCX011**: Module max boolean operators (default: 3)
- **PCX012**: Module block sum (default: 200)

## Configuration

### pyproject.toml
```toml
[tool.pycpx]
include_hidden = false
exclude_dirs = [".git", "dist", "build", ".venv", "venv", "__pycache__"]

[tool.pycpx.thresholds]
max_nesting = 4
max_scope = 200
max_inner = 80
max_branches = 8
max_bool_ops = 2
max_blocks = 12
max_class_branches_sum = 30
max_class_bool_ops_max = 3
max_class_blocks_sum = 40
max_module_branches_sum = 120
max_module_bool_ops_max = 3
max_module_blocks_sum = 200
```

### .pycpx.json
```json
{
  "thresholds": {
    "max_nesting": 4,
    "max_scope": 200,
    "max_inner": 80,
    "max_branches": 8,
    "max_bool_ops": 2,
    "max_blocks": 12,
    "max_class_branches_sum": 30,
    "max_class_bool_ops_max": 3,
    "max_class_blocks_sum": 40,
    "max_module_branches_sum": 120,
    "max_module_bool_ops_max": 3,
    "max_module_blocks_sum": 200
  },
  "exclude_dirs": [".git", "dist", "build", "venv", ".venv"],
  "include_hidden": false
}
```

## CLI Options

```bash
pycpx [PATH] [OPTIONS]

Arguments:
  PATH                    Root directory or Python file (default: current directory)

Output Options:
  --json                  Print JSON output
  --details               Include detailed per-class/method info in JSON
  --by-class              Print per-class table
  --by-method             Print per-method table

Configuration:
  --config PATH           Path to config file
  --include-hidden        Include hidden files and directories
  --exclude-dir NAME      Directory to exclude (can be repeated)

Threshold Overrides:
  --max-nesting N         Override max nesting depth
  --max-scope N           Override max scope lines
  --max-inner N           Override max inner block lines
  --max-branches N        Override max conditional branches
  --max-bool-ops N        Override max boolean operators
  --max-blocks N          Override max blocks
  --max-class-branches N  Override class branch sum
  --max-class-bool-ops N  Override class max boolean operators
  --max-class-blocks N    Override class block sum
  --max-module-branches N Override module branch sum
  --max-module-bool-ops N Override module max boolean operators
  --max-module-blocks N   Override module block sum

Other:
  --version               Show version
```

## Exit Codes

- **0**: No violations found
- **2**: One or more complexity violations detected

## Development

```bash
# Install dependencies
uv sync --dev

# Run type checking
uv run pyright

# Run linting
uv run ruff check

# Run tests
uv run pytest

# Analyze the project itself
pycpx pycpx
```