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
    "evaluation": {"core", "app", "extraction", "infra"},  # runner reads the datasets
}
EXTERNAL_FORBIDDEN_IN_CORE = {"openai", "httpx", "requests"}


def _imports(path: Path, src: Path = SRC) -> set[str]:
    """Absolute names imported by a file; relative imports and `from est01 import x` included."""
    package = ["est01", *path.relative_to(src).parent.parts]
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - (node.level - 1)] if node.level else []
            module = ".".join([*base, *([node.module] if node.module else [])])
            names.add(module)
            names |= {f"{module}.{alias.name}" for alias in node.names}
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


def test_no_layer_depends_on_the_command_line():
    for package in ALLOWED:
        for path in _package_files(package):
            assert "est01.cli" not in _imports(path), path.name


def test_config_is_a_leaf_with_no_project_layer_behind_it():
    layers = {f"est01.{name}" for name in ALLOWED} | {"est01.cli"}
    imported = {".".join(name.split(".")[:2]) for name in _imports(SRC / "config.py")}
    assert not imported & layers


def test_the_checker_sees_relative_and_package_level_imports(tmp_path):
    (tmp_path / "core").mkdir()
    module = tmp_path / "core" / "bad.py"
    module.write_text(
        "from ..infra import data\nfrom .. import extraction\nfrom est01 import app\n"
        "from . import sentences\n",
        encoding="utf-8",
    )
    found = _imports(module, src=tmp_path)
    assert {"est01.infra", "est01.infra.data", "est01.extraction", "est01.app"} <= found
    assert "est01.core.sentences" in found


def test_the_menu_does_not_depend_on_the_command_line_that_opens_it():
    assert "est01.cli" not in _imports(SRC / "menu.py")
