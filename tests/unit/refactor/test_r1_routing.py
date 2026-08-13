from dataclasses import dataclass, field

import pytest
from pydantic import SecretStr

from ragflow_agent.config import AppSettings, DatabaseSettings, RefactorSettings
from ragflow_agent.config.settings import RefactorRouteRuleSettings
from ragflow_agent.knowledge.domain.authorization import AuthorizationContext
from ragflow_agent.refactor.interfaces import DeepModule
from ragflow_agent.refactor.routing import (
    ImplementationRouter,
    ImplementationTarget,
    MigrationMode,
    MixedScopeRoutingError,
    RouteRule,
)


def _context(tenant_id: str = "tenant-a") -> AuthorizationContext:
    return AuthorizationContext(
        tenant_id=tenant_id,
        actor_id="actor-1",
        request_id="request-1",
    )


def test_default_route_preserves_legacy_implementation() -> None:
    route = ImplementationRouter().read_route(
        module=DeepModule.AUTHORIZED_RETRIEVAL,
        context=_context(),
        knowledge_base_ids=("kb-1",),
        correlation_id="trace-1",
    )
    assert route.mode is MigrationMode.LEGACY
    assert route.primary is ImplementationTarget.LEGACY
    assert route.shadow is None


def test_knowledge_base_rule_is_more_specific_than_tenant_rule() -> None:
    router = ImplementationRouter(
        rules=(
            RouteRule(tenant_id="tenant-a", mode=MigrationMode.SHADOW),
            RouteRule(
                tenant_id="tenant-a",
                knowledge_base_id="kb-1",
                mode=MigrationMode.CANARY,
            ),
        )
    )
    route = router.read_route(
        module=DeepModule.AUTHORIZED_RETRIEVAL,
        context=_context(),
        knowledge_base_ids=("kb-1",),
        correlation_id="trace-1",
    )
    assert route.primary is ImplementationTarget.CANDIDATE


def test_multi_knowledge_base_read_fails_closed_for_mixed_routes() -> None:
    router = ImplementationRouter(
        rules=(
            RouteRule(
                tenant_id="tenant-a",
                knowledge_base_id="kb-2",
                mode=MigrationMode.SHADOW,
            ),
        )
    )
    with pytest.raises(MixedScopeRoutingError):
        router.read_route(
            module=DeepModule.AUTHORIZED_RETRIEVAL,
            context=_context(),
            knowledge_base_ids=("kb-1", "kb-2"),
            correlation_id="trace-1",
        )


@dataclass
class Writer:
    writes: list[str] = field(default_factory=list)

    def write(self, target: ImplementationTarget) -> None:
        self.writes.append(target.value)


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        (MigrationMode.LEGACY, ImplementationTarget.LEGACY),
        (MigrationMode.SHADOW, ImplementationTarget.LEGACY),
        (MigrationMode.CANARY, ImplementationTarget.LEGACY),
        (MigrationMode.CUTOVER, ImplementationTarget.CANDIDATE),
    ],
)
def test_write_route_always_selects_exactly_one_writer(
    mode: MigrationMode,
    expected: ImplementationTarget,
) -> None:
    route = ImplementationRouter(default_mode=mode).write_route(
        module=DeepModule.LIFECYCLE_COORDINATOR,
        context=_context(),
        knowledge_base_id="kb-1",
        correlation_id="operation-1",
    )
    assert route.primary is expected
    assert route.shadow is None
    assert route.write is True


def test_cross_tenant_rule_cannot_affect_trusted_context() -> None:
    router = ImplementationRouter(
        rules=(
            RouteRule(
                tenant_id="tenant-b",
                knowledge_base_id="kb-1",
                mode=MigrationMode.CUTOVER,
            ),
        )
    )
    route = router.read_route(
        module=DeepModule.AUTHORIZED_RETRIEVAL,
        context=_context("tenant-a"),
        knowledge_base_ids=("kb-1",),
        correlation_id="trace-1",
    )
    assert route.primary is ImplementationTarget.LEGACY


def test_route_rules_are_available_from_typed_environment_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RAGFLOW_AGENT_REFACTOR__DEFAULT_MODE", "legacy")
    monkeypatch.setenv(
        "RAGFLOW_AGENT_REFACTOR__ROUTES",
        '[{"tenant_id":"tenant-a","knowledge_base_id":"kb-1","mode":"shadow"}]',
    )
    settings = AppSettings(
        database=DatabaseSettings(url=SecretStr("postgresql+psycopg://test:test@db/test"))
    )
    assert settings.refactor.routes == (
        RefactorRouteRuleSettings(
            tenant_id="tenant-a",
            knowledge_base_id="kb-1",
            mode="shadow",
        ),
    )


def test_refactor_configuration_defaults_to_legacy_without_routes() -> None:
    settings = RefactorSettings()
    assert settings.default_mode == "legacy"
    assert settings.routes == ()
