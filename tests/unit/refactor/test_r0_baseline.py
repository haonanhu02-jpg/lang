import hashlib
import json
from pathlib import Path

from scripts.check_refactor_baseline import (
    EXPECTED_CAPABILITY_IDS,
    build_openapi_snapshot,
    normalized_json_hash,
    validate_parity_register,
)


def test_r0_register_covers_every_capability_with_evidence() -> None:
    root = Path.cwd()
    records = validate_parity_register(root)
    assert tuple(record.capability_id for record in records) == EXPECTED_CAPABILITY_IDS
    assert all(record.migration_status == "baseline_frozen" for record in records)


def test_current_openapi_matches_frozen_r0_snapshot() -> None:
    root = Path.cwd()
    report = json.loads(
        (root / "reports/refactor-r0/baseline.json").read_text(encoding="utf-8")
    )
    snapshot = json.loads(
        (root / "reports/refactor-r0/openapi.json").read_text(encoding="utf-8")
    )
    current = build_openapi_snapshot()
    expected_hash = report["contracts"]["openapi_sha256"]
    assert normalized_json_hash(snapshot) == expected_hash
    assert normalized_json_hash(current) == expected_hash


def test_current_contract_files_match_frozen_r0_hashes() -> None:
    root = Path.cwd()
    report = json.loads(
        (root / "reports/refactor-r0/baseline.json").read_text(encoding="utf-8")
    )
    for relative_path, expected_hash in report["contracts"]["file_sha256"].items():
        observed_hash = hashlib.sha256((root / relative_path).read_bytes()).hexdigest()
        assert observed_hash == expected_hash, relative_path
