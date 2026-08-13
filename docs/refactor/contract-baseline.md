---
document_id: FRAMEWORK-REFACTOR-CONTRACT-BASELINE
status: baseline_frozen
last_updated_at: "2026-08-04"
baseline_commit: "ce74c58e664275ff239bcbb8c841771bc4649557"
---

# R0 契约基线

本文件定义后续 R1 至 R10 必须保持的 Interface 语义。机器快照见
[`reports/refactor-r0/baseline.json`](../../reports/refactor-r0/baseline.json) 和
[`reports/refactor-r0/openapi.json`](../../reports/refactor-r0/openapi.json)。

## 1. HTTP

- FastAPI 标题、版本、路径、HTTP method、请求/响应 Schema 和公开错误结构属于等价面。
- 新增接口允许通过新 ADR 扩展；删除、改名或收窄现有接口必须提供兼容期。
- `AuthorizationContext` 只能由可信认证结果建立，不能接受请求体或 Tool 参数覆盖 tenant。

## 2. 知识领域

- `KnowledgeBase`、`Document`、`DocumentVersion`、`IngestionJob/Task`、
  `ParsedDocument/ParsedBlock`、`ChunkRecord`、`RetrievalQuery/Result/Candidate`、
  `Citation`、`RetrievalTrace` 和 `IndexVersion/Record` 的不变量保持。
- `DocumentVersion` 内容不可变；`Document.current_version_id` 只能指向同范围 READY 版本。
- General `sha256-v1` 和场景策略 `sha256-v2` 的稳定 Chunk 身份保持。
- 页码、bbox、source block、parser/chunker/model/index version 不得丢失。

## 3. 权限和安全

- tenant 是不可移除的第一过滤条件；`private|tenant`、owner 与角色语义保持。
- Repository、对象 key、Queue、索引、Trace、Checkpoint 和 Tool 调用保持 tenant-scoped。
- fallback、Agent、子图和高级 Retriever 都不能放宽硬权限或用户 Filter。
- 密钥、完整敏感原文、Prompt 和高风险 Tool 响应不得进入持久 Trace 或 Checkpoint。

## 4. 生命周期和数据

- PostgreSQL 是 Document、活动版本、Operation、Outbox 和批次的权威数据源。
- MinIO/S3 保存原始和派生工件；Elasticsearch 是可重建投影；Redis/ARQ 不是业务事实源。
- 更新、重解析、发布、回滚、删除、恢复、重建、取消、重试、dead letter 和对账语义保持。
- 新版本失败不得破坏旧活动版本；删除意图提交后内容立即不可检索。
- 当前 Alembic head、迁移清单和版本化评测数据 hash 记录在机器报告中。

## 5. 检索和证据

- 查询规范化、改写、跨语言、关键词、Filter AST、BM25、KNN、RRF、Rerank、清理、
  阈值、TopK/TopN、有限安全 fallback 和结构化 `no_evidence` 保持。
- `RetrievalCandidate` 保留通道原始分数、排名、融合、Rerank、最终选择和淘汰原因。
- Citation 必须绑定授权范围内的 DocumentVersion、Chunk、页码、bbox、quote 和来源。
- Retrieval Trace 保持内容最小化、tenant 隔离、角色读取、TTL 和非阻断写失败语义。

## 6. Agent

- 直接 RAG 和 KnowledgeBaseTool 继续共享唯一知识查询核心。
- 路由、最多三轮检索、Evidence 判定、Tool Registry、SQL/HTTP 安全、HITL、Memory、
  多维 Budget、Checkpoint 恢复和幂等 resume 保持。
- Checkpoint、Approval、Memory 和 Agent/Retrieval Trace 继续分别持久化。
- CAP-32 多 Agent 保持 `deferred`，不得因新增 Subgraph Seam 而标记为已实现。

## 7. 当前限制也是基线

- CAP-05～07、CAP-33～35、CAP-43 的相关高级能力保持 experimental/off/no-go。
- DeepSeek、BGE-M3、BGE Reranker、Vision 和 ASR 的真实 Provider 质量未验证。
- 企业 IdP、复杂 RBAC、真实业务效果、长期 SLO、ARM64、Kubernetes 和 UI 不属于
  当前已实现能力。
