"""Tests for the dependency mapper graph."""

import pytest

from src.analyzers.ast_analyzer import ASTAnalyzer
from src.analyzers.dependency_mapper import DependencyMapper


async def build_graph(root, files):
    for name, source in files.items():
        (root / name).write_text(source)
    results = await ASTAnalyzer().analyze_files([str(root / name) for name in files])
    return await DependencyMapper().map_dependencies(results, str(root))


@pytest.mark.asyncio
async def test_circular_imports_are_detected(tmp_path):
    graph = await build_graph(tmp_path, {"a.py": "import b\n", "b.py": "import a\n"})

    cycles = graph.get_circular_dependencies()

    assert len(cycles) == 1
    assert set(cycles[0]) == {"a.py", "b.py"}


@pytest.mark.asyncio
async def test_nodes_and_edges_use_the_same_repo_relative_paths(tmp_path):
    graph = await build_graph(tmp_path, {"a.py": "import b\n", "b.py": "x = 1\n"})

    assert set(graph.nodes) == {"a.py", "b.py"}
    assert [dep.target_file for dep in graph.get_dependencies("a.py")] == ["b.py"]
    assert [dep.source_file for dep in graph.get_dependents("b.py")] == ["a.py"]


@pytest.mark.asyncio
async def test_impact_analysis_follows_dependents(tmp_path):
    graph = await build_graph(
        tmp_path, {"a.py": "import b\n", "b.py": "import c\n", "c.py": "x = 1\n"}
    )

    impact = DependencyMapper().analyze_impact(graph, ["c.py"])

    assert impact["direct_dependents"] == ["b.py"]
    assert impact["indirect_dependents"] == ["a.py"]
