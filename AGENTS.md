# Repository Guidelines

## Project Structure & Module Organization
- Root contains: `pycpx.py` (CLI + analyzer) and `SPECIFICATION.md` (feature spec).
- No package layout yet; the tool runs directly from `pycpx.py`.
- Future modules can live under `pycpx/` (package) and tests under `tests/`.

## Build, Test, and Development Commands
- Run CLI: `python pycpx.py .` — analyze and print module table; violations are reported at the end and cause exit code 2.
- Per-class/method views: `python pycpx.py . --by-class` and `--by-method`.
- JSON output: `python pycpx.py . --json --details > metrics.json` (includes `violations` and complexity metrics).
- Config file: `.pycpx.json` or `--config path`.
- Config file: `.pycpx.json` or `pyproject.toml` (`[tool.pycpx]`), or `--config path` (`.json`/`.toml`).
- Version check: `python pycpx.py --version`.

## Coding Style & Naming Conventions
- Python 3.8+; standard library only. Use type hints and `dataclasses` (as in current code).
- Indentation: 4 spaces; max line length 100–120 chars.
- Naming: modules/files `snake_case`, functions/methods `snake_case`, classes `PascalCase`.
- CLI flags: kebab-case (e.g., `--by-class`, `--include-hidden`).
- Prefer pure functions and small visitors; avoid global state.

## Testing Guidelines
- Framework: `pytest` (recommended). Place tests in `tests/` named `test_*.py`.
- Cover parsing, metrics (nesting depth, scope lines, conditional branches, max boolean-ops, block count), and table/JSON formatting.
- Quick local check: `python pycpx.py pycpx.py --by-method` (self-analyze) to spot regressions.
- Violation exit: in CI, rely on non-zero exit when violations exist.

## Commit & Pull Request Guidelines
- Commits: imperative mood, concise scope, e.g., `analyzer: fix end_lineno fallback`.
- Include rationale and before/after notes for metric changes.
- PRs: clear description, linked issues, minimal diff, sample outputs (table/JSON), and manual run commands used.

## Security & Configuration Tips
- Analyzer reads files only; no code execution. Avoid running on untrusted repos if output location is sensitive.
- Hidden dirs and common caches are excluded by default; include via `--include-hidden` or exclude with repeated `--exclude-dir NAME`.
- Large trees: prefer JSON output and redirect to files to avoid terminal noise.

## Lint Thresholds & Exclusions
- Thresholds: set via `.pycpx.json` → `thresholds.max_nesting/max_scope/max_inner/max_branches/max_bool_ops/max_blocks/max_class_* /max_module_*`, or CLI flags `--max-nesting/--max-scope/--max-inner/--max-branches/--max-bool-ops/--max-blocks/--max-class-*/--max-module-*`.
- Exclusions: `.pycpx.json` → `exclude_dirs` and `include_hidden`. CLI flags merge/override.
- Rule IDs: `PCX001` nesting, `PCX002` scope lines, `PCX003` inner block lines, `PCX004` branches, `PCX005` bool-ops, `PCX006` blocks, `PCX007–009` class aggregates, `PCX010–012` module aggregates.
