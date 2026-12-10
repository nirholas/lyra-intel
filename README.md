# Lyra Intel

Lyra Intel is a Python codebase analysis engine and command line tool that scans a repository for structure, dependencies, complexity, dead code, git history and security issues, and ships an MCP server so Claude and other MCP clients can run the same analysis.

Documentation: https://lyra-intel.modelcontextprotocol.name

- 116 Python modules in 43 packages under `src/`: collectors, analyzers, security scanner, forensics, knowledge graph, reports, REST API server, dashboard and more.
- Runs locally by default. Results go to stdout, a SQLite file or an output directory; AI providers are used only when you configure one.
- License: proprietary, all rights reserved. See [License](#license) before you use or redistribute it.

## Install

Lyra Intel is not on PyPI. Install it from a clone (Python 3.10 or newer):

```bash
git clone https://github.com/nirholas/lyra-intel.git
cd lyra-intel
pip install -e .
```

Optional extras are declared in `pyproject.toml`: `ai` (openai, anthropic, sentence-transformers), `export` (reportlab, openpyxl), `discovery` (aiohttp), `postgres`, `cloud-aws`, `cloud-gcp`, `cloud-azure`, `enterprise` (ldap3, python-saml), `streaming`, `monitoring` and `dev`. Example: `pip install -e ".[export]"`.

## Quick start

```bash
# Quick scan: file count, lines, git history, code units, patterns
python cli.py scan /path/to/repo

# Full engine analysis; metrics print as JSON on stdout (logs go to stderr)
python cli.py analyze /path/to/repo --json > results.json

# Complexity, dead code, security and search
python cli.py complexity /path/to/repo
python cli.py dead-code /path/to/repo
python cli.py security /path/to/repo --output security-report.md
python cli.py search "subprocess" /path/to/repo --max-results 20

# Report in markdown, html or json
python cli.py report /path/to/repo --type security --format markdown --output report.md
```

`analyze --json` prints the engine metrics, for example:

```json
{
  "total_files": 4,
  "total_lines": 799,
  "ast_nodes": 28,
  "dependencies": 30,
  "commits": 4,
  "doc_files": 0,
  "patterns_found": 5
}
```

`python cli.py --help` lists every command: `analyze`, `scan`, `search`, `query`, `report`, `serve`, `worker`, `status`, `forensic`, `complexity`, `dead-code`, `dashboard`, `test`, `benchmark`, `security`, `knowledge-graph`, `commit-history`, `generate`, `profile` and `docs`.

Use it from Python:

```python
import asyncio
from src import LyraIntelEngine, EngineConfig, ProcessingMode

engine = LyraIntelEngine(EngineConfig(mode=ProcessingMode.LOCAL, max_workers=8))
result = asyncio.run(engine.analyze_repository("/path/to/repo"))
print(result.metrics)
```

## What it analyzes

| Area | What the code does | Where |
|------|--------------------|-------|
| Files and git | Parallel file crawl with line counts; commit history, authors, insertions and deletions | `src/collectors/` |
| Code structure | Python through the `ast` module (functions, classes, imports, complexity). JavaScript and TypeScript through regular expressions. Go, Rust and Java files are counted for lines and comments only | `src/analyzers/ast_analyzer.py` |
| Dependencies | Import graph with circular dependency detection | `src/analyzers/dependency_mapper.py` |
| Patterns | Code smells and anti-patterns | `src/analyzers/pattern_detector.py` |
| Security | 17 built-in rules (hardcoded passwords, API keys, AWS keys and private keys, SQL injection, XSS, command injection, eval, path traversal, unsafe deserialization, weak hashes, hardcoded IV or salt, missing authentication, SSRF, debug mode), a small dependency advisory table, custom rules, scores, CWE and OWASP tags | `src/security/` |
| Forensics | Cyclomatic complexity and maintainability, dead code, documentation mapping | `src/forensics/` |
| Search and knowledge graph | Code text search (literal or regex), embedding-based semantic search module, knowledge graph builder | `src/search/`, `src/knowledge/` |
| Reports and exports | Executive, technical, security and architecture reports; JSON, CSV and more with the `export` extra | `src/reports/`, `src/export/` |
| Extras | Code generation, migration planning, profiling, schema analysis, doc generation, workflow engine, plugin system, SSO and RBAC modules, Prometheus metrics | `src/` |

Standalone C++, C#, Ruby and PHP parsers exist in `src/analyzers/` but are not wired into the engine yet.

## MCP server for Claude and other clients

`lyra-intel-mcp` ([npm](https://www.npmjs.com/package/lyra-intel-mcp), source in [mcp-server/](mcp-server/)) runs over stdio and exposes 12 tools:

| Tool | What it does |
|------|--------------|
| `analyze-codebase` | Runs `cli.py scan` or `analyze`; `deep` adds complexity and security reports |
| `search-code` | Literal or regex search in a directory |
| `get-complexity` | Cyclomatic complexity and maintainability for a path |
| `get-security-issues` | Security findings report for a path |
| `diff-analyze` | Git diff between two refs with risk and impact |
| `generate-docs` | Generates API, README or architecture docs from the code |
| `forensic-scan` | Dead code, technical debt and orphaned docs |
| `discovery-scan-github`, `discovery-analyze-repo`, `discovery-submit-tool`, `discovery-run-pipeline`, `discovery-get-stats` | Find MCP tool repositories on GitHub and score them (needs the `discovery` extra) |

The npm package is only the bridge. Point it at a clone with `LYRA_REPO_PATH`:

```bash
claude mcp add lyra-intel -e LYRA_REPO_PATH="$(pwd)" -- npx -y lyra-intel-mcp
```

```json
{
  "mcpServers": {
    "lyra-intel": {
      "command": "npx",
      "args": ["-y", "lyra-intel-mcp"],
      "env": { "LYRA_REPO_PATH": "/absolute/path/to/lyra-intel" }
    }
  }
}
```

Details and parameters: [mcp-server/README.md](mcp-server/README.md). A Claude Code plugin with a codebase-analysis skill is in [plugins/lyra-intel/](plugins/lyra-intel/).

### Hosted MCP endpoint

`https://modelcontextprotocol.name/mcp/lyra-intel` is a Streamable HTTP MCP endpoint that needs no install. It is a different tool set from the local server: six GitHub-API tools (`analyze_repo`, `get_repo_tree`, `search_code`, `get_file_content`, `get_repo_languages`, `get_recent_commits`) that read public repositories on GitHub.

```bash
curl -X POST https://modelcontextprotocol.name/mcp/lyra-intel \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## REST API and dashboard

```bash
python cli.py serve --port 8000          # REST API, standard library server
python scripts/launch_dashboard.py       # dashboard with GitHub import, http://localhost:8080
python cli.py dashboard --port 3000      # visualization server
```

`serve` registers `/health`, `/status` and `/api/v1/` routes for `analyze`, `analysis/{id}`, `repositories`, `query`, `search`, `reports`, `patterns`, `dependencies` and `metrics`. See [docs/API.md](docs/API.md) and [docs/openapi.yaml](docs/openapi.yaml). Docker: `docker compose up` (see [docker-compose.yml](docker-compose.yml) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)).

## Development

```bash
pip install -e ".[dev]"
pytest tests
```

The test suite has 91 passing tests (one skipped). Layout, commands and rules for coding agents are in [AGENTS.md](AGENTS.md).

## FAQ

### What is Lyra Intel?

A Python engine and CLI that analyzes a repository on disk: file and line metrics, git history, Python and JavaScript/TypeScript code structure, dependency graphs, complexity, dead code and security findings. It also has a REST server, a dashboard and an MCP server.

### How do I install Lyra Intel?

Clone the repository and run `pip install -e .` with Python 3.10 or newer. It is not published on PyPI. The MCP bridge is on npm as `lyra-intel-mcp`, but it still needs a clone of this repository to do the analysis.

### Which languages does Lyra Intel support?

Full structure extraction works for Python (the `ast` module) and, approximately, for JavaScript and TypeScript (regular expressions, not a real parser). Go, Rust and Java files are recognized but only counted for lines and comments. The security scanner works on text patterns, so it can flag code in any language it reads. Parsers for C++, C#, Ruby and PHP are in the source tree but are not used by the engine.

### Does my code leave my machine?

Not during `scan`, `analyze`, `complexity`, `dead-code`, `security` or `search`. AI features run only if you configure OpenAI or Anthropic keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, used by the discovery analyzer) or a local provider. Without a key the discovery analyzer uses a local heuristic provider. See [.env.example](.env.example).

### What does the security scanner detect?

Seventeen built-in rules: hardcoded passwords, API keys, AWS access keys and private keys; SQL injection and raw SQL; XSS and dangerously set HTML; command injection; `eval`; path traversal; unsafe deserialization; weak hash algorithms; hardcoded IV or salt; missing authentication; SSRF; and debug mode. Findings carry severity, file, line, CWE and OWASP category, and you can add custom rules. It is a pattern scanner, not a replacement for a full SAST product.

### How do I use Lyra Intel with Claude Code or Claude Desktop?

Install the npm package through `npx -y lyra-intel-mcp` and set `LYRA_REPO_PATH` to your clone, as shown in the MCP section above. For a no-install option, add the hosted endpoint `https://modelcontextprotocol.name/mcp/lyra-intel`, which offers GitHub-API tools only.

### Where are results stored?

`analyze --json` prints metrics to stdout. The engine also stores results in SQLite by default (PostgreSQL and BigQuery backends are configurable), and `analyze --output DIR` sets the output directory (default `./lyra-output`).

### Is Lyra Intel open source?

No. The source is public on GitHub, but the [LICENSE](LICENSE) file is proprietary and reserves all rights: you need the owner's written permission to use, copy, modify or distribute it.

## License

Proprietary. Copyright 2026 nirholas. All rights reserved. See [LICENSE](LICENSE).
