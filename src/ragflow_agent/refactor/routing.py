"""Tenant/knowledge-base migration routing with a single-writer invariant."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ragflow_agent.knowledge.domain.authorization import AuthorizationContext
from ragflow_agent.refactor.interfaces import DeepModule


class MigrationMode(StrEnum):
    """Supported migration states for one tenant or knowledge base."""

    LEGACY = "legacy"
    SHADOW = "shadow"
    CANARY = "canary"
    CUTOVER = "cutover"


class ImplementationTarget(StrEnum):
    """One concrete implementation family selected by the router."""

    LEGACY = "legacy"
    CANDIDATE = "candidate"


class ImplementationRoutingError(RuntimeError):
    """Base class for fail-closed migration routing errors."""


class MixedScopeRoutingError(ImplementationRoutingError):
    """A multi-KB read attempted to combine different migration modes."""


@dataclass(frozen=True, slots=True)
class RouteRule:
    """Most-specific rule for one tenant or one knowledge base."""

    tenant_id: str
    mode: MigrationMode
    knowledge_base_id: str | None = None

    def __post_init__(self) -> None:
        tenant_id = self.tenant_id.strip()
        knowledge_base_id = (
            self.knowledge_base_id.strip() if self.knowledge_base_id is not None else None
        )
        if not tenant_id:
            raise ValueError("route rule tenant_id must not be blank")
        if knowledge_base_id == "":
            raise ValueError("route rule knowledge_base_id must not be blank")
        object.__setattr__(self, "tenant_id", tenant_id)
        object.__setattr__(self, "knowledge_base_id", knowledge_base_id)


@dataclass(frozen=True, slots=True)
class ImplementationRoute:
    """One auditable read or write decision; writes never contain a shadow."""

    module: DeepModule
    tenant_id: str
    knowledge_base_ids: tuple[str, ...]
    correlation_id: str
    mode: MigrationMode
    primary: ImplementationTarget
    shadow: ImplementationTarget | None = None
    write: bool = False

    def __post_init__(self) -> None:
        if not self.tenant_id or not self.knowledge_base_ids or not self.correlation_id:
            raise ValueError("implementation route requires tenant, knowledge base and correlation")
        if len(self.knowledge_base_ids) != len(set(self.knowledge_base_ids)):
            raise ValueError("implementation route knowledge bases must be unique")
        if self.write and self.shadow is not None:
            raise ValueError("write routes must select exactly one writer")
        if self.shadow is self.primary:
            raise ValueError("primary and shadow implementations must differ")


class ImplementationRouter:
    """Resolve deterministic, reversible implementation routes from trusted context."""

    def __init__(
        self,
        *,
        default_mode: MigrationMode = MigrationMode.LEGACY,
        rules: tuple[RouteRule, ...] = (),
    ) -> None:
        self._default_mode = default_mode
        self._tenant_rules: dict[str, MigrationMode] = {}
        self._knowledge_base_rules: dict[tuple[str, str], MigrationMode] = {}
        for rule in rules:
            if rule.knowledge_base_id is None:
                if rule.tenant_id in self._tenant_rules:
                    raise ValueError(f"duplicate tenant route rule: {rule.tenant_id}")
                self._tenant_rules[rule.tenant_id] = rule.mode
                continue
            key = (rule.tenant_id, rule.knowledge_base_id)
            if key in self._knowledge_base_rules:
                raise ValueError(f"duplicate knowledge-base route rule: {key}")
            self._knowledge_base_rules[key] = rule.mode

    def read_route(
        self,
        *,
        module: DeepModule,
        context: AuthorizationContext,
        knowledge_base_ids: tuple[str, ...],
        correlation_id: str,
    ) -> ImplementationRoute:
        """Select one user-visible reader and at most one non-authoritative shadow."""

        normalized_ids, mode = self._scope_mode(context, knowledge_base_ids)
        if mode is MigrationMode.LEGACY:
            primary = ImplementationTarget.LEGACY
            shadow = None
        elif mode is MigrationMode.SHADOW:
            primary = ImplementationTarget.LEGACY
            shadow = ImplementationTarget.CANDIDATE
        else:
            primary = ImplementationTarget.CANDIDATE
            shadow = None
        return ImplementationRoute(
            module=module,
            tenant_id=context.tenant_id,
            knowledge_base_ids=normalized_ids,
            correlation_id=correlation_id,
            mode=mode,
            primary=primary,
            shadow=shadow,
        )

    def write_route(
        self,
        *,
        module: DeepModule,
        context: AuthorizationContext,
        knowledge_base_id: str,
        correlation_id: str,
    ) -> ImplementationRoute:
        """Select exactly one writer; shadow and canary modes retain the legacy writer."""

        knowledge_base_ids, mode = self._scope_mode(context, (knowledge_base_id,))
        target = (
            ImplementationTarget.CANDIDATE
            if mode is MigrationMode.CUTOVER
            else ImplementationTarget.LEGACY
        )
        return ImplementationRoute(
            module=module,
            tenant_id=context.tenant_id,
            knowledge_base_ids=knowledge_base_ids,
            correlation_id=correlation_id,
            mode=mode,
            primary=target,
            write=True,
        )

    def _scope_mode(
        self,
        context: AuthorizationContext,
        knowledge_base_ids: tuple[str, ...],
    ) -> tuple[tuple[str, ...], MigrationMode]:
        normalized = tuple(identifier.strip() for identifier in knowledge_base_ids)
        if not normalized or any(not identifier for identifier in normalized):
            raise ValueError("routing requires at least one non-blank knowledge base")
        if len(normalized) != len(set(normalized)):
            raise ValueError("routing knowledge bases must be unique")
        modes = {
            self._knowledge_base_rules.get(
                (context.tenant_id, identifier),
                self._tenant_rules.get(context.tenant_id, self._default_mode),
            )
            for identifier in normalized
        }
        if len(modes) != 1:
            raise MixedScopeRoutingError(
                "multi-knowledge-base request spans different implementation routes"
            )
        return normalized, modes.pop()
