"""
Example plugin implementations for Lyra Intel.

Each class implements the real plugin contracts from ``plugin_base`` and can be
loaded with ``PluginManager.load_plugin``:

- ``CodeQualityPlugin``: analyzer for duplication, dead code and long functions
- ``MetricsCollectorPlugin``: analyzer for line counts, complexity, maintainability
- ``JSONReportPlugin`` / ``HTMLReportPlugin``: exporters
- ``GitLabIssuePlugin``: hook that files a GitLab issue when an analysis finishes
"""

import asyncio
import html
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from .plugin_base import (
    AnalyzerPlugin,
    ExporterPlugin,
    HookPlugin,
    PluginMetadata,
    PluginType,
)

logger = logging.getLogger(__name__)

LONG_FUNCTION_LINES = 50
DUPLICATE_BLOCK_LINES = 5
MIN_DUPLICATE_BLOCK_CHARS = 20


def language_for_path(file_path: str) -> str:
    """Map a file path to the language name the heuristics understand."""
    return {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
    }.get(Path(file_path).suffix.lower(), "")


class CodeQualityPlugin(AnalyzerPlugin):
    """
    Advanced code quality analysis.

    Detects:
    - Code duplication
    - Dead code (Python)
    - Long functions (Python)
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="code-quality",
            version="1.0.0",
            description="Advanced code quality analyzer",
            plugin_type=PluginType.ANALYZER,
        )

    async def initialize(self, config: Dict[str, Any]) -> bool:
        self.configure(config)
        return True

    async def shutdown(self) -> None:
        self._config.clear()

    def supported_extensions(self) -> List[str]:
        return [".py", ".js", ".ts"]

    async def analyze(
        self,
        file_path: str,
        content: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        language = language_for_path(file_path)
        lines = content.split("\n")

        duplicates = self._detect_duplicates(lines)
        dead_code = self._detect_dead_code(content, language)
        long_functions = self._detect_long_functions(content, language)

        issues: List[Dict[str, Any]] = []
        if duplicates:
            issues.append({
                "type": "duplication",
                "severity": "medium",
                "count": len(duplicates),
                "description": f"Found {len(duplicates)} duplicate code blocks",
            })
        if dead_code:
            issues.append({
                "type": "dead_code",
                "severity": "low",
                "items": dead_code,
                "description": f"Found {len(dead_code)} unused definitions",
            })
        if long_functions:
            issues.append({
                "type": "long_function",
                "severity": "medium",
                "items": long_functions,
                "count": len(long_functions),
                "description": (
                    f"Found {len(long_functions)} functions longer than "
                    f"{LONG_FUNCTION_LINES} lines"
                ),
            })

        return {
            "quality_score": max(0.0, 100.0 - len(issues) * 10.0),
            "issues": issues,
            "metrics": {
                "total_lines": len(lines),
                "duplicate_blocks": len(duplicates),
                "dead_code_items": len(dead_code),
                "long_functions": len(long_functions),
            },
        }

    def _detect_duplicates(self, lines: List[str]) -> List[Dict[str, Any]]:
        """Detect repeated blocks of consecutive lines."""
        duplicates = []
        seen_blocks: Dict[tuple, int] = {}

        for i in range(len(lines) - DUPLICATE_BLOCK_LINES + 1):
            block = tuple(lines[i:i + DUPLICATE_BLOCK_LINES])
            if len("\n".join(block).strip()) < MIN_DUPLICATE_BLOCK_CHARS:
                continue

            if block in seen_blocks:
                duplicates.append({
                    "line_start": i + 1,
                    "line_end": i + DUPLICATE_BLOCK_LINES,
                    "duplicate_of": seen_blocks[block],
                })
            else:
                seen_blocks[block] = i + 1

        return duplicates

    def _detect_dead_code(self, code: str, language: str) -> List[str]:
        """Find public Python functions and classes that are never referenced."""
        if language != "python":
            return []

        dead = []
        definitions = re.findall(r"^\s*(?:async\s+def|def|class)\s+(\w+)", code, re.MULTILINE)
        for name in definitions:
            if name.startswith("_"):
                continue
            if len(re.findall(rf"\b{re.escape(name)}\b", code)) == 1:
                dead.append(name)
        return dead

    def _detect_long_functions(self, code: str, language: str) -> List[Dict[str, Any]]:
        """Find Python functions longer than LONG_FUNCTION_LINES lines."""
        if language != "python":
            return []

        lines = code.split("\n")
        found: List[Dict[str, Any]] = []
        current: Optional[Dict[str, Any]] = None

        def close(end_index: int) -> None:
            nonlocal current
            if current is None:
                return
            length = end_index - current["start"]
            if length > LONG_FUNCTION_LINES:
                found.append({
                    "name": current["name"],
                    "line_start": current["start"] + 1,
                    "line_end": end_index,
                    "length": length,
                })
            current = None

        for i, line in enumerate(lines):
            stripped = line.lstrip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(stripped)

            if current is not None and indent <= current["indent"]:
                close(i)

            match = re.match(r"(?:async\s+)?def\s+(\w+)", stripped)
            if match and current is None:
                current = {"name": match.group(1), "start": i, "indent": indent}

        close(len(lines))
        return found


class MetricsCollectorPlugin(AnalyzerPlugin):
    """Collects line counts, a cyclomatic-style complexity and a maintainability index."""

    COMPLEXITY_KEYWORDS = ("if", "elif", "for", "while", "try", "except", "with")

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="metrics-collector",
            version="1.0.0",
            description="Collects custom code metrics",
            plugin_type=PluginType.ANALYZER,
        )

    async def initialize(self, config: Dict[str, Any]) -> bool:
        self.configure(config)
        return True

    async def shutdown(self) -> None:
        self._config.clear()

    def supported_extensions(self) -> List[str]:
        return [".py"]

    async def analyze(
        self,
        file_path: str,
        content: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        lines = content.split("\n")
        comment_lines = sum(1 for line in lines if line.strip().startswith("#"))
        blank_lines = sum(1 for line in lines if not line.strip())
        complexity = self._calculate_complexity(lines)

        return {
            "loc": {
                "total": len(lines),
                "code": len(lines) - comment_lines - blank_lines,
                "comments": comment_lines,
                "blank": blank_lines,
            },
            "complexity": complexity,
            "maintainability": self._calculate_maintainability(lines, complexity),
        }

    def _calculate_complexity(self, lines: List[str]) -> int:
        """1 plus one per branching statement at the start of a line."""
        complexity = 1
        for line in lines:
            first_word = re.match(r"\s*(\w+)", line)
            if first_word and first_word.group(1) in self.COMPLEXITY_KEYWORDS:
                complexity += 1
        return complexity

    def _calculate_maintainability(self, lines: List[str], complexity: int) -> float:
        """Maintainability index from 0 to 100."""
        code_lines = [line for line in lines if line.strip()]
        loc = len(code_lines)
        if loc == 0:
            return 100.0

        comments = sum(1 for line in code_lines if line.strip().startswith("#"))
        comment_ratio = comments / loc
        complexity_penalty = min(complexity / loc * 20, 40)

        score = 100.0 - complexity_penalty + comment_ratio * 20
        return max(0.0, min(100.0, score))


class JSONReportPlugin(ExporterPlugin):
    """Writes analysis results as a JSON report."""

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="json-report",
            version="1.0.0",
            description="Generate JSON format reports",
            plugin_type=PluginType.EXPORTER,
        )

    async def initialize(self, config: Dict[str, Any]) -> bool:
        self.configure(config)
        return True

    async def shutdown(self) -> None:
        self._config.clear()

    def supported_formats(self) -> List[str]:
        return ["json"]

    async def export(
        self,
        data: Dict[str, Any],
        output_path: str,
        options: Dict[str, Any],
    ) -> str:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        return str(path)


class HTMLReportPlugin(ExporterPlugin):
    """Writes analysis results as a standalone HTML report."""

    STYLE = """
        body { font-family: Arial, sans-serif; margin: 40px; }
        h1 { color: #333; }
        .metric { background: #f5f5f5; padding: 15px; margin: 10px 0; border-radius: 5px; }
        .metric-value { font-size: 24px; font-weight: bold; color: #0066cc; }
        table { border-collapse: collapse; width: 100%; margin: 20px 0; }
        th, td { border: 1px solid #ddd; padding: 12px; text-align: left; }
        th { background-color: #2e7d32; color: white; }
        .severity-critical, .severity-high { color: #d32f2f; }
        .severity-medium { color: #f57c00; }
        .severity-low { color: #8d6e00; }
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="html-report",
            version="1.0.0",
            description="Generate standalone HTML reports",
            plugin_type=PluginType.EXPORTER,
        )

    async def initialize(self, config: Dict[str, Any]) -> bool:
        self.configure(config)
        return True

    async def shutdown(self) -> None:
        self._config.clear()

    def supported_formats(self) -> List[str]:
        return ["html"]

    async def export(
        self,
        data: Dict[str, Any],
        output_path: str,
        options: Dict[str, Any],
    ) -> str:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.render(data, options.get("title", "Analysis Report")), encoding="utf-8")
        return str(path)

    def render(self, data: Dict[str, Any], title: str) -> str:
        """Render the report. Every dynamic value is HTML-escaped."""
        esc = lambda value: html.escape(str(value))

        parts = [
            "<!DOCTYPE html>",
            '<html lang="en">',
            f"<head><meta charset=\"utf-8\"><title>{esc(title)}</title><style>{self.STYLE}</style></head>",
            f"<body><h1>{esc(title)}</h1>",
            '<div class="metrics">',
        ]

        for key, value in data.get("metrics", {}).items():
            parts.append(
                '<div class="metric">'
                f"<div>{esc(key.replace('_', ' ').title())}</div>"
                f'<div class="metric-value">{esc(value)}</div>'
                "</div>"
            )
        parts.append("</div>")

        findings = data.get("security", {}).get("findings", [])
        if findings:
            parts.append(
                "<h2>Issues Found</h2><table><tr>"
                "<th>Severity</th><th>Title</th><th>File</th><th>Line</th><th>Description</th></tr>"
            )
            for finding in findings:
                severity = str(finding.get("severity", "low")).lower()
                parts.append(
                    "<tr>"
                    f'<td class="severity-{esc(severity)}">{esc(severity.upper())}</td>'
                    f"<td>{esc(finding.get('title', 'unknown'))}</td>"
                    f"<td>{esc(finding.get('file_path', ''))}</td>"
                    f"<td>{esc(finding.get('line_number', ''))}</td>"
                    f"<td>{esc(finding.get('description', ''))}</td>"
                    "</tr>"
                )
            parts.append("</table>")

        parts.append("</body></html>")
        return "\n".join(parts)


class GitLabIssuePlugin(HookPlugin):
    """
    Files a GitLab issue summarising an analysis when the ``analysis.complete``
    hook fires.

    Config: ``token`` (required), ``project_id`` (required), ``api_url``
    (default ``https://gitlab.com/api/v4``), ``labels`` (default ``["analysis"]``).
    """

    HOOK_POINT = "analysis.complete"

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="gitlab",
            version="1.0.0",
            description="GitLab integration: opens an issue with the analysis summary",
            plugin_type=PluginType.HOOK,
            config_schema={
                "token": "GitLab personal access token (required)",
                "project_id": "GitLab project id or URL-encoded path (required)",
                "api_url": "GitLab API base URL",
                "labels": "Labels applied to the issue",
            },
        )

    async def initialize(self, config: Dict[str, Any]) -> bool:
        self.configure(config)
        if not self._config.get("token") or not self._config.get("project_id"):
            logger.error("GitLab plugin needs both 'token' and 'project_id'")
            self.disable()
            return False
        return True

    async def shutdown(self) -> None:
        self._config.clear()

    def hook_points(self) -> List[str]:
        return [self.HOOK_POINT]

    async def execute(self, hook_point: str, data: Dict[str, Any]) -> Dict[str, Any]:
        result = dict(data)
        result["gitlab_issue_created"] = await asyncio.to_thread(self._create_issue, data)
        return result

    def _create_issue(self, data: Dict[str, Any]) -> bool:
        import requests

        api_url = self._config.get("api_url", "https://gitlab.com/api/v4").rstrip("/")
        project = requests.utils.quote(str(self._config["project_id"]), safe="")
        try:
            response = requests.post(
                f"{api_url}/projects/{project}/issues",
                headers={"PRIVATE-TOKEN": self._config["token"]},
                json={
                    "title": data.get("title", "Analysis Report"),
                    "description": data.get("summary", json.dumps(data.get("metrics", {}), indent=2)),
                    "labels": ",".join(self._config.get("labels", ["analysis"])),
                },
                timeout=10,
            )
        except requests.RequestException as exc:
            logger.error("GitLab issue creation failed: %s", exc)
            return False

        if response.status_code not in (200, 201):
            logger.error("GitLab returned HTTP %s: %s", response.status_code, response.text[:200])
            return False
        return True
