# Repository Guidelines

## Project Structure & Module Organization
- Package: `pycpx/` (CLI, analyzer, helpers) and `SPECIFICATION.md` (feature spec).
- Entry points: `pycpx` console script and `python -m pycpx`.
- Tests live under `tests/` (pytest). No top-level `pycpx.py` is used.

## Build, Test, and Development Commands
- Run CLI (analyze current dir): `pycpx .` or `python -m pycpx .`.
- Per-class/method views: `pycpx . --by-class` and `pycpx . --by-method`.
- JSON output: `pycpx . --json --details > metrics.json` (includes `violations`).
- Config: `.pycpx.json` or `pyproject.toml` (`[tool.pycpx]`), or `--config path` (`.json`/`.toml`).
- Version: `pycpx --version` (prints `PyCpx 1.0.0`).
- Exit codes: 0 when no violations, 2 when violations exist.

Development helpers (optional):
- Install dev deps: `uv sync --dev`
- Type check: `uv run pyright`
- Lint: `uv run ruff check`
- Tests: `uv run pytest`
- Self-analyze quick check: `pycpx pycpx --by-method`

## Coding Style & Naming Conventions
- Python 3.11+; standard library only. Use type hints and `dataclasses`.
- Indentation: 4 spaces; max line length 100–120 chars.
- Naming: modules/files `snake_case`, functions/methods `snake_case`, classes `PascalCase`.
- CLI flags: kebab-case (e.g., `--by-class`, `--include-hidden`).
- Prefer pure functions and small visitors; avoid global state.

## Testing Guidelines
- Framework: `pytest`. Place tests in `tests/` named `test_*.py`.
- Cover parsing, metrics（nesting depth, scope lines, conditional branches, max boolean-ops, block count）, violations, and table/JSON formatting.
- Quick local check: `pycpx pycpx --by-method`（self-analyze） to spot regressions.
- CI: rely on non-zero exit (2) when violations exist.

## Commit & Pull Request Guidelines
- Commits: imperative mood, concise scope, e.g., `analyzer: fix end_lineno fallback`.
- Include rationale and before/after notes for metric changes.
- PRs: clear description, linked issues, minimal diff, sample outputs (table/JSON), and manual run commands used.

## Security & Configuration Tips
- Analyzer reads files only; no code execution. Avoid running on untrusted repos if output location is sensitive.
- Hidden dirs and common caches are excluded by default; include via `--include-hidden` or exclude with repeated `--exclude-dir NAME`.
- Large trees: prefer JSON output and redirect to files to avoid terminal noise.

## Lint Thresholds, Includes & Exclusions
- Thresholds: set via `.pycpx.json` → `thresholds.max_nesting/max_scope/max_inner/max_branches/max_bool_ops/max_blocks/max_class_* /max_module_*`, or via `pyproject.toml` under `[tool.pycpx.thresholds]`.
- CLI overrides: `--max-nesting/--max-scope/--max-inner/--max-branches/--max-bool-ops/--max-blocks/--max-class-*/--max-module-*`.
- Exclusions: prefer `exclude` (list of directory names). `exclude_dirs` is still supported for backward compatibility.
- Inclusions: optional `include` to limit analysis to specific directories.
- Merge rules: `--exclude-dir` entries are added to config; `include_hidden` is OR-merged between config and CLI.
- Rule IDs: `PCX001` nesting, `PCX002` scope lines, `PCX003` inner block lines, `PCX004` branches, `PCX005` bool-ops, `PCX006` blocks, `PCX007–009` class aggregates, `PCX010–012` module aggregates.

## Notes on Compatibility
- On Python < 3.11, automatic `pyproject.toml` parsing via `tomllib` is unavailable; prefer `.pycpx.json` or pass `--config`. The package itself targets Python 3.11+.
