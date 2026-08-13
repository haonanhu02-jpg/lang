from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest

from ragflow_agent.knowledge.domain.authorization import AuthorizationContext
from ragflow_agent.knowledge.domain.errors import KnowledgeAuthorizationError
from ragflow_agent.knowledge.domain.retrieval import (
    Citation,
    RetrievalCandidate,
    RetrievalQuery,
    RetrievalResult,
    RetrievalTrace,
    RetrievalTraceStatus,
    ScoreBreakdown,
)
from ragflow_agent.refactor.retrieval import (
    CandidateImplementationUnavailable,
    RoutedAuthorizedRetrieval,
)
from ragflow_agent.refactor.routing import ImplementationRouter, MigrationMode
from ragflow_agent.refactor.telemetry import ShadowComparison


def _context(tenant_id: str = "tenant-a") -> AuthorizationContext:
    return AuthorizationContext(
        tenant_id=tenant_id,
        actor_id="actor-1",
        request_id="request-1",
    )


def _query(tenant_id: str = "tenant-a") -> RetrievalQuery:
    return RetrievalQuery(
        tenant_id=tenant_id,
        text="question",
        knowledge_base_ids=("kb-1",),
        trace_id="trace-1",
    )


def _result(query: RetrievalQuery, *, chunk_id: str = "chunk-1") -> RetrievalResult:
    citation = Citation(
        tenant_id=query.tenant_id,
        knowledge_base_id="kb-1",
        document_id="doc-1",
        document_version_id="version-1",
        chunk_id=chunk_id,
        quote="authorized evidence",
    )
    candidate = RetrievalCandidate(
        tenant_id=query.tenant_id,
        knowledge_base_id="kb-1",
        document_id="doc-1",
        document_version_id="version-1",
        chunk_id=chunk_id,
        content="authorized evidence",
        score=ScoreBreakdown(final_score=1.0, final_rank=1),
        citation=citation,
    )
    return RetrievalResult(
        query=query,
        candidates=(candidate,),
        trace=RetrievalTrace(
            trace_id=query.trace_id,
            tenant_id=query.tenant_id,
            authorization_applied=True,
            events=(),
            status=RetrievalTraceStatus.SUCCESS,
            started_at=datetime.now(UTC),
        ),
    )


@dataclass
class FakeRetriever:
    result: RetrievalResult
    calls: int = 0

    async def retrieve(
        self,
        context: AuthorizationContext,
        query: RetrievalQuery,
    ) -> RetrievalResult:
        self.calls += 1
        return self.result


@dataclass
class FakeShadowRetriever(FakeRetriever):
    shadow_safe: bool = True


@dataclass
class UnsafeShadowRetriever(FakeRetriever):
    shadow_safe: bool = False


@dataclass
class SlowShadowRetriever(FakeShadowRetriever):
    delay_seconds: float = 1.0

    async def retrieve(
        self,
        context: AuthorizationContext,
        query: RetrievalQuery,
    ) -> RetrievalResult:
        await asyncio.sleep(self.delay_seconds)
        return await super().retrieve(context, query)


@dataclass
class MemoryTelemetry:
    routes: list[object] = field(default_factory=list)
    comparisons: list[ShadowComparison] = field(default_factory=list)

    async def record_route(self, route: object) -> None:
        self.routes.append(route)

    async def record_shadow(self, comparison: ShadowComparison) -> None:
        self.comparisons.append(comparison)


@pytest.mark.asyncio
async def test_default_routed_retrieval_is_behavior_preserving() -> None:
    query = _query()
    expected = _result(query)
    legacy = FakeRetriever(expected)
    telemetry = MemoryTelemetry()
    routed = RoutedAuthorizedRetrieval(
        router=ImplementationRouter(),
        legacy=legacy,
        telemetry=telemetry,
    )
    actual = await routed.retrieve(_context(), query)
    assert actual is expected
    assert legacy.calls == 1
    assert len(telemetry.routes) == 1
    assert telemetry.comparisons == []


@pytest.mark.asyncio
async def test_shadow_result_is_compared_but_never_returned() -> None:
    query = _query()
    primary_result = _result(query)
    legacy = FakeRetriever(primary_result)
    shadow = FakeShadowRetriever(_result(query, chunk_id="chunk-2"))
    telemetry = MemoryTelemetry()
    routed = RoutedAuthorizedRetrieval(
        router=ImplementationRouter(default_mode=MigrationMode.SHADOW),
        legacy=legacy,
        candidate_shadow=shadow,
        telemetry=telemetry,
    )
    actual = await routed.retrieve(_context(), query)
    assert actual is primary_result
    assert legacy.calls == shadow.calls == 1
    assert telemetry.comparisons[0].equivalent is False
    assert telemetry.comparisons[0].differences == ("candidates",)


@pytest.mark.asyncio
async def test_routing_rejects_cross_tenant_query_before_any_implementation() -> None:
    query = _query("tenant-b")
    legacy = FakeRetriever(_result(query))
    routed = RoutedAuthorizedRetrieval(
        router=ImplementationRouter(),
        legacy=legacy,
        telemetry=MemoryTelemetry(),
    )
    with pytest.raises(KnowledgeAuthorizationError):
        await routed.retrieve(_context("tenant-a"), query)
    assert legacy.calls == 0


@pytest.mark.asyncio
async def test_candidate_route_fails_closed_until_candidate_is_installed() -> None:
    query = _query()
    legacy = FakeRetriever(_result(query))
    routed = RoutedAuthorizedRetrieval(
        router=ImplementationRouter(default_mode=MigrationMode.CANARY),
        legacy=legacy,
        telemetry=MemoryTelemetry(),
    )
    with pytest.raises(CandidateImplementationUnavailable):
        await routed.retrieve(_context(), query)
    assert legacy.calls == 0


def test_shadow_adapter_must_explicitly_prohibit_authoritative_writes() -> None:
    query = _query()
    with pytest.raises(ValueError, match="prohibit authoritative writes"):
        RoutedAuthorizedRetrieval(
            router=ImplementationRouter(default_mode=MigrationMode.SHADOW),
            legacy=FakeRetriever(_result(query)),
            candidate_shadow=UnsafeShadowRetriever(_result(query)),
            telemetry=MemoryTelemetry(),
        )


@pytest.mark.asyncio
async def test_shadow_timeout_never_replaces_or_indefinitely_blocks_primary() -> None:
    query = _query()
    primary_result = _result(query)
    telemetry = MemoryTelemetry()
    routed = RoutedAuthorizedRetrieval(
        router=ImplementationRouter(default_mode=MigrationMode.SHADOW),
        legacy=FakeRetriever(primary_result),
        candidate_shadow=SlowShadowRetriever(_result(query)),
        telemetry=telemetry,
        shadow_timeout_seconds=0.001,
    )
    actual = await routed.retrieve(_context(), query)
    assert actual is primary_result
    assert telemetry.comparisons[0].differences == ("shadow_execution_failed",)
    assert telemetry.comparisons[0].shadow_error == "TimeoutError"
