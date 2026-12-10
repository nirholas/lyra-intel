"""Pins that the installed `lyra-intel` console script can import what it needs."""

import ast
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

tomllib = pytest.importorskip("tomllib", reason="tomllib needs Python 3.11+")


def _distribution_name(requirement: str) -> str:
    return re.split(r"[\s\[<>=!~;]", requirement, maxsplit=1)[0].lower().replace("_", "-")


def _third_party_imports(source_file: Path) -> set:
    tree = ast.parse(source_file.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return {n for n in names if n not in sys.stdlib_module_names and n != "src"}


def test_console_script_dependencies_are_core_dependencies():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    declared = {_distribution_name(dep) for dep in project["dependencies"]}

    target = project["scripts"]["lyra-intel"]
    module = target.split(":")[0]
    source = ROOT / (module.replace(".", "/") + ".py")

    missing = sorted(_third_party_imports(source) - declared)
    assert not missing, (
        f"`lyra-intel` ({target}) imports {missing} but pyproject.toml lists them "
        "only as optional extras, so a plain `pip install` cannot start it"
    )
