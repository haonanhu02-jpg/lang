"""R1 freeze of the seven deep-module external interfaces.

The interface is deliberately recorded as more than a Python method signature:
callers and contract tests must also know its invariants, stable error families,
and performance responsibility. Later refactor rounds replace implementations,
not these caller-visible obligations.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class DeepModule(StrEnum):
    """Stable names used by routing, trace correlation, and parity reports."""

    MODEL_RUNTIME = "model_runtime"
    DOCUMENT_COMPILER = "document_compiler"
    AUTHORIZED_RETRIEVAL = "authorized_retrieval"
    EVIDENCE_AWARE_RAG_CHAIN = "evidence_aware_rag_chain"
    LIFECYCLE_COORDINATOR = "lifecycle_coordinator"
    GOVERNED_AGENT_RUNTIME = "governed_agent_runtime"
    ADVANCED_KNOWLEDGE_BUILDER = "advanced_knowledge_builder"


@dataclass(frozen=True, slots=True)
class DeepModuleInterface:
    """Complete caller-facing contract for one deep module seam."""

    module: DeepModule
    operations: tuple[str, ...]
    invariants: tuple[str, ...]
    error_families: tuple[str, ...]
    performance_responsibility: str

    def __post_init__(self) -> None:
        fields = (
            self.operations,
            self.invariants,
            self.error_families,
            (self.performance_responsibility,),
        )
        if any(not values or any(not value.strip() for value in values) for values in fields):
            raise ValueError(
                f"deep module interface {self.module} contains an empty contract field"
            )
        if len(self.operations) != len(set(self.operations)):
            raise ValueError(f"deep module interface {self.module} has duplicate operations")


DEEP_MODULE_INTERFACES: tuple[DeepModuleInterface, ...] = (
    DeepModuleInterface(
        module=DeepModule.MODEL_RUNTIME,
        operations=("chat", "embed", "rerank", "vision", "structured_output"),
        invariants=(
            "provider selection, model version, usage, cost and trace are server owned",
            "provider SDK types never cross the interface",
            "embedding dimensions and normalization are explicit",
        ),
        error_families=("model_configuration", "model_timeout", "model_provider", "model_output"),
        performance_responsibility="Enforce timeout, retry, rate and token budgets per invocation.",
    ),
    DeepModuleInterface(
        module=DeepModule.DOCUMENT_COMPILER,
        operations=("compile",),
        invariants=(
            "one immutable document version produces one versioned chunk manifest",
            "stable source identity, parser/chunker versions and warnings are retained",
            "compilation never activates an index or document version",
        ),
        error_families=("unsupported_media", "unsafe_document", "parse", "ocr", "chunk"),
        performance_responsibility=(
            "Bound source size, parser/OCR time, memory and output cardinality."
        ),
    ),
    DeepModuleInterface(
        module=DeepModule.AUTHORIZED_RETRIEVAL,
        operations=("retrieve",),
        invariants=(
            "trusted tenant scope and authorization filters are applied before recall",
            "only active document versions may be returned",
            "citation identity and retrieval trace remain version bound",
        ),
        error_families=("authorization", "invalid_query", "retrieval_dependency", "trace"),
        performance_responsibility=(
            "Own bounded query variants, candidate windows, fallbacks and latency."
        ),
    ),
    DeepModuleInterface(
        module=DeepModule.EVIDENCE_AWARE_RAG_CHAIN,
        operations=("answer",),
        invariants=(
            "answers consume authorized RetrievalResult rather than search hits",
            "no-evidence behavior and citation validation are deterministic",
            "prompt/model versions and usage are returned without exposing provider types",
        ),
        error_families=("insufficient_evidence", "context_budget", "generation", "citation"),
        performance_responsibility="Own context, model-call, token and known-cost budgets.",
    ),
    DeepModuleInterface(
        module=DeepModule.LIFECYCLE_COORDINATOR,
        operations=(
            "update",
            "reparse",
            "publish",
            "rollback",
            "delete",
            "restore",
            "rebuild",
            "reconcile",
        ),
        invariants=(
            "PostgreSQL remains the lifecycle authority",
            "one knowledge base has exactly one selected writer at a time",
            "CAS, fencing and outbox prevent partial publication from becoming active",
        ),
        error_families=(
            "authorization",
            "not_found",
            "conflict",
            "invalid_transition",
            "dependency",
        ),
        performance_responsibility=(
            "Bound retries, operation deadlines, batches and reconciliation work."
        ),
    ),
    DeepModuleInterface(
        module=DeepModule.GOVERNED_AGENT_RUNTIME,
        operations=("start", "resume", "get", "cancel"),
        invariants=(
            "AgentGraph is the only agent orchestration runtime",
            "resume revalidates tenant, approval, budget and TTL",
            "checkpoint execution state never replaces business repositories or long-term memory",
        ),
        error_families=("authorization", "checkpoint", "approval", "budget", "tool", "cancelled"),
        performance_responsibility=(
            "Enforce iteration, model, tool, token, cost and active-time budgets."
        ),
    ),
    DeepModuleInterface(
        module=DeepModule.ADVANCED_KNOWLEDGE_BUILDER,
        operations=("build", "publish", "retire"),
        invariants=(
            "derived artifacts remain bound to tenant, knowledge base and source version",
            "disabled or no-go capabilities stay disabled",
            "advanced artifacts use the base lifecycle publication and rollback semantics",
        ),
        error_families=("feature_disabled", "budget", "build", "manifest", "compatibility"),
        performance_responsibility=(
            "Enforce source, provider, token, entity, edge and runtime ceilings."
        ),
    ),
)

_INTERFACES_BY_MODULE = {contract.module: contract for contract in DEEP_MODULE_INTERFACES}


def deep_module_interface(module: DeepModule) -> DeepModuleInterface:
    """Return the frozen interface contract for one module."""

    return _INTERFACES_BY_MODULE[module]
