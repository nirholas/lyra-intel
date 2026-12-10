# AGENTS.md

Guidance for coding agents working in this repository.

Lyra Intel is a Python codebase analysis engine and CLI with an MCP bridge written in TypeScript. License is proprietary (see LICENSE); do not change it.

## Layout

- `cli.py`: argparse CLI (`analyze`, `scan`, `search`, `security`, `complexity`, `dead-code`, `serve`, and more).
- `src/`: the engine, 43 packages. `src/core/engine.py` is the orchestrator; `src/collectors/`, `src/analyzers/`, `src/security/`, `src/forensics/`, `src/search/`, `src/knowledge/`, `src/reports/`, `src/api/` (stdlib HTTP server), `src/cli/interactive.py` (click and rich CLI, console script `lyra-intel`).
- `mcp-server/`: npm package `lyra-intel-mcp`. Tools in `mcp-server/src/tools/` shell out to `cli.py` through `cli-runner.ts`.
- `tests/`: pytest suite.
- `docs/`: MkDocs Material source for https://lyra-intel.modelcontextprotocol.name (`mkdocs.yml`, theme overrides in `overrides/`). `docs/index.html` is a separate hand-written landing page for GitHub Pages.
- `plugins/lyra-intel/`: Claude Code plugin and skill.

## Commands

    pip install -e ".[dev]"      # Python 3.10+
    pytest tests                 # 91 pass, 1 skipped at last count
    python cli.py scan src       # smoke test the CLI
    cd mcp-server && npm ci && npm run build   # TypeScript bridge

Delete `node_modules/` and `dist/` when you are done if disk is tight; neither is committed.

## Rules

- Third-party imports used by `src/cli/interactive.py` must be in the core `[project].dependencies` of `pyproject.toml` (enforced by `tests/test_packaging.py`).
- Write a failing test before fixing a bug, and keep the suite green.
- Do not invent features, counts or benchmarks in docs. Language support is what `src/analyzers/ast_analyzer.py` implements: Python via `ast`, JavaScript and TypeScript via regular expressions, Go, Rust and Java as line metrics only.
- Do not add or edit files under `.github/workflows/`.
- Do not commit secrets. API keys come from environment variables (see `.env.example`).
- Do not bump versions or publish packages unless the owner asks.
