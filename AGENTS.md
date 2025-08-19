# Repository Guidelines

## Project Structure & Module Organization
- Root contains: `pycpx.py` (CLI + analyzer) and `SPECIFICATION.md` (feature spec).
- No package layout yet; the tool runs directly from `pycpx.py`.
- Future modules can live under `pycpx/` (package) and tests under `tests/`.

## Build, Test, and Development Commands
- Run CLI: `python pycpx.py .` — analyze current directory and print a module table.
- Per-class/method views: `python pycpx.py . --by-class` and `--by-method`.
- JSON output: `python pycpx.py . --json --details > metrics.json`.
- Version check: `python pycpx.py --version`.

## Coding Style & Naming Conventions
- Python 3.8+; standard library only. Use type hints and `dataclasses` (as in current code).
- Indentation: 4 spaces; max line length 100–120 chars.
- Naming: modules/files `snake_case`, functions/methods `snake_case`, classes `PascalCase`.
- CLI flags: kebab-case (e.g., `--by-class`, `--include-hidden`).
- Prefer pure functions and small visitors; avoid global state.

## Testing Guidelines
- Framework: `pytest` (recommended). Place tests in `tests/` named `test_*.py`.
- Cover parsing, metrics (nesting depth, scope lines), and table/JSON formatting.
- Quick local check: `python pycpx.py pycpx.py --by-method` (self-analyze) to spot regressions.

## Commit & Pull Request Guidelines
- Commits: imperative mood, concise scope, e.g., `analyzer: fix end_lineno fallback`.
- Include rationale and before/after notes for metric changes.
- PRs: clear description, linked issues, minimal diff, sample outputs (table/JSON), and manual run commands used.

## Security & Configuration Tips
- Analyzer reads files only; no code execution. Avoid running on untrusted repos if output location is sensitive.
- Hidden dirs and common caches are excluded by default; include via `--include-hidden` or exclude with repeated `--exclude-dir NAME`.
- Large trees: prefer JSON output and redirect to files to avoid terminal noise.
