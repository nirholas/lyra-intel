"""
Comprehensive tests for Lyra Intel, written against the real public APIs.

Covers the analysis engine, security scanner, AST analyzer, dependency mapper,
plugin system, semantic search, exporters and the HTTP API server. Every test
works inside pytest's ``tmp_path`` so nothing is written to the repository or
to shared temp locations.
"""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from src.analyzers.ast_analyzer import ASTAnalyzer
from src.analyzers.dependency_mapper import DependencyMapper
from src.core.engine import EngineConfig, LyraIntelEngine, ProcessingMode
from src.export.exporter import ExportConfig, ExportFormat, Exporter
from src.plugins.example_plugins import (
    CodeQualityPlugin,
    HTMLReportPlugin,
    JSONReportPlugin,
    MetricsCollectorPlugin,
)
from src.plugins.plugin_manager import PluginManager
from src.search.semantic_search import SemanticSearch
from src.security.security_scanner import SecurityScanner


def write_files(root: Path, files: dict) -> None:
    for name, content in files.items():
        (root / name).write_text(content)


class TestAnalysisEngine:
    """Core analysis engine."""

    async def test_basic_analysis(self, tmp_path):
        write_files(tmp_path, {
            "hello.py": 'def hello_world():\n    """Say hello."""\n    print("Hello, World!")\n    return True\n\nhello_world()\n',
        })

        engine = LyraIntelEngine(EngineConfig(mode=ProcessingMode.LOCAL, max_workers=2))
        result = await engine.analyze_repository(str(tmp_path))

        assert result.success
        assert result.errors == []
        assert result.metrics["total_files"] == 1
        assert result.metrics["total_lines"] > 0
        assert result.metrics["ast_nodes"] >= 1

    async def test_multiple_files(self, tmp_path):
        write_files(tmp_path, {
            "file1.py": "def foo(): pass\n",
            "file2.py": "def bar(): pass\n",
            "file3.py": "def baz(): pass\n",
        })

        result = await LyraIntelEngine(EngineConfig()).analyze_repository(str(tmp_path))

        assert result.success
        assert result.metrics["total_files"] == 3

    async def test_missing_directory_is_reported_not_raised(self, tmp_path):
        result = await LyraIntelEngine(EngineConfig()).analyze_repository(str(tmp_path / "nope"))

        assert not result.success
        assert result.errors


class TestSecurityScanner:
    """Security scanning."""

    def test_detect_hardcoded_secrets(self):
        code = 'api_key = "sk_live_abc123def456ghi789jkl"\npassword = "MyPassword123"\n'

        findings = SecurityScanner().scan_file("settings.py", code)

        titles = {f.title for f in findings}
        assert "Hardcoded Password" in titles
        assert "Hardcoded API Key" in titles

    def test_detect_sql_injection(self):
        code = (
            "def get_user(cur, user_id):\n"
            '    cur.execute(f"SELECT * FROM users WHERE id={user_id}")\n'
        )

        findings = SecurityScanner().scan_file("db.py", code)

        sql = [f for f in findings if f.title == "SQL Injection Risk"]
        assert [f.line_number for f in sql] == [2]

    def test_no_false_positives_for_environment_variables(self):
        code = (
            "import os\n\n"
            "def get_config():\n"
            '    api_key = os.environ.get("API_KEY")\n'
            '    return {"key": api_key}\n'
        )

        assert SecurityScanner().scan_file("config.py", code) == []


class TestASTAnalyzer:
    """AST analyzer."""

    async def test_parse_python(self):
        code = (
            "class MyClass:\n"
            "    def method1(self):\n"
            "        pass\n\n"
            "    def method2(self, arg):\n"
            "        return arg * 2\n"
        )

        result = await ASTAnalyzer().analyze_file("my_class.py", code)

        assert result["metrics"]["classes"] == 1
        assert result["metrics"]["functions"] == 2
        assert {u["name"] for u in result["code_units"]} == {"MyClass", "method1", "method2"}

    async def test_parse_typescript(self):
        code = (
            "interface User {\n    name: string;\n    age: number;\n}\n\n"
            "function greet(user: User): string {\n    return `Hello, ${user.name}`;\n}\n"
        )

        result = await ASTAnalyzer().analyze_file("greet.ts", code)

        assert result["metrics"]["functions"] >= 1


class TestDependencyMapper:
    """Dependency mapping."""

    async def test_detect_imports(self):
        code = "import os\nimport sys\nfrom pathlib import Path\nfrom typing import Dict, List\n"

        result = await ASTAnalyzer().analyze_file("imports.py", code)

        modules = {imp["module"] for imp in result["imports"]}
        assert {"os", "sys", "pathlib", "typing"} <= modules

    async def test_detect_circular_deps(self, tmp_path):
        write_files(tmp_path, {"a.py": "import b\n", "b.py": "import a\n"})
        ast_results = await ASTAnalyzer().analyze_files([str(tmp_path / "a.py"), str(tmp_path / "b.py")])

        graph = await DependencyMapper().map_dependencies(ast_results, str(tmp_path))

        assert len(graph.get_circular_dependencies()) == 1


class TestPluginSystem:
    """Plugin system with the bundled example plugins."""

    async def test_load_plugin(self):
        manager = PluginManager()

        plugin = await manager.load_plugin(CodeQualityPlugin)

        assert plugin.name == "code-quality"
        assert [p["name"] for p in manager.list_plugins()] == ["code-quality"]

    async def test_manager_runs_analyzers_for_supported_extensions(self):
        manager = PluginManager()
        await manager.load_plugin(CodeQualityPlugin)
        await manager.load_plugin(MetricsCollectorPlugin)

        py_results = await manager.execute_analyzers("m.py", "x = 1\n", {})
        js_results = await manager.execute_analyzers("m.js", "var x = 1;\n", {})

        assert set(py_results) == {"code-quality", "metrics-collector"}
        assert set(js_results) == {"code-quality"}

    async def test_quality_plugin_flags_long_function_at_end_of_file(self):
        body = "".join(f"    value_{i} = {i}\n" for i in range(60))
        code = "def long_function():\n" + body

        result = await CodeQualityPlugin().analyze("long.py", code, {})

        long_issue = next(i for i in result["issues"] if i["type"] == "long_function")
        assert long_issue["items"][0]["name"] == "long_function"
        assert result["quality_score"] < 100.0

    async def test_quality_plugin_clean_code_scores_full(self):
        code = "def used():\n    return 1\n\nprint(used())\n"

        result = await CodeQualityPlugin().analyze("clean.py", code, {})

        assert result["issues"] == []
        assert result["quality_score"] == 100.0

    async def test_metrics_plugin_counts_lines(self):
        code = "# comment\n\nif True:\n    pass\n"

        result = await MetricsCollectorPlugin().analyze("m.py", code, {})

        assert result["loc"]["comments"] == 1
        assert result["loc"]["blank"] == 2
        assert result["complexity"] == 2

    async def test_exporter_plugins_write_files(self, tmp_path):
        data = {"metrics": {"total_files": 3}, "security": {"findings": [
            {"severity": "high", "title": "<b>XSS</b>", "file_path": "a.py", "line_number": 4, "description": "bad"},
        ]}}
        manager = PluginManager()
        await manager.load_plugin(JSONReportPlugin)
        await manager.load_plugin(HTMLReportPlugin)

        json_path = await manager.execute_exporters(data, str(tmp_path / "out" / "r.json"), "json", {})
        html_path = await manager.execute_exporters(data, str(tmp_path / "out" / "r.html"), "html", {"title": "T"})

        assert json.loads(Path(json_path).read_text()) == data
        html_text = Path(html_path).read_text()
        assert "<title>T</title>" in html_text
        assert "&lt;b&gt;XSS&lt;/b&gt;" in html_text
        assert "<b>XSS</b>" not in html_text


class TestSemanticSearch:
    """Semantic search over indexed code units."""

    def test_search_finds_the_matching_unit(self):
        units = [
            {
                "file_path": "auth.py", "name": "authenticate_user", "type": "function",
                "docstring": "Authenticate a user with username and password",
                "line_start": 1, "line_end": 1,
            },
            {
                "file_path": "charts.py", "name": "render_chart", "type": "function",
                "docstring": "Draw a bar chart of monthly revenue",
                "line_start": 1, "line_end": 1,
            },
        ]
        files = {
            "auth.py": "def authenticate_user(username, password): pass",
            "charts.py": "def render_chart(data): pass",
        }
        search = SemanticSearch()
        search.index_code(units, files)

        results = search.search("Authenticate a user with username and password")

        assert results
        assert results[0].file_path == "auth.py"
        assert results[0].score > 0.5
        assert all(r.file_path != "charts.py" or r.score < results[0].score for r in results)

    def test_search_matches_word_forms_and_ignores_unrelated_queries(self):
        units = [{
            "file_path": "auth.py", "name": "authenticate_user", "type": "function",
            "docstring": "Authenticate a user with username and password",
            "line_start": 1, "line_end": 1,
        }]
        search = SemanticSearch()
        search.index_code(units, {"auth.py": "def authenticate_user(username, password): pass"})

        assert [r.file_path for r in search.search("login authentication")] == ["auth.py"]
        assert search.search("kubernetes cluster autoscaler") == []


class TestExportFormats:
    """Exporters."""

    def test_json_export(self, tmp_path):
        exporter = Exporter(ExportConfig(output_dir=str(tmp_path)))

        result = exporter.export({"test": "data", "metrics": {"total": 100}}, "report", ExportFormat.JSON)

        assert result.path == str(tmp_path / "report.json")
        assert json.loads(Path(result.path).read_text())["test"] == "data"

    def test_csv_export(self, tmp_path):
        exporter = Exporter(ExportConfig(output_dir=str(tmp_path)))
        rows = [{"file": "a.py", "lines": 100}, {"file": "b.py", "lines": 200}]

        result = exporter.export(rows, "metrics", ExportFormat.CSV)

        text = Path(result.path).read_text()
        assert text.splitlines()[0] == "file,lines"
        assert '"a.py"' in text and '"b.py"' in text


class TestAPIServer:
    """HTTP API server, started on an ephemeral port."""

    @pytest.fixture
    def base_url(self):
        from src.api.server import APIConfig, APIServer

        server = APIServer(APIConfig(port=0))
        server.start(blocking=False)
        host, port = server._server.server_address
        yield f"http://{host}:{port}"
        server.stop()

    def test_health_endpoint(self, base_url):
        with urllib.request.urlopen(f"{base_url}/health", timeout=5) as response:
            body = json.loads(response.read())

        assert response.status == 200
        assert body["status"] == "healthy"

    def test_unknown_route_is_404(self, base_url):
        with pytest.raises(urllib.error.HTTPError) as excinfo:
            urllib.request.urlopen(f"{base_url}/no-such-route", timeout=5)

        assert excinfo.value.code == 404


class TestIntegration:
    """End-to-end workflow."""

    @pytest.mark.integration
    async def test_full_analysis_workflow(self, tmp_path):
        write_files(tmp_path, {
            "main.py": (
                "import os\n\n"
                "def main():\n"
                '    api_key = "hardcoded_key_1234567890"\n'
                '    print(f"API Key: {api_key}")\n\n'
                'if __name__ == "__main__":\n'
                "    main()\n"
            ),
            "utils.py": "def helper():\n    return True\n",
        })

        result = await LyraIntelEngine(EngineConfig()).analyze_repository(str(tmp_path))
        scanner = SecurityScanner()
        findings = [
            finding
            for path in sorted(tmp_path.glob("*.py"))
            for finding in scanner.scan_file(str(path), path.read_text())
        ]

        assert result.success
        assert result.metrics["total_files"] == 2
        assert [f.file_path for f in findings] == [str(tmp_path / "main.py")]


class TestPerformance:
    """Performance."""

    @pytest.mark.slow
    async def test_large_file_analysis(self):
        large_code = "\n".join(f"def func_{i}(): pass" for i in range(1000))

        start = time.perf_counter()
        result = await ASTAnalyzer().analyze_file("large.py", large_code)
        duration = time.perf_counter() - start

        assert duration < 10.0
        assert result["metrics"]["functions"] == 1000
