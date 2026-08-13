from pathlib import Path

from scripts.check_architecture_dependencies import find_violations


def test_domain_and_ports_do_not_depend_on_frameworks_or_adapters() -> None:
    source = Path(__file__).resolve().parents[3] / "src" / "ragflow_agent"
    assert find_violations(source) == ()


def test_single_file_domain_module_is_protected(tmp_path: Path) -> None:
    domain = tmp_path / "knowledge" / "advanced" / "domain.py"
    domain.parent.mkdir(parents=True)
    domain.write_text("import sqlalchemy\n", encoding="utf-8")
    violations = find_violations(tmp_path)
    assert len(violations) == 1
    assert violations[0].path.as_posix() == "knowledge/advanced/domain.py"
    assert violations[0].imported == "sqlalchemy"
