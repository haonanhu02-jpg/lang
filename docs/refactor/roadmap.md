---
document_id: FRAMEWORK-REFACTOR-ROADMAP
status: active
last_updated_at: "2026-08-13"
current_stage: R0-R1 completed; R2 not started
---

# LangChain 与 LangGraph 完整能力等价重构路线图

## 1. 不可变目标

1. CAP-01 至 CAP-43 全部有明确目标 Module、Graph、等价证据和回滚策略。
2. HTTP、领域 DTO、状态机、错误码、队列信封、数据库、索引、Citation、Trace 和
   Agent State 的当前外部语义保持兼容。
3. PostgreSQL 继续是文档生命周期权威数据源；LangGraph Checkpoint 只保存执行状态。
4. LangChain 类型不进入知识领域实体；LangGraph State 不成为业务数据库模型。
5. tenant、owner、visibility 和硬过滤不得因框架迁移而弱化。
6. 当前高级能力的 `experimental/off/no-go`、CAP-32 的 `deferred` 和真实 Provider
   未验证状态原样保留。

## 2. 阶段

| 阶段 | 目标 | 主要能力 | 退出条件 |
|---|---|---|---|
| R0 | 冻结能力、契约和验证基线 | CAP-01 至 CAP-43 | 台账、快照、校验工具和当前门禁通过 |
| R1 | 已完成：建立 Deep Module Seam 与迁移骨架 | 全局 | 运行调用图/源码依赖图分离；tenant/KB 路由、单 writer、shadow 差异和依赖门禁通过 |
| R2 | 统一 ModelRuntime | CAP-05～08、12～14、19、27～28、36 | 模型、Embedding、Prompt、结构化输出契约通过 |
| R3 | 建立 DocumentCompiler | CAP-01～07、35 解析部分 | Parse/Normalize/Chunk 内部阶段、八格式、OCR、九策略和稳定来源黄金输出等价 |
| R4 | 深化 LifecycleCoordinator | CAP-24～26 | 更新、发布、回滚、删除、重建和对账故障门禁通过 |
| R5 | 建立 Ingestion Workflow | CAP-08、23、26、38 | 全阶段幂等、取消、重试和恢复通过；仅在有持久恢复价值时使用 IngestionGraph |
| R6 | 深化 AuthorizedRetrieval | CAP-09～22 | 确定性检索 Module 的候选、排序、Citation、Trace 和质量指标等价 |
| R7 | 迁移 Fixed RAG 与 AgentGraph | CAP-27～32 | AgentGraph 必用；FixedRagGraph 仅在存在改写/证据/降级循环时使用 |
| R8 | 接入 Advanced Knowledge Build | CAP-05～07 高级部分、33～35、43 | 派生物进入同一知识版本的构建、在线消费、激活和退休闭环；复杂构建才使用 Graph |
| R9 | 迁移入口、Worker、观测与部署装配 | CAP-37、38、40、42 | 隔离环境部署、迁移、备份恢复和观测门禁通过 |
| R10 | 全量等价验收和切换 | CAP-39、41 及全体 | 43 项签收、回滚演练和旧 Implementation 退役 |

任何阶段未通过退出条件时，后续阶段不得把相关能力标记为完成。

当前状态：R0、R1 已完成；R2 至 R10 均未开始。下一步只能执行 R2 入口复审。

## 3. 目标 Module

| Module | Interface 提供的 Leverage | 主要 Implementation |
|---|---|---|
| `ModelRuntime` | 统一模型、Embedding、结构化输出和调用治理 | LangChain Model/Prompt/Runnable Adapter |
| `DocumentCompiler` | 文档版本到版本化 Chunk manifest | Loader、Parser、OCR、场景分块、Splitter |
| `AuthorizedRetrieval` | 唯一授权检索入口 | 查询变换、多通道召回、融合、Rerank、fallback |
| `EvidenceAwareRagChain` | 统一回答、Evidence、Citation 和 usage | LangChain Prompt/Runnable/ChatModel |
| `LifecycleCoordinator` | 统一文档生命周期命令和安全收敛 | CAS、Outbox、fencing、alias、补偿、对账 |
| `GovernedAgentRuntime` | 统一 start/resume/Tool/HITL/Budget | LangGraph AgentGraph 与受治理 Tool Adapter |
| `AdvancedKnowledgeBuilder` | 统一高级派生物构建、发布和回收 | GraphRAG、RAPTOR、多模态、时序算法 Adapter |

## 4. Graph 使用边界

| Graph | 决策 |
|---|---|
| `AgentGraph` | 必须使用 |
| `FixedRagGraph` | 仅在存在分支、循环或恢复价值时使用 |
| `IngestionGraph` | 仅在阶段持久化和断点恢复收益高于双状态成本时使用 |
| `AdvancedBuildGraph` | 仅用于 GraphRAG、RAPTOR 等复杂构建，并接入同一版本发布 |
| `RetrievalGraph` | 取消；检索保持确定性 Deep Module |
| `LifecycleGraph` | 取消；生命周期由 PostgreSQL 权威状态机和 `LifecycleCoordinator` 实现 |

DocumentCompiler 保持一个深的外部 Interface；Parse、Normalize、Chunk 等只作为内部
Module/Seam，不把调用顺序暴露给所有调用者。

## 5. 切换纪律

读取路径允许影子双跑，但只允许一份用户可见结果和一份权威业务 Trace。同一
KnowledgeBase 的写入路径禁止新旧双写。切换顺序固定为：

```text
baseline -> shadow read -> tenant canary -> knowledge-base writer cutover
         -> lifecycle fault drill -> agent canary -> full cutover
         -> rollback window -> old implementation retirement
```
