"""Fail when domain or port modules import frameworks or concrete adapters."""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

PROJECT_PACKAGE = "ragflow_agent"
FRAMEWORK_ROOTS = frozenset(
    {
        "alembic",
        "arq",
        "boto3",
        "elasticsearch",
        "fastapi",
        "langchain",
        "langchain_core",
        "langgraph",
        "opentelemetry",
        "psycopg",
        "redis",
        "sqlalchemy",
        "uvicorn",
    }
)
CONCRETE_PROJECT_SEGMENTS = frozenset(
    {
        "api",
        "bootstrap",
        "infrastructure",
        "refactor",
        "runtime",
        "worker",
    }
)
ALLOWED_PORT_FRAMEWORK_IMPORTS = frozenset(
    {
        ("agent/ports/checkpoint.py", "langchain_core.runnables"),
        ("agent/ports/checkpoint.py", "langgraph.checkpoint.base"),
    }
)


@dataclass(frozen=True, slots=True)
class Violation:
    path: Path
    line: int
    imported: str
    reason: str


def _protected(path: Path) -> bool:
    parts = path.parts
    return "domain" in parts or "ports" in parts or path.stem in {"domain", "ports"}


def _allowed_port_framework_import(path: Path, imported: str) -> bool:
    normalized = path.as_posix()
    return (normalized, imported) in ALLOWED_PORT_FRAMEWORK_IMPORTS


def _imports(path: Path) -> tuple[tuple[int, str], ...]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imports.append((node.lineno, node.module))
    return tuple(imports)


def find_violations(source_root: Path) -> tuple[Violation, ...]:
    """Return stable, sorted dependency-direction violations."""

    violations: list[Violation] = []
    for path in sorted(source_root.rglob("*.py")):
        relative = path.relative_to(source_root)
        if not _protected(relative):
            continue
        for line, imported in _imports(path):
            root = imported.split(".", maxsplit=1)[0]
            if root in FRAMEWORK_ROOTS:
                if _allowed_port_framework_import(relative, imported):
                    continue
                violations.append(Violation(relative, line, imported, "framework import"))
                continue
            segments = imported.split(".")
            if root == PROJECT_PACKAGE and any(
                segment in CONCRETE_PROJECT_SEGMENTS for segment in segments[1:]
            ):
                violations.append(
                    Violation(relative, line, imported, "concrete project import")
                )
    return tuple(violations)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    violations = find_violations(root / "src" / PROJECT_PACKAGE)
    if violations:
        for violation in violations:
            print(
                f"{violation.path}:{violation.line}: {violation.reason}: {violation.imported}",
                file=sys.stderr,
            )
        return 1
    print(
        "Architecture dependency check passed: domain is framework-free and "
        "port exceptions match the R1 baseline"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
