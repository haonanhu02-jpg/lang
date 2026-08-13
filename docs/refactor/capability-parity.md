---
document_id: FRAMEWORK-REFACTOR-CAPABILITY-PARITY
status: baseline_frozen
last_updated_at: "2026-08-09"
baseline_commit: "ce74c58e664275ff239bcbb8c841771bc4649557"
---

# CAP-01 至 CAP-43 等价迁移台账

本表是重构的能力账本。能力名称必须与
[`docs/02-ragflow-capability-matrix.md`](../02-ragflow-capability-matrix.md) 一致。
`baseline_frozen` 只表示 R0 已记录当前证据，不表示新 Implementation 已完成。

| CAP | 能力 | 当前状态 | 保留模式 | 当前 Module/Interface | 目标阶段 | 目标 Module | 目标 Graph | 证据组 | 迁移状态 |
|---|---|---|---|---|---|---|---|---|---|
| CAP-01 | 多格式文档解析 | implemented | behavior_parity | ParserRegistry/BinaryParserPort | R3 | DocumentCompiler | IngestionGraph | DOC | baseline_frozen |
| CAP-02 | OCR 与版面分析 | implemented | behavior_parity | OcrEnginePort/PDF与图片Parser | R3 | DocumentCompiler | IngestionGraph | DOC,SECURITY | baseline_frozen |
| CAP-03 | 统一文档结构 | implemented | behavior_parity | ParsedDocument/ParsedBlock | R1,R3 | DocumentCompiler | IngestionGraph | DOC,SECURITY | baseline_frozen |
| CAP-04 | 场景化 Chunk Method | implemented | behavior_parity | ChunkerRegistry/ChunkerPort | R3 | DocumentCompiler | IngestionGraph | DOC | baseline_frozen |
| CAP-05 | Chunk 自动关键词 | experimental_off | experimental_off_parity | AdvancedKeywordEnricher | R2,R8 | AdvancedKnowledgeBuilder | AdvancedBuildGraph | ADV,MODEL | baseline_frozen |
| CAP-06 | Chunk 自动问题 | experimental_off | experimental_off_parity | AdvancedQuestionEnricher | R2,R8 | AdvancedKnowledgeBuilder | AdvancedBuildGraph | ADV,MODEL | baseline_frozen |
| CAP-07 | 摘要、标题与 TOC | mixed | mixed_parity | TOC与Summary派生Module | R3,R8 | DocumentCompiler,AdvancedKnowledgeBuilder | IngestionGraph,AdvancedBuildGraph | DOC,ADV,MODEL | baseline_frozen |
| CAP-08 | Embedding 与索引写入 | implemented | behavior_parity | EmbeddingPort/SearchIndexPort | R2,R5 | ModelRuntime,IndexProjection | IngestionGraph | MODEL,INGEST | baseline_frozen |
| CAP-09 | 全文检索 | implemented | behavior_parity | SearchChannelPort | R6 | AuthorizedRetrieval | none | RETR | baseline_frozen |
| CAP-10 | 向量检索 | implemented | behavior_parity | SearchChannelPort | R2,R6 | ModelRuntime,AuthorizedRetrieval | none | MODEL,RETR | baseline_frozen |
| CAP-11 | 混合检索 | implemented | behavior_parity | OnlineRetrievalService | R6 | AuthorizedRetrieval | none | RETR | baseline_frozen |
| CAP-12 | 查询改写与独立问题生成 | implemented | behavior_parity | QueryTransformProviderPort | R2,R6 | ModelRuntime,AuthorizedRetrieval | none | MODEL,RETR | baseline_frozen |
| CAP-13 | 跨语言查询 | implemented | behavior_parity | QueryTransformProviderPort | R2,R6 | ModelRuntime,AuthorizedRetrieval | none | MODEL,RETR | baseline_frozen |
| CAP-14 | 关键词扩展 | implemented | behavior_parity | QueryVariantBuilder | R2,R6 | ModelRuntime,AuthorizedRetrieval | none | MODEL,RETR | baseline_frozen |
| CAP-15 | 元数据过滤 | implemented | behavior_parity | FilterAST/SearchAdapter | R6 | AuthorizedRetrieval | none | RETR,SECURITY | baseline_frozen |
| CAP-16 | 权限过滤 | implemented | behavior_parity | AuthorizationContext/PermissionChecker | R1,R6,R7,R10 | AuthorizationModule | AgentGraph | SECURITY,RETR,AGENT | baseline_frozen |
| CAP-17 | 空结果降级 | implemented | behavior_parity | fallback_attempts | R6 | AuthorizedRetrieval | none | RETR,SECURITY | baseline_frozen |
| CAP-18 | 候选清理与去重 | implemented | behavior_parity | CandidateCleaner | R6 | AuthorizedRetrieval | none | RETR,LIFE | baseline_frozen |
| CAP-19 | Reranker | implemented | behavior_parity | RerankerPort/BGEAdapter | R2,R6 | ModelRuntime,AuthorizedRetrieval | none | MODEL,RETR | baseline_frozen |
| CAP-20 | 分数融合、阈值与 TopK/TopN | implemented | behavior_parity | RRF/CandidateCleaner | R6 | AuthorizedRetrieval | none | RETR | baseline_frozen |
| CAP-21 | 引用与来源定位 | implemented | behavior_parity | Citation/RetrievalResult | R6,R7 | EvidenceModule | FixedRagGraph,AgentGraph | RETR,RAG,SECURITY | baseline_frozen |
| CAP-22 | Retrieval Trace | implemented | behavior_parity | SafeRetrievalTraceRecorder/TraceStorePort | R6,R9 | EvidenceModule | FixedRagGraph,AgentGraph | RETR,PLATFORM,SECURITY | baseline_frozen |
| CAP-23 | 文档上传与解析任务 | implemented | behavior_parity | UploadModule/IngestionJob | R5,R9 | IngestionModule | IngestionGraph | INGEST,PLATFORM,SECURITY | baseline_frozen |
| CAP-24 | 文档更新与重新解析 | implemented | behavior_parity | DocumentUpdateService | R4 | LifecycleCoordinator | none | LIFE,INGEST | baseline_frozen |
| CAP-25 | 文档删除与索引同步 | implemented | behavior_parity | DocumentDeletionService/LifecycleReconciler | R4 | LifecycleCoordinator | none | LIFE,SECURITY | baseline_frozen |
| CAP-26 | 任务重试、取消与幂等 | implemented | behavior_parity | RetryPolicy/LifecycleOperation/Outbox | R4,R5 | IngestionModule,LifecycleCoordinator | IngestionGraph | INGEST,LIFE | baseline_frozen |
| CAP-27 | 固定 RAG 问答 | implemented | behavior_parity | FixedRagService | R2,R7 | EvidenceAwareRagChain | FixedRagGraph | RAG,MODEL,RETR | baseline_frozen |
| CAP-28 | KnowledgeBaseTool | implemented | behavior_parity | KnowledgeBaseTool/KnowledgeQueryService | R2,R7 | GovernedAgentRuntime | AgentGraph | RAG,AGENT,RETR | baseline_frozen |
| CAP-29 | LangGraph 状态、路由与循环 | implemented | behavior_parity | AgenticGraphState/AgenticRagNodes | R7 | GovernedAgentRuntime | AgentGraph | AGENT | baseline_frozen |
| CAP-30 | Checkpoint 与运行恢复 | implemented | behavior_parity | AsyncPostgresSaver/AgentRuntime | R7 | GovernedAgentRuntime | AgentGraph | AGENT,LIFE,SECURITY | baseline_frozen |
| CAP-31 | Human-in-the-loop | implemented | behavior_parity | ApprovalService/interrupt | R7 | GovernedAgentRuntime | AgentGraph | AGENT,SECURITY | baseline_frozen |
| CAP-32 | 多 Agent 协作 | deferred | deferred_parity | 未启用的Subgraph Seam | R7 | GovernedAgentRuntime | AgentGraph | AGENT,EVAL | baseline_frozen |
| CAP-33 | GraphRAG | experimental_off | experimental_off_parity | GraphRagModule | R8 | AdvancedKnowledgeBuilder | AdvancedBuildGraph | ADV,SECURITY | baseline_frozen |
| CAP-34 | RAPTOR | experimental_off | experimental_off_parity | RaptorModule | R8 | AdvancedKnowledgeBuilder | AdvancedBuildGraph | ADV,SECURITY | baseline_frozen |
| CAP-35 | 多模态 RAG | experimental_off | experimental_off_parity | MultimodalModule/VisionASRPort | R3,R8 | DocumentCompiler,AdvancedKnowledgeBuilder | IngestionGraph,AdvancedBuildGraph | DOC,ADV,MODEL,SECURITY | baseline_frozen |
| CAP-36 | 模型注册与调用 | implemented | behavior_parity | LangChainChatProvider/EmbeddingAdapter | R2 | ModelRuntime | none | MODEL,PLATFORM,SECURITY | baseline_frozen |
| CAP-37 | FastAPI 服务接口 | implemented | behavior_parity | FastAPI create_app/routes | R9 | EntrypointModule | none | PLATFORM,SECURITY | baseline_frozen |
| CAP-38 | 后台任务与 Ingestion 执行 | implemented | behavior_parity | ARQ Worker/IngestionQueuePort | R5,R9 | IngestionModule | IngestionGraph | INGEST,PLATFORM | baseline_frozen |
| CAP-39 | 评测与回归门禁 | implemented | behavior_parity | EvaluationRunner/ReleaseGate | R0,R10 | EvaluationGate | all | EVAL,SECURITY | baseline_frozen |
| CAP-40 | 日志、指标与链路追踪 | implemented | behavior_parity | Trace/OTel/Prometheus Adapter | R9 | ObservabilityModule | all | PLATFORM,SECURITY | baseline_frozen |
| CAP-41 | 权限与安全 | implemented | behavior_parity | PermissionChecker/ToolPolicy/SecurityGate | R1,R6,R7,R10 | AuthorizationModule,GovernedAgentRuntime | all | SECURITY,EVAL | baseline_frozen |
| CAP-42 | 生产部署、备份与恢复 | implemented | behavior_parity | Docker/Operations/Recovery | R9,R10 | OperationsModule | none | PLATFORM,EVAL,SECURITY | baseline_frozen |
| CAP-43 | 时序 RAG | experimental_off | experimental_off_parity | TemporalModule | R8 | AdvancedKnowledgeBuilder | AdvancedBuildGraph | ADV,SECURITY | baseline_frozen |

## 证据组

`AgentGraph` 必须实现；`FixedRagGraph`、`IngestionGraph` 和 `AdvancedBuildGraph` 均为
条件式目标。若没有分支、循环、阶段持久化或恢复价值，使用普通 Deep Module/Runnable，
不得为了框架覆盖率创建 Graph。

| 组 | 当前源码 | 等价测试与门禁 |
|---|---|---|
| DOC | `knowledge/infrastructure/parsers`、`knowledge/infrastructure/chunking` | `tests/contract/parsers`、`tests/contract/parsing`、`tests/unit/chunking`、`tests/golden`、`tests/e2e/parsing` |
| MODEL | `knowledge/infrastructure/models`、`agent/infrastructure/langchain` | `tests/contract/embedding`、`tests/unit/retrieval/test_provider_adapters.py`、`tests/unit/agentic_rag/test_budgets.py` |
| INGEST | `knowledge/application/ingestion.py`、`worker` | `tests/integration/worker`、`tests/fault/worker`、`tests/e2e/minimum_rag` |
| RETR | `knowledge/application/query`、`knowledge/infrastructure/search` | `tests/unit/retrieval`、`tests/integration/search`、`tests/evaluation/retrieval`、`tests/e2e/retrieval` |
| LIFE | `knowledge/application/lifecycle` | `tests/integration/lifecycle`、`tests/fault/lifecycle`、`tests/e2e/lifecycle` |
| RAG | `knowledge/application/fixed_rag.py`、`agent/tools/knowledge_base.py` | `tests/unit/rag`、`tests/e2e/minimum_rag`、`tests/contract/agentic_rag` |
| AGENT | `agent/graphs`、`agent/application`、`agent/tools` | `tests/unit/agent`、`tests/unit/agentic_rag`、`tests/integration/agent`、`tests/integration/agentic_rag`、`tests/e2e/agentic_rag` |
| ADV | `knowledge/advanced` | `tests/contract/advanced`、`tests/integration/advanced`、`tests/golden/advanced`、`tests/evaluation/advanced` |
| PLATFORM | `api`、`bootstrap`、`operations`、`observability`、`deploy` | `tests/integration/api`、`tests/fault/production`、`tests/e2e/test_production_release.py` |
| EVAL | `evaluation`、`datasets/phase09`、`datasets/phase10` | `tests/unit/evaluation`、`tests/evaluation`、Phase 09/10 机器报告 |
| SECURITY | `api/security.py`、`knowledge/application/permission_service.py`、`agent/application/tool_policy.py` | `tests/unit/security`、tenant/ACL/Tool/SSRF/Secret负向测试 |

## 全局允许差异

只允许内部文件位置、私有函数、Graph node 名称和非公开日志文本发生变化。公开 HTTP
契约、领域不变量、稳定 ID、权限、生命周期收敛、检索证据、Citation、Trace、Agent
治理和默认 feature flag 的差异必须经过 ADR 和显式迁移，不能作为“框架重构”自动接受。
