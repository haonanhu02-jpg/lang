"""Validate and capture the framework-refactor R0 parity baseline."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from alembic.config import Config
from alembic.script import ScriptDirectory

EXPECTED_CAPABILITY_IDS = tuple(f"CAP-{index:02d}" for index in range(1, 44))
EXPECTED_EXPERIMENTAL_OFF = {
    "CAP-05",
    "CAP-06",
    "CAP-33",
    "CAP-34",
    "CAP-35",
    "CAP-43",
}
EXPECTED_MIXED = {"CAP-07"}
EXPECTED_DEFERRED = {"CAP-32"}

ALLOWED_CURRENT_STATUSES = {"implemented", "experimental_off", "mixed", "deferred"}
ALLOWED_PRESERVATION_MODES = {
    "behavior_parity",
    "experimental_off_parity",
    "mixed_parity",
    "deferred_parity",
}
ALLOWED_MIGRATION_STATUSES = {
    "baseline_frozen",
    "shadow_verified",
    "canary",
    "cut_over",
    "retired",
}
ALLOWED_STAGES = {f"R{index}" for index in range(0, 11)}
ALLOWED_GRAPHS = {
    "none",
    "all",
    "IngestionGraph",
    "FixedRagGraph",
    "AgentGraph",
    "AdvancedBuildGraph",
}

EVIDENCE_PATHS = {
    "DOC": (
        "src/ragflow_agent/knowledge/infrastructure/parsers",
        "src/ragflow_agent/knowledge/infrastructure/chunking",
        "tests/contract/parsers",
        "tests/contract/parsing",
        "tests/unit/chunking",
        "tests/golden",
        "tests/e2e/parsing",
    ),
    "MODEL": (
        "src/ragflow_agent/knowledge/infrastructure/models",
        "src/ragflow_agent/agent/infrastructure/langchain",
        "tests/contract/embedding",
        "tests/unit/retrieval/test_provider_adapters.py",
        "tests/unit/agentic_rag/test_budgets.py",
    ),
    "INGEST": (
        "src/ragflow_agent/knowledge/application/ingestion.py",
        "src/ragflow_agent/worker",
        "tests/integration/worker",
        "tests/fault/worker",
        "tests/e2e/minimum_rag",
    ),
    "RETR": (
        "src/ragflow_agent/knowledge/application/query",
        "src/ragflow_agent/knowledge/infrastructure/search",
        "tests/unit/retrieval",
        "tests/integration/search",
        "tests/evaluation/retrieval",
        "tests/e2e/retrieval",
    ),
    "LIFE": (
        "src/ragflow_agent/knowledge/application/lifecycle",
        "tests/integration/lifecycle",
        "tests/fault/lifecycle",
        "tests/e2e/lifecycle",
    ),
    "RAG": (
        "src/ragflow_agent/knowledge/application/fixed_rag.py",
        "src/ragflow_agent/agent/tools/knowledge_base.py",
        "tests/unit/rag",
        "tests/e2e/minimum_rag",
        "tests/contract/agentic_rag",
    ),
    "AGENT": (
        "src/ragflow_agent/agent/graphs",
        "src/ragflow_agent/agent/application",
        "src/ragflow_agent/agent/tools",
        "tests/unit/agent",
        "tests/unit/agentic_rag",
        "tests/integration/agent",
        "tests/integration/agentic_rag",
        "tests/e2e/agentic_rag",
    ),
    "ADV": (
        "src/ragflow_agent/knowledge/advanced",
        "tests/contract/advanced",
        "tests/integration/advanced",
        "tests/golden/advanced",
        "tests/evaluation/advanced",
    ),
    "PLATFORM": (
        "src/ragflow_agent/api",
        "src/ragflow_agent/bootstrap",
        "src/ragflow_agent/operations",
        "src/ragflow_agent/observability",
        "deploy",
        "tests/integration/api",
        "tests/fault/production",
        "tests/e2e/test_production_release.py",
    ),
    "EVAL": (
        "src/ragflow_agent/evaluation",
        "datasets/phase09/v1/manifest.json",
        "datasets/phase10/v1/manifest.json",
        "tests/unit/evaluation",
        "tests/evaluation",
        "reports/phase09/advanced-evaluation.json",
        "reports/phase10/evaluation.json",
    ),
    "SECURITY": (
        "src/ragflow_agent/api/security.py",
        "src/ragflow_agent/knowledge/application/permission_service.py",
        "src/ragflow_agent/agent/application/tool_policy.py",
        "tests/unit/security",
        "tests/contract/knowledge/test_tenant_isolation.py",
    ),
}

CONTRACT_FILES = (
    "docs/02-ragflow-capability-matrix.md",
    "docs/08-domain-model-and-contracts.md",
    "docs/09-document-lifecycle.md",
    "docs/10-agentic-rag.md",
    "datasets/phase09/v1/manifest.json",
    "datasets/phase10/v1/manifest.json",
    "reports/phase09/advanced-evaluation.json",
    "reports/phase10/evaluation.json",
    "reports/phase10/release-report.json",
    "pyproject.toml",
    "uv.lock",
)

REQUIRED_R0_FILES = (
    ".gitattributes",
    "docs/refactor/README.md",
    "docs/refactor/roadmap.md",
    "docs/refactor/capability-parity.md",
    "docs/refactor/contract-baseline.md",
    "docs/refactor/phases/r0-capability-baseline.md",
    "reports/refactor-r0/baseline.json",
    "reports/refactor-r0/openapi.json",
    "tests/unit/refactor/test_r0_baseline.py",
)

_CAPABILITY_ROW = re.compile(r"^\|\s*(CAP-\d{2})\s*\|")


class BaselineError(ValueError):
    """Raised when the R0 parity register is incomplete or inconsistent."""


@dataclass(frozen=True, slots=True)
class CapabilityRecord:
    capability_id: str
    name: str
    current_status: str
    preservation_mode: str
    current_interface: str
    stages: tuple[str, ...]
    target_modules: tuple[str, ...]
    target_graphs: tuple[str, ...]
    evidence_groups: tuple[str, ...]
    migration_status: str


def _split_values(value: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in value.split(",") if part.strip())


def _markdown_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def read_capability_names(path: Path) -> dict[str, str]:
    records: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not _CAPABILITY_ROW.match(line):
            continue
        cells = _markdown_cells(line)
        if len(cells) < 2:
            raise BaselineError(f"invalid capability row in {path}: {line}")
        capability_id, name = cells[0], cells[1]
        if capability_id in records:
            raise BaselineError(f"duplicate capability: {capability_id}")
        records[capability_id] = name
    return records


def read_parity_records(path: Path) -> tuple[CapabilityRecord, ...]:
    records: list[CapabilityRecord] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not _CAPABILITY_ROW.match(line):
            continue
        cells = _markdown_cells(line)
        if len(cells) != 10:
            raise BaselineError(
                f"parity row must contain 10 columns, got {len(cells)}: {line}"
            )
        records.append(
            CapabilityRecord(
                capability_id=cells[0],
                name=cells[1],
                current_status=cells[2],
                preservation_mode=cells[3],
                current_interface=cells[4],
                stages=_split_values(cells[5]),
                target_modules=_split_values(cells[6]),
                target_graphs=_split_values(cells[7]),
                evidence_groups=_split_values(cells[8]),
                migration_status=cells[9],
            )
        )
    return tuple(records)


def validate_parity_register(root: Path) -> tuple[CapabilityRecord, ...]:
    missing_r0_files = [path for path in REQUIRED_R0_FILES if not (root / path).is_file()]
    if missing_r0_files:
        raise BaselineError(f"missing R0 baseline files: {missing_r0_files}")
    attributes = (root / ".gitattributes").read_text(encoding="utf-8")
    if "datasets/**/*.jsonl text eol=lf" not in attributes:
        raise BaselineError("dataset JSONL line endings are not frozen to LF")

    matrix = read_capability_names(root / "docs/02-ragflow-capability-matrix.md")
    records = read_parity_records(root / "docs/refactor/capability-parity.md")
    identifiers = tuple(record.capability_id for record in records)
    if identifiers != EXPECTED_CAPABILITY_IDS:
        raise BaselineError(
            f"expected CAP-01..CAP-43 in order, observed {list(identifiers)}"
        )
    if tuple(matrix) != EXPECTED_CAPABILITY_IDS:
        raise BaselineError("source capability matrix is not the exact CAP-01..CAP-43 sequence")

    observed_experimental: set[str] = set()
    observed_mixed: set[str] = set()
    observed_deferred: set[str] = set()
    for record in records:
        if record.name != matrix[record.capability_id]:
            raise BaselineError(
                f"capability name drift for {record.capability_id}: "
                f"{record.name!r} != {matrix[record.capability_id]!r}"
            )
        if record.current_status not in ALLOWED_CURRENT_STATUSES:
            raise BaselineError(f"invalid current status for {record.capability_id}")
        if record.preservation_mode not in ALLOWED_PRESERVATION_MODES:
            raise BaselineError(f"invalid preservation mode for {record.capability_id}")
        if record.migration_status not in ALLOWED_MIGRATION_STATUSES:
            raise BaselineError(f"invalid migration status for {record.capability_id}")
        if not record.current_interface or not record.target_modules:
            raise BaselineError(f"missing Interface or target Module for {record.capability_id}")
        if not record.stages or not set(record.stages).issubset(ALLOWED_STAGES):
            raise BaselineError(f"invalid target stage for {record.capability_id}")
        if not record.target_graphs or not set(record.target_graphs).issubset(ALLOWED_GRAPHS):
            raise BaselineError(f"invalid target Graph for {record.capability_id}")
        if not record.evidence_groups or not set(record.evidence_groups).issubset(EVIDENCE_PATHS):
            raise BaselineError(f"invalid evidence group for {record.capability_id}")
        if record.current_status == "experimental_off":
            observed_experimental.add(record.capability_id)
        elif record.current_status == "mixed":
            observed_mixed.add(record.capability_id)
        elif record.current_status == "deferred":
            observed_deferred.add(record.capability_id)

    if observed_experimental != EXPECTED_EXPERIMENTAL_OFF:
        raise BaselineError("experimental/off capability set drifted")
    if observed_mixed != EXPECTED_MIXED:
        raise BaselineError("mixed capability set drifted")
    if observed_deferred != EXPECTED_DEFERRED:
        raise BaselineError("deferred capability set drifted")

    for group, paths in EVIDENCE_PATHS.items():
        missing = [path for path in paths if not (root / path).exists()]
        if missing:
            raise BaselineError(f"evidence group {group} has missing paths: {missing}")
    return records


def normalized_json_hash(value: object) -> str:
    serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def build_openapi_snapshot() -> dict[str, Any]:
    from ragflow_agent.api import create_app
    from ragflow_agent.bootstrap.api import _check_settings
    from ragflow_agent.knowledge.runtime import build_minimum_rag_runtime

    settings = _check_settings()
    app = create_app(
        settings,
        minimum_rag_runtime=build_minimum_rag_runtime(settings),
        enable_agentic_runtime=True,
    )
    return dict(app.openapi())


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _dataset_snapshot(root: Path, relative_manifest: str) -> dict[str, object]:
    manifest_path = root / relative_manifest
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files: dict[str, str] = {}
    for item in manifest["files"]:
        observed_hash = _sha256(manifest_path.parent / item["path"])
        if observed_hash != item["sha256"]:
            raise BaselineError(
                f"dataset hash mismatch for {relative_manifest}:{item['path']}"
            )
        files[item["path"]] = observed_hash
    return {
        "manifest": relative_manifest,
        "manifest_sha256": _sha256(manifest_path),
        "dataset_version": manifest["dataset_version"],
        "declared_files": files,
    }


def _test_inventory(root: Path) -> dict[str, object]:
    test_files = sorted((root / "tests").rglob("test_*.py"))
    suites: Counter[str] = Counter()
    for path in test_files:
        relative = path.relative_to(root / "tests")
        suites[relative.parts[0]] += 1
    return {"test_file_count": len(test_files), "suite_file_counts": dict(sorted(suites.items()))}


def build_baseline_report(
    root: Path, *, openapi: dict[str, Any] | None = None
) -> dict[str, object]:
    records = validate_parity_register(root)
    openapi_snapshot = build_openapi_snapshot() if openapi is None else openapi
    alembic_config = Config(str(root / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(root / "migrations"))
    migration_heads = sorted(ScriptDirectory.from_config(alembic_config).get_heads())
    status_counts = Counter(record.current_status for record in records)
    package_names = (
        "langchain",
        "langchain-core",
        "langchain-openai",
        "langgraph",
        "langgraph-checkpoint-postgres",
    )
    return {
        "schema_version": 1,
        "baseline_id": "framework-refactor-r0",
        "source": {
            "commit": _git(root, "rev-parse", "HEAD"),
            "branch": _git(root, "branch", "--show-current"),
        },
        "capabilities": {
            "count": len(records),
            "first": records[0].capability_id,
            "last": records[-1].capability_id,
            "status_counts": dict(sorted(status_counts.items())),
        },
        "contracts": {
            "openapi_sha256": normalized_json_hash(openapi_snapshot),
            "openapi_path_count": len(openapi_snapshot["paths"]),
            "file_sha256": {path: _sha256(root / path) for path in CONTRACT_FILES},
        },
        "data": {
            "alembic_heads": migration_heads,
            "datasets": [
                _dataset_snapshot(root, "datasets/phase09/v1/manifest.json"),
                _dataset_snapshot(root, "datasets/phase10/v1/manifest.json"),
            ],
        },
        "runtime": {
            "python": sys.version.split()[0],
            "packages": {name: importlib.metadata.version(name) for name in package_names},
        },
        "tests": _test_inventory(root),
        "historical_machine_evidence": {
            "phase09": json.loads(
                (root / "reports/phase09/advanced-evaluation.json").read_text(encoding="utf-8")
            ),
            "phase10_evaluation": json.loads(
                (root / "reports/phase10/evaluation.json").read_text(encoding="utf-8")
            ),
            "phase10_release": json.loads(
                (root / "reports/phase10/release-report.json").read_text(encoding="utf-8")
            ),
        },
        "preserved_limitations": [
            "CAP-32 multi-agent remains deferred",
            "advanced capabilities remain experimental/off/no-go",
            "real DeepSeek/BGE-M3/BGE-Reranker/Vision/ASR quality is unverified",
            (
                "enterprise IdP, complex RBAC, representative business quality, "
                "and monthly SLO are not proven"
            ),
        ],
    }


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--openapi-output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        openapi = build_openapi_snapshot()
        report = build_baseline_report(root, openapi=openapi)
    except (BaselineError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(f"R0 baseline check failed: {error}", file=sys.stderr)
        return 1
    if args.output is not None:
        _write_json(args.output, report)
    if args.openapi_output is not None:
        _write_json(args.openapi_output, openapi)
    if args.output is None and args.openapi_output is None:
        capabilities = cast(dict[str, object], report["capabilities"])
        contracts = cast(dict[str, object], report["contracts"])
        print(
            "R0 snapshot: "
            f"{capabilities['count']} capabilities, "
            f"{contracts['openapi_path_count']} OpenAPI paths, "
            f"OpenAPI sha256={contracts['openapi_sha256']}"
        )
    print("R0 baseline check passed: CAP-01..CAP-43 and evidence paths are complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
