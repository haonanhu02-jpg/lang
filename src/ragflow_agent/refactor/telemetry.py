"""Content-minimized migration routing and shadow comparison telemetry."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Protocol, runtime_checkable

from ragflow_agent.refactor.routing import ImplementationRoute


@dataclass(frozen=True, slots=True)
class ShadowComparison:
    """No-content difference report correlated to one primary request."""

    module: str
    tenant_id: str
    knowledge_base_ids: tuple[str, ...]
    correlation_id: str
    equivalent: bool
    primary_digest: str
    shadow_digest: str | None
    differences: tuple[str, ...] = ()
    shadow_error: str | None = None


@runtime_checkable
class MigrationTelemetryPort(Protocol):
    """Record migration control-plane events without becoming a business trace source."""

    async def record_route(self, route: ImplementationRoute) -> None: ...

    async def record_shadow(self, comparison: ShadowComparison) -> None: ...


class LoggingMigrationTelemetry:
    """Structured logging adapter; failures never alter the primary business result."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger("ragflow_agent.refactor")

    async def record_route(self, route: ImplementationRoute) -> None:
        self._logger.info("implementation_route", extra={"migration": asdict(route)})

    async def record_shadow(self, comparison: ShadowComparison) -> None:
        self._logger.info("shadow_comparison", extra={"migration": asdict(comparison)})
