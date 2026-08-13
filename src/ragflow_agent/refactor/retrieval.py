"""R1 routed adapter for the existing AuthorizedRetrieval seam."""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Protocol, runtime_checkable

from ragflow_agent.knowledge.domain.authorization import AuthorizationContext
from ragflow_agent.knowledge.domain.errors import KnowledgeAuthorizationError
from ragflow_agent.knowledge.domain.retrieval import RetrievalQuery, RetrievalResult
from ragflow_agent.knowledge.ports.search import RetrieverPort
from ragflow_agent.refactor.interfaces import DeepModule
from ragflow_agent.refactor.routing import (
    ImplementationRoute,
    ImplementationRouter,
    ImplementationRoutingError,
    ImplementationTarget,
)
from ragflow_agent.refactor.telemetry import MigrationTelemetryPort, ShadowComparison


class CandidateImplementationUnavailable(ImplementationRoutingError):
    """A candidate route was enabled before its implementation was installed."""


@runtime_checkable
class ShadowSafeRetrieverPort(RetrieverPort, Protocol):
    """Candidate read adapter that never persists authoritative business trace or state."""

    shadow_safe: bool


class RoutedAuthorizedRetrieval:
    """Keep legacy retrieval primary while enabling reversible R1 read routing."""

    def __init__(
        self,
        *,
        router: ImplementationRouter,
        legacy: RetrieverPort,
        telemetry: MigrationTelemetryPort,
        candidate: RetrieverPort | None = None,
        candidate_shadow: ShadowSafeRetrieverPort | None = None,
        shadow_timeout_seconds: float = 2.0,
    ) -> None:
        if candidate_shadow is not None and not candidate_shadow.shadow_safe:
            raise ValueError("candidate shadow retriever must prohibit authoritative writes")
        if shadow_timeout_seconds <= 0:
            raise ValueError("shadow timeout must be positive")
        self._router = router
        self._legacy = legacy
        self._candidate = candidate
        self._candidate_shadow = candidate_shadow
        self._telemetry = telemetry
        self._shadow_timeout_seconds = shadow_timeout_seconds

    async def retrieve(
        self,
        context: AuthorizationContext,
        query: RetrievalQuery,
    ) -> RetrievalResult:
        if query.tenant_id != context.tenant_id:
            raise KnowledgeAuthorizationError(
                reason_code="tenant_mismatch",
                trace_id=context.request_id,
            )
        route = self._router.read_route(
            module=DeepModule.AUTHORIZED_RETRIEVAL,
            context=context,
            knowledge_base_ids=query.knowledge_base_ids,
            correlation_id=query.trace_id,
        )
        await self._record_route(route)
        primary = self._implementation(route.primary)
        result = await primary.retrieve(context, query)
        if route.shadow is not None:
            await self._run_shadow(route, context, query, result)
        return result

    def _implementation(self, target: ImplementationTarget) -> RetrieverPort:
        if target is ImplementationTarget.LEGACY:
            return self._legacy
        if self._candidate is None:
            raise CandidateImplementationUnavailable(
                "candidate AuthorizedRetrieval implementation is not installed"
            )
        return self._candidate

    async def _run_shadow(
        self,
        route: ImplementationRoute,
        context: AuthorizationContext,
        query: RetrievalQuery,
        primary: RetrievalResult,
    ) -> None:
        if self._candidate_shadow is None:
            await self._record_shadow(
                ShadowComparison(
                    module=route.module.value,
                    tenant_id=route.tenant_id,
                    knowledge_base_ids=route.knowledge_base_ids,
                    correlation_id=route.correlation_id,
                    equivalent=False,
                    primary_digest=_retrieval_digest(primary),
                    shadow_digest=None,
                    differences=("candidate_shadow_unavailable",),
                    shadow_error="CandidateImplementationUnavailable",
                )
            )
            return
        try:
            async with asyncio.timeout(self._shadow_timeout_seconds):
                shadow = await self._candidate_shadow.retrieve(context, query)
        except Exception as error:  # shadow failures must never replace the primary result
            await self._record_shadow(
                ShadowComparison(
                    module=route.module.value,
                    tenant_id=route.tenant_id,
                    knowledge_base_ids=route.knowledge_base_ids,
                    correlation_id=route.correlation_id,
                    equivalent=False,
                    primary_digest=_retrieval_digest(primary),
                    shadow_digest=None,
                    differences=("shadow_execution_failed",),
                    shadow_error=type(error).__name__,
                )
            )
            return
        differences = _retrieval_differences(primary, shadow)
        await self._record_shadow(
            ShadowComparison(
                module=route.module.value,
                tenant_id=route.tenant_id,
                knowledge_base_ids=route.knowledge_base_ids,
                correlation_id=route.correlation_id,
                equivalent=not differences,
                primary_digest=_retrieval_digest(primary),
                shadow_digest=_retrieval_digest(shadow),
                differences=differences,
            )
        )

    async def _record_route(self, route: ImplementationRoute) -> None:
        try:
            await self._telemetry.record_route(route)
        except Exception:
            return

    async def _record_shadow(self, comparison: ShadowComparison) -> None:
        try:
            await self._telemetry.record_shadow(comparison)
        except Exception:
            return


def _retrieval_summary(result: RetrievalResult) -> dict[str, object]:
    return {
        "tenant_id": result.query.tenant_id,
        "knowledge_base_ids": result.query.knowledge_base_ids,
        "trace_id": result.trace.trace_id,
        "status": result.trace.status.value,
        "empty_reason": result.empty_reason.value if result.empty_reason is not None else None,
        "candidates": [
            {
                "knowledge_base_id": candidate.knowledge_base_id,
                "document_id": candidate.document_id,
                "document_version_id": candidate.document_version_id,
                "chunk_id": candidate.chunk_id,
                "final_rank": candidate.score.final_rank,
                "citation": {
                    "document_version_id": candidate.citation.document_version_id,
                    "chunk_id": candidate.citation.chunk_id,
                    "page_number": candidate.citation.page_number,
                    "time_start_seconds": candidate.citation.time_start_seconds,
                    "time_end_seconds": candidate.citation.time_end_seconds,
                },
            }
            for candidate in result.candidates
        ],
    }


def _retrieval_digest(result: RetrievalResult) -> str:
    payload = json.dumps(
        _retrieval_summary(result),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _retrieval_differences(
    primary: RetrievalResult,
    shadow: RetrievalResult,
) -> tuple[str, ...]:
    primary_summary = _retrieval_summary(primary)
    shadow_summary = _retrieval_summary(shadow)
    differences = tuple(
        key
        for key in ("tenant_id", "knowledge_base_ids", "status", "empty_reason", "candidates")
        if primary_summary[key] != shadow_summary[key]
    )
    return differences
