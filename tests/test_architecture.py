"""Dependency rules between layers. A broken rule means the architecture is eroding."""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "est01"

# package -> est01 packages it may import (itself is always allowed)
ALLOWED = {
    "core": set(),
    "extraction": {"core"},
    "infra": {"core"},
    "app": {"core", "extraction"},
    "evaluation": {"core", "app", "extraction", "infra"},
}
EXTERNAL_FORBIDDEN_IN_CORE = {"openai", "httpx", "requests"}


def _imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def _package_files(package: str) -> list[Path]:
    return sorted((SRC / package).rglob("*.py"))


@pytest.mark.parametrize("package", sorted(ALLOWED))
def test_package_only_imports_allowed_layers(package):
    allowed = ALLOWED[package] | {package}
    own_packages = set(ALLOWED)
    for path in _package_files(package):
        for name in _imports(path):
            parts = name.split(".")
            if parts[0] == "est01" and len(parts) > 1 and parts[1] in own_packages:
                assert parts[1] in allowed, f"{path.name} importa est01.{parts[1]}"


def test_core_does_not_use_network_libraries_or_files():
    for path in _package_files("core"):
        imported = {name.split(".")[0] for name in _imports(path)}
        assert not imported & EXTERNAL_FORBIDDEN_IN_CORE, path.name
        assert "est01.infra" not in "".join(_imports(path)), path.name


def test_only_the_openai_adapter_imports_openai():
    for path in SRC.rglob("*.py"):
        uses_openai = any(name.split(".")[0] == "openai" for name in _imports(path))
        assert uses_openai == (path.name == "openai_extractor.py"), path.name
