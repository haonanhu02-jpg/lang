"""Contract fakes for the seven R1 deep-module seams."""

from __future__ import annotations

from dataclasses import dataclass, field

from ragflow_agent.knowledge.domain.authorization import AuthorizationContext
from ragflow_agent.knowledge.domain.retrieval import RetrievalQuery, RetrievalResult


@dataclass
class FakeModelRuntime:
    """Record provider-neutral model operations for later R2 contracts."""

    calls: list[tuple[str, object]] = field(default_factory=list)

    async def _invoke(self, operation: str, request: object) -> object:
        self.calls.append((operation, request))
        return request

    async def chat(self, request: object) -> object:
        return await self._invoke("chat", request)

    async def embed(self, request: object) -> object:
        return await self._invoke("embed", request)

    async def rerank(self, request: object) -> object:
        return await self._invoke("rerank", request)

    async def vision(self, request: object) -> object:
        return await self._invoke("vision", request)

    async def structured_output(self, request: object) -> object:
        return await self._invoke("structured_output", request)


@dataclass
class FakeDocumentCompiler:
    """Return a caller-supplied immutable manifest for R3 contract tests."""

    manifest: object
    calls: list[tuple[object, object]] = field(default_factory=list)

    async def compile(self, document_version: object, profile: object) -> object:
        self.calls.append((document_version, profile))
        return self.manifest


@dataclass
class FakeAuthorizedRetrieval:
    """Return a version-bound result through the current retrieval interface."""

    result: RetrievalResult
    calls: list[tuple[AuthorizationContext, RetrievalQuery]] = field(default_factory=list)

    async def retrieve(
        self,
        context: AuthorizationContext,
        query: RetrievalQuery,
    ) -> RetrievalResult:
        self.calls.append((context, query))
        return self.result


@dataclass
class FakeEvidenceAwareRagChain:
    """Record the retrieval result and answer policy at the R7 seam."""

    answer_result: object
    calls: list[tuple[RetrievalResult, object]] = field(default_factory=list)

    async def answer(
        self,
        retrieval: RetrievalResult,
        policy: object,
    ) -> object:
        self.calls.append((retrieval, policy))
        return self.answer_result


@dataclass
class FakeLifecycleCoordinator:
    """Expose lifecycle command names without emulating PostgreSQL authority."""

    results: dict[str, object] = field(default_factory=dict)
    calls: list[tuple[str, object]] = field(default_factory=list)

    async def _execute(self, operation: str, command: object) -> object:
        self.calls.append((operation, command))
        return self.results.get(operation)

    async def update(self, command: object) -> object:
        return await self._execute("update", command)

    async def reparse(self, command: object) -> object:
        return await self._execute("reparse", command)

    async def publish(self, command: object) -> object:
        return await self._execute("publish", command)

    async def rollback(self, command: object) -> object:
        return await self._execute("rollback", command)

    async def delete(self, command: object) -> object:
        return await self._execute("delete", command)

    async def restore(self, command: object) -> object:
        return await self._execute("restore", command)

    async def rebuild(self, command: object) -> object:
        return await self._execute("rebuild", command)

    async def reconcile(self, command: object) -> object:
        return await self._execute("reconcile", command)


@dataclass
class FakeGovernedAgentRuntime:
    """Record start/resume/get/cancel requests for R7 contracts."""

    results: dict[str, object] = field(default_factory=dict)
    calls: list[tuple[str, object]] = field(default_factory=list)

    async def _execute(self, operation: str, request: object) -> object:
        self.calls.append((operation, request))
        return self.results.get(operation)

    async def start(self, request: object) -> object:
        return await self._execute("start", request)

    async def resume(self, request: object) -> object:
        return await self._execute("resume", request)

    async def get(self, request: object) -> object:
        return await self._execute("get", request)

    async def cancel(self, request: object) -> object:
        return await self._execute("cancel", request)


@dataclass
class FakeAdvancedKnowledgeBuilder:
    """Record advanced build commands without enabling experimental capabilities."""

    manifests: dict[str, object] = field(default_factory=dict)
    calls: list[tuple[str, object]] = field(default_factory=list)

    async def _execute(self, operation: str, request: object) -> object:
        self.calls.append((operation, request))
        return self.manifests.get(operation)

    async def build(self, request: object) -> object:
        return await self._execute("build", request)

    async def publish(self, request: object) -> object:
        return await self._execute("publish", request)

    async def retire(self, request: object) -> object:
        return await self._execute("retire", request)


type DeepModuleContractFake = (
    FakeModelRuntime
    | FakeDocumentCompiler
    | FakeAuthorizedRetrieval
    | FakeEvidenceAwareRagChain
    | FakeLifecycleCoordinator
    | FakeGovernedAgentRuntime
    | FakeAdvancedKnowledgeBuilder
)


def assert_fake_has_no_framework_types(fake: DeepModuleContractFake) -> None:
    """Fail when a contract fake starts exposing a framework object."""

    for value in vars(fake).values():
        module = type(value).__module__
        if module.startswith(("langchain", "langgraph")):
            raise AssertionError(f"contract fake leaked framework type: {module}")
