# Lyra Intel MCP Server

`lyra-intel-mcp` is a Model Context Protocol (MCP) server over stdio that lets Claude, Cursor and other MCP clients run Lyra Intel codebase analysis on a local checkout: metrics, complexity, code search, security scanning, git diff impact, generated docs and forensic scans. It exposes 12 tools.

## Requirements

- Node.js 18 or newer.
- A clone of [nirholas/lyra-intel](https://github.com/nirholas/lyra-intel) with its Python dependencies installed (`pip install -e .`, Python 3.10+). The npm package contains only the MCP bridge. The four analysis tools (`analyze-codebase`, `search-code`, `get-complexity`, `get-security-issues`) and the discovery tools run the engine's `cli.py` and Python modules from that clone.
- The five `discovery-*` tools also need `pip install -e ".[discovery]"` (adds aiohttp), and `GITHUB_TOKEN` is recommended for GitHub rate limits.
- `LYRA_REPO_PATH`: absolute path to the clone. Without it the server looks for `cli.py` in the parent of its working directory, then in the working directory, and returns an error that says so when it finds none.
- `LYRA_PYTHON` (optional): Python interpreter to use, default `python3`.

## Installation

```bash
git clone https://github.com/nirholas/lyra-intel && cd lyra-intel && pip install -e .

# Claude Code
claude mcp add lyra-intel -e LYRA_REPO_PATH="$(pwd)" -- npx -y lyra-intel-mcp
```

Claude Desktop (`claude_desktop_config.json`: `~/Library/Application Support/Claude/` on macOS, `%APPDATA%\Claude\` on Windows):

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

Restart the client after editing its config.

### From source

```bash
cd mcp-server
npm install
npm run build
LYRA_REPO_PATH=.. npm start
```

## Usage

Ask in plain language, for example:

```
"Analyze my project at /path/to/project for security issues"
"Search for 'subprocess' in /path/to/project/src"
"Check complexity of /path/to/project/src/auth"
"Scan GitHub for new MCP crypto tools from the last 7 days"
```

## Tools Available

### Analysis Tools

These run `cli.py` from the clone at `LYRA_REPO_PATH` and return its output.

#### analyze-codebase
Analyze a local path. `depth` is `quick` (file, git and pattern scan), `standard` (default; engine metrics as JSON: files, lines, AST nodes, dependencies, commits, patterns) or `deep` (standard plus the complexity and security reports). `focusAreas` (`complexity`, `security`) appends those reports at any depth.

#### search-code
Search a directory for a literal string or a regular expression (`regex: true`). Parameters: `query`, `path` (default `.`), `regex`, `limit`. Returns file, line and matching text. This is text search, not embedding-based search.

#### get-complexity
Cyclomatic complexity, maintainability and the most complex functions for a file or directory. Parameter: `path`.

#### get-security-issues
Security scan of a path (code patterns, hardcoded secrets, dependency advisories). Returns the findings report with severity, file, line, CWE and OWASP category. Parameter: `path`.

### Enhanced Tools

#### diff-analyze
Analyze git diffs between commits/branches to understand changes, impact, and risk.

```
Analyze the diff between main and feature-branch in my project
Show me what changed in the last commit and its risk level
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `path` | string | required | Path to the git repository |
| `sourceRef` | string | HEAD~1 | Source git reference (commit, branch, tag) |
| `targetRef` | string | HEAD | Target git reference (commit, branch, tag) |
| `includeImpact` | boolean | true | Include impact analysis (affected tests, risk score) |
| `maxDepth` | number | 3 | Maximum depth for impact propagation analysis |
| `focusFiles` | string[] | - | Specific files/patterns to focus on |

**Returns:**
- Files changed with additions/deletions
- Semantic changes (functions, classes added/removed)
- Risk score and risk level (low/medium/high/critical)
- Impacted areas (Security, API, Data Layer, etc.)
- Actionable recommendations

#### generate-docs
Auto-generate documentation from code analysis.

```
Generate API documentation for my project in markdown format
Create a README for /path/to/codebase
Generate architecture docs for my Python project
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `path` | string | required | Path to the codebase to document |
| `outputFormat` | enum | markdown | Output format: markdown, html, json |
| `docType` | enum | api | Type: api, readme, architecture, all |
| `includeExamples` | boolean | true | Include code examples |
| `includeToc` | boolean | true | Include table of contents |
| `projectName` | string | - | Project name for header |

**Returns:**
- Generated documentation in requested format
- Sections breakdown
- Statistics (files scanned, word count)

#### forensic-scan
Deep analysis to find dead code, tech debt, and orphaned documentation.

```
Scan my project for dead code and unused functions
Find technical debt in the codebase
Run a full forensic analysis with git history
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `path` | string | required | Path to the repository |
| `scanType` | enum | full | Type: dead-code, tech-debt, orphans, full |
| `includeGitHistory` | boolean | true | Include git history analysis |
| `minConfidence` | number | 0.7 | Minimum confidence threshold (0.0-1.0) |
| `excludePatterns` | string[] | - | Patterns to exclude from scan |
| `maxFileSize` | number | 10 | Maximum file size in MB |

**Returns:**
- Dead code items with confidence scores
- Technical debt (TODOs, FIXMEs, large files, deep nesting)
- Orphaned documentation
- Git stale file analysis
- Overall health score (0-100)
- Prioritized recommendations

### Discovery Tools

#### discovery-scan-github
Scan GitHub for new MCP crypto tool repositories.

```
Scan GitHub for MCP crypto repositories from the last 7 days with minimum 5 stars
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `daysBack` | number | 7 | How many days back to search |
| `minStars` | number | 0 | Minimum stars required |
| `queries` | string[] | - | Custom search queries |
| `maxResults` | number | 50 | Maximum repos to return |

#### discovery-analyze-repo
Analyze a GitHub repository to extract MCP tool definitions.

```
Analyze https://github.com/owner/mcp-crypto-tools for MCP tools
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `repoUrl` | string | required | GitHub repository URL |
| `checkSecurity` | boolean | true | Run security analysis |

#### discovery-submit-tool
Submit validated tools to the Lyra Registry.

```
Submit tools from github.com/owner/repo to the registry (dry run)
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `repoUrl` | string | required | GitHub repository URL |
| `dryRun` | boolean | true | Simulate without submitting |
| `minQualityScore` | number | 50 | Minimum quality threshold |
| `minSecurityScore` | number | 70 | Minimum security threshold |

#### discovery-run-pipeline
Run the complete discovery pipeline.

```
Run the full discovery pipeline for the last 3 days and submit approved tools
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `daysBack` | number | 7 | Days to search back |
| `submit` | boolean | false | Submit to registry |
| `dryRun` | boolean | true | Simulate submission |
| `maxRepos` | number | 20 | Max repos to process |

#### discovery-get-stats
Get discovery module statistics.

```
Show discovery statistics and recent runs
```

## Architecture

```
MCP client (Claude, Cursor, ...)
        |  stdio, MCP
Lyra Intel MCP server (Node.js, mcp-server/src)
        |  spawns python3 cli.py / python -m src.discovery.cli
Lyra Intel engine (Python, repository root)
```

## Troubleshooting

### "Lyra Intel engine not found"

Set `LYRA_REPO_PATH` to the root of a clone that contains `cli.py`, and make sure `python3 cli.py status` works there (or set `LYRA_PYTHON`).

### MCP server not responding

1. Check `node --version` is 18 or newer.
2. Check the client config is valid JSON and restart the client.
3. Run `LYRA_REPO_PATH=/path/to/clone npx -y lyra-intel-mcp` in a terminal; it should wait silently on stdin.

### Large codebases

Start with `depth: "quick"`, or point the tool at a subdirectory.

## Development

Add a tool by exporting a `UnifiedTool` (name, description, zod schema, `execute`) from a file under `src/tools/` and adding it to `toolRegistry` in `src/tools/registry.ts`. Rebuild with `npm run build`. There is no automated test suite for the bridge yet; the Python engine is covered by `pytest tests` in the repository root.

## Documentation

- [Model Context Protocol](https://modelcontextprotocol.io/)
- [Lyra Intel documentation](https://lyra-intel.modelcontextprotocol.name)

## License

Proprietary, all rights reserved. See [LICENSE](../LICENSE).
