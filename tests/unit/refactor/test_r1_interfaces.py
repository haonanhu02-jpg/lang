from ragflow_agent.refactor.interfaces import (
    DEEP_MODULE_INTERFACES,
    DeepModule,
    deep_module_interface,
)
from tests.fakes.refactor import (
    FakeAdvancedKnowledgeBuilder,
    FakeAuthorizedRetrieval,
    FakeDocumentCompiler,
    FakeEvidenceAwareRagChain,
    FakeGovernedAgentRuntime,
    FakeLifecycleCoordinator,
    FakeModelRuntime,
    assert_fake_has_no_framework_types,
)


def test_all_seven_deep_module_interfaces_are_frozen() -> None:
    assert len(DEEP_MODULE_INTERFACES) == 7
    assert {contract.module for contract in DEEP_MODULE_INTERFACES} == set(DeepModule)
    for module in DeepModule:
        contract = deep_module_interface(module)
        assert contract.operations
        assert contract.invariants
        assert contract.error_families
        assert contract.performance_responsibility


def test_document_compiler_exposes_one_deep_operation() -> None:
    contract = deep_module_interface(DeepModule.DOCUMENT_COMPILER)
    assert contract.operations == ("compile",)


def test_non_retrieval_seams_have_framework_free_contract_fakes() -> None:
    fakes = (
        FakeModelRuntime(),
        FakeDocumentCompiler(manifest={}),
        FakeEvidenceAwareRagChain(answer_result={}),
        FakeLifecycleCoordinator(),
        FakeGovernedAgentRuntime(),
        FakeAdvancedKnowledgeBuilder(),
    )
    for fake in fakes:
        assert_fake_has_no_framework_types(fake)


def test_contract_fakes_expose_every_frozen_operation() -> None:
    fakes = {
        DeepModule.MODEL_RUNTIME: FakeModelRuntime(),
        DeepModule.DOCUMENT_COMPILER: FakeDocumentCompiler(manifest={}),
        DeepModule.EVIDENCE_AWARE_RAG_CHAIN: FakeEvidenceAwareRagChain(answer_result={}),
        DeepModule.LIFECYCLE_COORDINATOR: FakeLifecycleCoordinator(),
        DeepModule.GOVERNED_AGENT_RUNTIME: FakeGovernedAgentRuntime(),
        DeepModule.ADVANCED_KNOWLEDGE_BUILDER: FakeAdvancedKnowledgeBuilder(),
    }
    for module, fake in fakes.items():
        for operation in deep_module_interface(module).operations:
            assert callable(getattr(fake, operation))
    assert callable(FakeAuthorizedRetrieval.retrieve)
