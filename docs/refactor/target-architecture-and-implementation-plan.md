---
document_id: FRAMEWORK-REFACTOR-TARGET-ARCHITECTURE-AND-PLAN
document_role: LangChain/LangGraph 等价重构的目标架构与完整实施蓝图
status: active
document_version: "1.1.0"
created_at: "2026-08-12"
last_updated_at: "2026-08-13"
decision_baseline: ADR-027 amended 2026-08-09
capability_baseline_commit: "ce74c58e664275ff239bcbb8c841771bc4649557"
current_stage: R0-R1 completed; R2 not started
---

# ragflow-agent 最新目标架构与完整实施方案

## 0. 文档定位

本文是 `ragflow-agent` LangChain/LangGraph 等价重构的自包含交付蓝图，合并说明：

- 最新目标架构；
- 运行时调用关系和源码依赖方向；
- LangChain、LangGraph 与项目自研能力的职责；
- 七个核心 Deep Module；
- 离线入库、固定 RAG、Agentic RAG 三条主链路；
- 数据权威、权限、版本、Citation、Trace 和故障语义；
- CAP-01 至 CAP-43 的保留与迁移归属；
- R0 至 R10 的实施任务、阶段门禁、切换和回滚办法。

本文以用户最新要求和 [ADR-027](../07-decisions-and-risks.md#adr-027langchainlanggraph-完整能力等价重构)
的 2026-08-09 修订为最高架构依据，并与以下文件共同使用：

- [项目总纲](../00-project-master.md)
- [能力等价台账](./capability-parity.md)
- [R0 契约基线](./contract-baseline.md)
- [R0 阶段记录](./phases/r0-capability-baseline.md)
- [机器基线报告](../../reports/refactor-r0/baseline.json)
- [OpenAPI 基线](../../reports/refactor-r0/openapi.json)

若本文摘要与上述 ADR 或能力台账冲突，以用户最新指令、ADR-027 和能力台账依次为准，
并在同一变更中修正文档漂移。

## 1. 当前状态与最终目标

### 1.1 当前事实

| 项目 | 当前状态 |
|---|---|
| 原 Phase 00 至 Phase 10 | 已完成并归档，不创建 Phase 11 |
| Framework Refactor R0 | 已于 2026-08-04 完成 |
| R1 | 已完成；Deep Module Seam、tenant/KB 路由、单 writer、shadow 差异和依赖门禁已落地 |
| R2 至 R10 | 均未开始；下一步是 R2 入口复审 |
| 能力基线 | CAP-01 至 CAP-43，共 43 项 |
| 能力状态 | 35 `implemented`、6 `experimental_off`、1 `mixed`、1 `deferred` |
| 当前发布结论 | `local_or_self_managed_ready` |
| 当前迁移状态 | 43 项均为 `baseline_frozen`，不表示新 Implementation 已完成 |

### 1.2 最终目标

新架构允许完全改写旧目录和私有 Implementation，但必须完整保留当前已经确认的：

- HTTP 和错误契约；
- 领域 DTO、稳定 ID 和状态机；
- tenant、owner、visibility、ACL 和安全失败关闭语义；
- 文档版本、索引版本、发布、回滚、删除、恢复和对账语义；
- BM25、向量、混合检索、融合、Rerank、Citation 和 Retrieval Trace；
- 固定 RAG 与 Agentic RAG；
- Agent Checkpoint、HITL、Memory、Tool Policy、Budget 和 Trace；
- 当前默认关闭、暂缓和真实 Provider 未验证状态。

最终架构定位为：

```text
LangChain：通用模型、Prompt、Runnable、Document、Retriever、Tool 和结构化输出
LangGraph：有状态、分支、循环、持久化、恢复和 HITL 的工作流
项目自研：复杂 RAG、权限、版本、生命周期、索引发布、一致性、治理和评测
```

## 2. 架构术语与设计原则

本文统一使用以下术语：

| 术语 | 含义 |
|---|---|
| Module | 同时具有 Interface 与 Implementation 的架构单元 |
| Interface | 调用者必须知道的类型、不变量、顺序、错误、配置和性能约束 |
| Implementation | Module 内部实现细节 |
| Seam | 可以替换行为而无需修改调用者的位置 |
| Adapter | 在 Seam 上实现项目 Interface 的具体实现 |
| Depth | 小 Interface 后隐藏大量可靠行为的程度 |
| Leverage | 调用者通过一个 Interface 获得的能力收益 |
| Locality | 变更、错误和验证知识集中在一个 Module 的程度 |

架构遵循以下原则：

1. 一个深的外部 Interface 可以包含多个内部 Module 和内部 Seam，不能把每个步骤都暴露给调用者。
2. Interface 同时是调用者和测试的主要验证面。
3. 没有真实替换需求时不预建公共 Seam；一个 Adapter 只代表推测，两种真实 Adapter 才证明 Seam 有价值。
4. Graph 只负责编排，不重新实现领域规则。
5. PostgreSQL 业务状态和 Graph Checkpoint 必须分离。
6. 固定 RAG、KnowledgeBaseTool 和高级查询只能共享一个授权检索核心。
7. 同一 KnowledgeBase 写路径禁止新旧双写。
8. 重构不能把复杂度从旧 Implementation 转移到 HTTP 入口、Graph node 或多个调用者。

## 3. 最新目标架构总图

下图箭头表示运行时调用，不表示 Python import 方向。

```mermaid
flowchart TB
    subgraph entrypoints["入口与独立进程"]
        api["FastAPI API"]
        worker["Ingestion Worker"]
        scheduler["Scheduler 与 Operations Jobs"]
    end

    subgraph application["应用门面与运行时"]
        knowledgeFacade["Knowledge 与 Document Facades"]
        fixedRuntime["Fixed RAG Runtime"]
        agentRuntime["GovernedAgentRuntime"]
        ingestionRuntime["Ingestion Workflow Runtime"]
        operationsRuntime["Evaluation 与 Operations Runtime"]
    end

    subgraph workflows["工作流编排"]
        fixedWorkflow["Runnable 或条件式 FixedRagGraph"]
        agentGraph["AgentGraph 必须使用"]
        ingestionWorkflow["确定性流程或条件式 IngestionGraph"]
        advancedWorkflow["条件式 AdvancedBuildGraph"]
    end

    subgraph core["自研核心 Deep Modules"]
        authorization["Authorization Module"]
        modelRuntime["ModelRuntime"]
        compiler["DocumentCompiler"]
        lifecycle["LifecycleCoordinator"]
        retrieval["AuthorizedRetrieval"]
        ragChain["EvidenceAwareRagChain"]
        advancedBuilder["AdvancedKnowledgeBuilder"]
        toolGovernance["Governed Tool Execution"]
        indexProjection["IndexProjection"]
    end

    subgraph projectPorts["项目 Ports"]
        ports["Repository / UoW / Storage / Queue / Search / Model / Checkpoint / Memory / Trace"]
    end

    subgraph adapters["Adapters"]
        databaseAdapter["SQLAlchemy Adapters"]
        objectAdapter["S3 / MinIO Adapter"]
        searchAdapter["Elasticsearch Adapter"]
        queueAdapter["Redis / ARQ Adapter"]
        langchainAdapter["LangChain Adapters"]
        langgraphAdapter["LangGraph Persistence Adapters"]
        observabilityAdapter["Observability Adapters"]
    end

    subgraph infrastructure["数据与外部系统"]
        postgres["PostgreSQL 业务权威"]
        objectStore["MinIO / S3 工件"]
        elasticsearch["Elasticsearch 可重建投影"]
        redis["Redis / ARQ 临时队列"]
        providers["Chat / Embedding / Reranker / Vision Providers"]
        telemetry["OTel / Prometheus / Logs"]
    end

    api --> knowledgeFacade
    api --> fixedRuntime
    api --> agentRuntime
    worker --> ingestionRuntime
    scheduler --> operationsRuntime

    knowledgeFacade --> authorization
    knowledgeFacade --> lifecycle
    fixedRuntime --> fixedWorkflow
    fixedWorkflow --> retrieval
    fixedWorkflow --> ragChain
    agentRuntime --> agentGraph
    agentGraph --> toolGovernance
    agentGraph --> ragChain
    toolGovernance --> retrieval
    ingestionRuntime --> ingestionWorkflow
    ingestionWorkflow --> compiler
    ingestionWorkflow --> advancedWorkflow
    ingestionWorkflow --> modelRuntime
    ingestionWorkflow --> indexProjection
    ingestionWorkflow --> lifecycle
    advancedWorkflow --> advancedBuilder
    operationsRuntime --> lifecycle
    operationsRuntime --> retrieval

    retrieval --> authorization
    ragChain --> modelRuntime
    advancedBuilder --> modelRuntime

    authorization --> ports
    modelRuntime --> ports
    compiler --> ports
    lifecycle --> ports
    retrieval --> ports
    advancedBuilder --> ports
    indexProjection --> ports
    agentGraph --> ports

    ports --> databaseAdapter
    ports --> objectAdapter
    ports --> searchAdapter
    ports --> queueAdapter
    ports --> langchainAdapter
    ports --> langgraphAdapter
    ports --> observabilityAdapter

    databaseAdapter --> postgres
    objectAdapter --> objectStore
    searchAdapter --> elasticsearch
    queueAdapter --> redis
    langchainAdapter --> providers
    langgraphAdapter --> postgres
    observabilityAdapter --> telemetry
```

## 4. 源码依赖方向

运行调用和源码依赖必须分别表达。目标 Python import 方向如下：

```mermaid
flowchart LR
    bootstrap["Bootstrap 与依赖装配"] --> entry["API / Worker / Scheduler Entrypoints"]
    bootstrap --> adapters["Infrastructure 与 Framework Adapters"]
    entry --> application["Application Facades 与 Runtimes"]
    application --> workflows["Graph 与确定性 Workflows"]
    application --> core["Core Deep Modules"]
    workflows --> core
    core --> ports["Project Ports"]
    core --> domain["Domain Models 与 Policies"]
    ports --> domain
    adapters --> ports
    adapters --> domain
    domain --> shared["Shared Primitives"]
```

允许的核心依赖：

```text
entrypoints → application/workflows → core → domain/ports
adapters → ports/domain
bootstrap → entrypoints/application/workflows/adapters
```

禁止：

```text
domain → FastAPI / LangChain / LangGraph / SQLAlchemy / Elasticsearch SDK
core → concrete adapter
core → 上层 Graph
retrieval → AgentGraph
Graph State → 业务数据库模型
API route → 搜索 DSL / Parser / 跨存储事务脚本
```

## 5. 物理部署拓扑

项目保持模块化单体，不因为重构拆成微服务：

```text
同一 Git 仓库 / Python 发行包 / Docker 镜像
├── FastAPI API process
├── Ingestion Worker process
├── Alembic migration job
└── Scheduler / operations job
```

约束：

- API 与 Worker 可以独立启动、健康检查和扩缩容。
- API 与 Worker 共享领域模型、Deep Module、Port 和 Adapter，不复制业务规则。
- API 不通过内部 HTTP 调 Worker；命令经 PostgreSQL Outbox 和 Redis/ARQ 传递。
- Redis 只负责投递、短期缓存、限流和取消信号，不保存唯一业务事实。
- 未来拆微服务必须新增 ADR，并提供组织、容量、数据所有权和迁移证据。

## 6. 框架使用边界

### 6.1 LangChain

LangChain 可以承担：

- Chat Model、Embedding、Reranker 的标准调用 Interface；
- Prompt Template、Runnable、Structured Output；
- Tool 定义和模型 Tool Calling；
- 通用 Document、Loader、Text Splitter；
- `BaseRetriever` 或 Runnable Adapter；
- 标准回调、流式输出和调用观测接入。

LangChain 不能替代：

- 企业文档解析和 OCR 质量治理；
- 场景 Chunk、稳定 Chunk ID 和来源坐标；
- tenant、ACL、文档版本与索引发布；
- 中文全文检索、字段权重、融合策略和安全 fallback；
- 跨 PostgreSQL、MinIO 和 Elasticsearch 的一致性；
- Citation 正确性、检索评测和 Agent 治理。

LangChain 类型只允许出现在 Adapter、工作流装配和模型运行实现中，不能成为知识领域实体。

### 6.2 LangGraph

| Graph | 决策 | 使用条件 |
|---|---|---|
| `AgentGraph` | 必须使用 | 路由、规划、Tool 循环、HITL、恢复 |
| `FixedRagGraph` | 条件式 | 存在改写、证据判断、降级或纠错循环 |
| `IngestionGraph` | 条件式 | 阶段持久化和断点恢复收益高于双状态成本 |
| `AdvancedBuildGraph` | 条件式 | GraphRAG、RAPTOR 等复杂、多阶段构建 |
| `RetrievalGraph` | 取消 | 检索保持确定性 `AuthorizedRetrieval` Module |
| `LifecycleGraph` | 取消 | 生命周期由 PostgreSQL 状态机和 `LifecycleCoordinator` 实现 |

Graph node 只能调用 Deep Module 或 Adapter，不能重新实现权限、生命周期、检索和发布算法。

### 6.3 Graph State

允许保存：

```text
schema_version
tenant_id / actor_id / request_id
run_id / thread_id / job_id
document_id / document_version_id
current_stage
artifact_refs / manifest_id
attempt / retry control
错误摘要
预算使用量和 HITL 状态
```

禁止保存：

```text
原始文件字节
完整 ParsedDocument 或全部 ParsedBlock
全部 Chunk 正文
Embedding 向量
大型 OCR / Vision 中间结果
密钥、完整 Prompt、敏感 Tool 输出
```

Graph Checkpoint 只保存执行状态，不能替代 UoW、CAS、Outbox、fencing、幂等和对账。

## 7. 核心 Deep Modules

| Module | 外部 Interface | 内部 Implementation | 明确不负责 |
|---|---|---|---|
| `ModelRuntime` | Chat、Embedding、Rerank、Vision、Structured Output | LangChain Model/Prompt/Runnable Adapter、限流、重试、usage、成本和 Trace | 业务 Prompt 决策、ACL、生命周期 |
| `DocumentCompiler` | `DocumentVersion + CompilationProfile → ChunkManifest` | Load、Parse、OCR、Normalize、Scenario Chunk、source mapping、stable ID | Embedding、索引发布、活动版本切换 |
| `LifecycleCoordinator` | update、reparse、publish、rollback、delete、restore、rebuild、reconcile | UoW、CAS、revision、fencing、Outbox、alias、补偿、对账 | Graph Checkpoint、Parser 算法、回答生成 |
| `AuthorizedRetrieval` | `AuthorizationContext + RetrievalQuery → RetrievalResult` | 查询理解、Filter、BM25/KNN、融合、Rerank、扩展、清理、fallback、Trace | LLM 回答、Agent 路由、生命周期写入 |
| `EvidenceAwareRagChain` | `RetrievalResult + AnswerPolicy → AnswerEnvelope` | Context budget、Prompt、生成、Evidence gate、Citation validation | 搜索 DSL、ACL 判定、文档发布 |
| `GovernedAgentRuntime` | start、resume、get、cancel | AgentGraph、Checkpointer、Store/Memory、Tool Registry、Policy、Budget、HITL、Trace | 搜索实现、文档生命周期 |
| `AdvancedKnowledgeBuilder` | `VersionedSourceManifest + AdvancedProfile → AdvancedArtifactManifest` | 关键词、问题、摘要、Parent/TOC、GraphRAG、RAPTOR、多模态、时序 Adapter | 独立发布活动版本、绕过基础检索 |

### 7.1 ModelRuntime

必须统一：Provider/模型选择、配置版本、超时、重试、限流、Token、费用、调用 Trace、
Embedding 维度、Reranker 输出和结构化输出错误。业务 Module 依赖项目 Model Port，不自行
创建不受治理的客户端。

### 7.2 DocumentCompiler

`DocumentCompiler` 保持一个深的外部 Interface。Parse、Normalize、Chunk、Enrich 等是
内部 Module 或 Seam，可以独立测试，但不把编排顺序暴露给所有调用者。输出 manifest 必须
保存 parser/chunker/profile 版本、稳定来源、页码、bbox、source block 和 warning。

### 7.3 LifecycleCoordinator

这是业务一致性的核心 Module，PostgreSQL 是其权威状态源。它必须保证：

- 内容版本不可变；
- 新版本构建失败时旧版本继续可检索；
- staging 索引验证后才能发布；
- 活动版本切换使用 CAS/fencing；
- 删除意图提交后立即不可检索；
- Outbox、重试、补偿和对账能够收敛部分失败；
- rollback 只允许仍保留且健康的版本。

### 7.4 AuthorizedRetrieval

唯一检索 Interface 由固定 RAG、KnowledgeBaseTool 和高级在线查询共享。内部顺序为：

```text
authorize
→ query normalize/rewrite/expansion
→ metadata and ACL filter
→ BM25 + vector channels
→ fusion
→ rerank
→ parent / TOC / neighbor expansion
→ clean and deduplicate
→ context selection
→ evidence status
→ citation and retrieval trace
```

权限必须在召回请求中前置，并在结果返回前根据 PostgreSQL 活动版本二次校验。

### 7.5 EvidenceAwareRagChain

统一固定 RAG 和 Agent 的回答语义，输出领域 `AnswerEnvelope`：

```text
answer
citations
evidence_status
retrieval_trace_id
prompt_version
model_version
token_usage
known_cost
```

简单流程使用 LangChain Runnable；只有存在真实循环或恢复需求时才使用 `FixedRagGraph`。

### 7.6 GovernedAgentRuntime

外部只看到 start/resume/get/cancel。内部执行顺序固定为身份与 tenant、thread/run、
AgentGraph、Tool Registry、Tool Policy、Budget、HITL、Memory 和 Trace。每次 resume 必须
重新校验身份、授权、审批绑定、预算和 TTL，不能重复副作用。

Checkpointer 和跨线程长期记忆必须分离：

- Checkpointer：thread 内执行状态、interrupt 和恢复；
- Store/Memory Repository：跨 thread 长期记忆，默认关闭，需同意、TTL 和删除能力。

### 7.7 AdvancedKnowledgeBuilder

高级派生物必须绑定 tenant、knowledge base、document version、source chunk、生成器版本和
模型版本。基础 Chunk 与高级派生物共享同一构建 manifest、激活、回滚和退休语义。没有在线
消费路径的能力继续关闭，不能以创建空 Module 或无人调用的 Graph 宣称完成。

## 8. Ports、Adapters 与数据权威

### 8.1 主要 Ports

| Port | 责任 |
|---|---|
| Repository / UoW | 聚合持久化、tenant scope、commit/rollback |
| ObjectStorage | 原始和派生工件、完整性、tenant key |
| Queue | 自包含任务信封、投递和消费语义 |
| Parser / OCR | 格式解析和结构化输出 |
| Model / Embedding / Reranker | 模型调用和治理数据 |
| SearchIndex / SearchChannel | 版本化写入与受控检索 |
| Checkpoint | Graph thread state 和恢复 |
| Memory | 跨 thread 长期记忆 |
| Citation / Trace | 来源验证、最小化审计与可观测事件 |

### 8.2 数据所有权

| 存储 | 权威职责 | 不能承担 |
|---|---|---|
| PostgreSQL | KnowledgeBase、Document、Version、Job、Operation、Outbox、Approval、活动版本和审计权威 | 大型文件、搜索投影 |
| MinIO/S3 | 原文件、页图、OCR、ParsedDocument、大型派生工件 | 生命周期权威状态 |
| Elasticsearch | BM25、Vector、关系字段和高级派生物的可重建投影 | 活动版本和权限权威 |
| Redis/ARQ | Queue、短期缓存、限流、取消信号 | 唯一 Job/Task 状态 |
| LangGraph Checkpoint | Graph 游标、thread 状态、interrupt/resume | 业务事务和文档状态 |
| Memory Store/Repository | 显式同意的跨线程长期记忆 | Checkpoint、知识索引 |
| OTel/Prometheus/Logs | 观测、诊断和告警 | 业务事实 |

## 9. 领域、安全和契约不变量

### 9.1 领域实体

必须继续维护 `KnowledgeBase`、`Document`、`DocumentVersion`、`IngestionJob/Task`、
`ParsedDocument/ParsedBlock`、`ChunkRecord`、`IndexVersion/Record`、`RetrievalQuery/Result`、
`Citation`、`RetrievalTrace`、`AgentRun`、`Approval`、`BudgetUsage` 和长期记忆的不变量。

### 9.2 权限

```text
AuthorizationContext = tenant_id + actor_id + request_id
```

- tenant 是不可移除的第一隔离键。
- `private` 资源只有 owner 可读写。
- `tenant` 资源允许同 tenant 读取，写入仍受 owner/角色控制。
- Repository、对象 key、Queue、索引、Checkpoint、Memory 和 Trace 均 tenant-scoped。
- Tool 参数、请求体、URL 参数和模型输出不能覆盖可信身份。
- fallback、Agent、子图和高级检索不能放宽 ACL 或用户 Filter。

### 9.3 外部契约

以下均属于等价面：

- FastAPI path、method、请求/响应 Schema 和错误结构；
- 领域 DTO、状态枚举和稳定错误码；
- Queue envelope；
- 数据库与索引版本语义；
- Citation、Evidence、Retrieval Trace、Agent State；
- feature flag 默认值；
- 取消、重试、dead letter、恢复和幂等行为。

允许差异仅限内部目录、私有函数、Graph node 名称和非公开日志文本。其他差异必须经过 ADR
和显式迁移。

## 10. 三条真实主链路

### 10.1 离线入库链路

```mermaid
flowchart LR
    upload["上传并登记不可变版本"] --> outbox["Job 与 Transactional Outbox"]
    outbox --> compile["DocumentCompiler"]
    compile --> enrich["可选 Advanced Knowledge Build"]
    enrich --> embed["ModelRuntime Embedding"]
    embed --> staging["IndexProjection 写入 Staging"]
    staging --> validate["完整性与权限验证"]
    validate --> publish["LifecycleCoordinator CAS 发布"]
    publish --> active["激活新版本并退休旧版本"]
```

详细顺序：

1. API 在 PostgreSQL 中创建 `DocumentVersion`、`IngestionJob/Task` 和 Outbox 事件。
2. 对象存储写入 tenant-scoped 原始文件，并验证 size/SHA-256。
3. Outbox Dispatcher 将确定性 envelope 投递给 Redis/ARQ；Worker 重新从 PostgreSQL 加载权威状态。
4. `DocumentCompiler` 生成版本化 `ChunkManifest`，大型解析产物只保存到 Artifact Repository。
5. 按 feature flag 和 Profile 执行高级派生；关闭能力不得发起 Provider 调用。
6. `ModelRuntime` 执行 Embedding 治理，`IndexProjection` 写入不可见 staging generation。
7. 验证数量、checksum、schema、tenant、版本和抽样查询。
8. `LifecycleCoordinator` 以 fencing token 和 revision 执行 alias/index 提升及 PostgreSQL CAS。
9. 成功后激活新版本、退休旧版本；失败时旧活动版本继续服务。

每个不可逆步骤都必须支持幂等键、取消检查、结构化错误、有限重试和对账。若采用
`IngestionGraph`，Graph State 只保存上述业务实体与工件的 ID。

### 10.2 固定 RAG 链路

```mermaid
flowchart LR
    question["Question 与可信 AuthorizationContext"] --> understand["Query Understanding"]
    understand --> retrieve["AuthorizedRetrieval"]
    retrieve --> channels["BM25 与 Vector Channels"]
    channels --> rank["Fusion / Rerank / Expansion"]
    rank --> context["Context Selection 与 Evidence Gate"]
    context --> answer["EvidenceAwareRagChain"]
    answer --> validate["Citation Validation"]
    validate --> response["Answer + Sources + Trace"]
```

要求：

- BM25、Vector 和 Hybrid 使用同一硬权限过滤。
- 查询改写、跨语言和关键词扩展不能修改 tenant/ACL/用户 Filter。
- 召回前前置权限；返回前再次验证 PostgreSQL 活动版本和可见性。
- Evidence 不足时允许有限改写、降级或拒答，但必须保留 Trace。
- Citation 必须绑定真实 `document_version_id`、`chunk_id`、页码、bbox 或 source block。
- 简单 RAG 使用 Runnable；只有存在真实分支、循环或恢复收益时才建立 `FixedRagGraph`。

### 10.3 Agentic RAG 链路

```mermaid
flowchart LR
    request["Agent Request"] --> runtime["GovernedAgentRuntime"]
    runtime --> agentGraph["AgentGraph"]
    agentGraph --> route["Route / Plan"]
    route --> direct["Direct RAG"]
    route --> tools["Governed Tools"]
    direct --> retrieval["AuthorizedRetrieval"]
    tools --> retrieval
    tools --> hitl["Policy / Budget / HITL"]
    retrieval --> evidence["EvidenceAwareRagChain"]
    hitl --> evidence
    evidence --> result["Final Answer + Evidence + Trace"]
```

要求：

- `GovernedAgentRuntime` 必须包裹真实 `AgentGraph`。
- Knowledge Tool 内部调用同一个 `AuthorizedRetrieval`，不得复制检索 Implementation。
- 每次 Tool 调用依次经过 Registry、Schema、权限、风险、预算、超时、幂等、输出限制和脱敏。
- 高风险动作使用持久 Approval 与 LangGraph interrupt/resume。
- Checkpointer 保存 thread 执行状态；长期 Memory 跨 thread 保存且默认关闭。
- 恢复不重置预算，并重新校验身份、权限、Approval、资源状态和 TTL。
- CAP-32 多 Agent 继续 `deferred`，不能因使用 Subgraph 自动宣称完成。

## 11. 高级知识构建闭环

高级能力的正确接入点是基础 Chunk 之后、统一版本发布之前，但不同派生物可以按其依赖
在 Embedding 前后分支：

```text
ParsedDocument / Base Chunks
→ AdvancedArtifact build manifest
   ├── Keywords / Questions / Summary / Tags
   ├── Parent / Neighbor / TOC relations
   ├── Multi-vector representations
   ├── Multimodal artifacts
   ├── RAPTOR tree
   ├── GraphRAG graph/community artifacts
   └── Temporal artifacts
→ Embed required base and derived records
→ Write same staging generation
→ Validate same knowledge version
→ Activate or retire together
```

每个派生物至少包含：

```text
tenant_id
knowledge_base_id
document_id
document_version_id
source_chunk_ids
artifact_type / schema_version
generator_version
model_provider_id / model_version
build_profile
content_hash / checksum
```

在线检索必须显式定义如何召回、展开或回退这些派生物。无在线消费路径、损坏、过期、
版本不兼容或关闭的 manifest 必须安全回退到基础检索，并保持 Trace；不能建立无人消费的
旁路 Module。

## 12. Embedding 与模型治理

不能把成功调用 `embed_documents()` 视为 Embedding 能力完成。`ModelRuntime` 和入库
Implementation 必须共同覆盖：

- 单条与批处理模式；
- 并发和速率限制；
- 模型 tokenizer 长度检查、截断策略及告警；
- 标题或字段权重策略；
- Token、调用数、延迟和已知成本统计；
- 批次级局部重试、动态批大小和退避；
- 缓存、内容 hash 和幂等；
- 模型 ID、版本、维度、归一化和索引兼容；
- 模型切换后的新 `index_version` 构建、验证、切换和回滚。

真实 DeepSeek、BGE-M3、BGE Reranker、Vision 和 ASR 的质量只能由真实 Provider、固定
版本数据集和明确阈值验证，Fake/Stub 结果不能提升其状态。

## 13. 目标源码布局

以下是逻辑布局，不要求为了目录美观一次性移动文件；每次移动必须增加 Locality，并由
行为测试保护。

```text
src/ragflow_agent/
├── api/                         # FastAPI routes、公开 Schema、鉴权入口
├── bootstrap/                   # 依赖装配和进程启动
├── knowledge/
│   ├── domain/                  # 知识实体、值对象、状态机、错误
│   ├── ports/                   # Repository、UoW、Storage、Search、Model 等
│   ├── application/
│   │   ├── authorization/       # Authorization Module
│   │   ├── compilation/         # DocumentCompiler
│   │   ├── lifecycle/           # LifecycleCoordinator
│   │   ├── retrieval/           # AuthorizedRetrieval
│   │   ├── rag/                 # EvidenceAwareRagChain
│   │   └── advanced/            # AdvancedKnowledgeBuilder
│   ├── workflows/               # 条件式 Ingestion/FixedRAG/Advanced Graph
│   └── infrastructure/          # Parser、S3、ES、SQLAlchemy、Model Adapters
├── agent/
│   ├── domain/                  # AgentState、Approval、Budget、Memory、Trace
│   ├── ports/                   # Checkpoint、Memory、Tool、Run Repository
│   ├── application/             # GovernedAgentRuntime、Policy、HITL、Budget
│   ├── graphs/                  # AgentGraph
│   ├── tools/                   # KB、SQL、HTTP 等 Tool Adapters
│   └── infrastructure/          # Checkpointer、Store、SQL/HTTP、LangChain
├── worker/                      # ARQ Worker、Outbox、维护任务入口
├── evaluation/                  # 数据集、指标、parity 和 release gate
├── observability/               # 日志、指标、Trace Adapters
├── operations/                  # 备份、恢复、治理和发布验证
└── shared/                      # ID、时间和极少量稳定原语
```

## 14. CAP-01 至 CAP-43 目标归属

下表是自包含摘要；逐项证据路径、回滚状态和完整 Interface 以
[能力台账](./capability-parity.md)为准。表中的条件式 Graph 仅表示允许采用，不表示强制建立。

| CAP | 能力 | 当前状态 | 主要目标 Module | 阶段 | Graph |
|---|---|---|---|---|---|
| 01 | 多格式文档解析 | implemented | DocumentCompiler | R3 | 条件式 IngestionGraph |
| 02 | OCR 与版面分析 | implemented | DocumentCompiler | R3 | 条件式 IngestionGraph |
| 03 | 统一文档结构 | implemented | DocumentCompiler | R1/R3 | 条件式 IngestionGraph |
| 04 | 场景化 Chunk Method | implemented | DocumentCompiler | R3 | 条件式 IngestionGraph |
| 05 | Chunk 自动关键词 | experimental_off | AdvancedKnowledgeBuilder | R2/R8 | 条件式 AdvancedBuildGraph |
| 06 | Chunk 自动问题 | experimental_off | AdvancedKnowledgeBuilder | R2/R8 | 条件式 AdvancedBuildGraph |
| 07 | 摘要、标题与 TOC | mixed | DocumentCompiler / AdvancedKnowledgeBuilder | R3/R8 | 条件式 Ingestion/Advanced Graph |
| 08 | Embedding 与索引写入 | implemented | ModelRuntime / IndexProjection | R2/R5 | 条件式 IngestionGraph |
| 09 | 全文检索 | implemented | AuthorizedRetrieval | R6 | 无 Graph |
| 10 | 向量检索 | implemented | ModelRuntime / AuthorizedRetrieval | R2/R6 | 无 Graph |
| 11 | 混合检索 | implemented | AuthorizedRetrieval | R6 | 无 Graph |
| 12 | 查询改写与独立问题生成 | implemented | ModelRuntime / AuthorizedRetrieval | R2/R6 | 无独立 RetrievalGraph |
| 13 | 跨语言查询 | implemented | ModelRuntime / AuthorizedRetrieval | R2/R6 | 无独立 RetrievalGraph |
| 14 | 关键词扩展 | implemented | ModelRuntime / AuthorizedRetrieval | R2/R6 | 无独立 RetrievalGraph |
| 15 | 元数据过滤 | implemented | AuthorizedRetrieval | R6 | 无 Graph |
| 16 | 权限过滤 | implemented | Authorization Module | R1/R6/R7/R10 | AgentGraph 调用 |
| 17 | 空结果降级 | implemented | AuthorizedRetrieval | R6 | 无独立 RetrievalGraph |
| 18 | 候选清理与去重 | implemented | AuthorizedRetrieval | R6 | 无 Graph |
| 19 | Reranker | implemented | ModelRuntime / AuthorizedRetrieval | R2/R6 | 无 Graph |
| 20 | 分数融合、阈值与 TopK/TopN | implemented | AuthorizedRetrieval | R6 | 无 Graph |
| 21 | 引用与来源定位 | implemented | Evidence Module | R6/R7 | 条件式 FixedRagGraph / AgentGraph |
| 22 | Retrieval Trace | implemented | Evidence Module | R6/R9 | 条件式 FixedRagGraph / AgentGraph |
| 23 | 文档上传与解析任务 | implemented | Ingestion Module | R5/R9 | 条件式 IngestionGraph |
| 24 | 文档更新与重新解析 | implemented | LifecycleCoordinator | R4 | 无 LifecycleGraph |
| 25 | 文档删除与索引同步 | implemented | LifecycleCoordinator | R4 | 无 LifecycleGraph |
| 26 | 任务重试、取消与幂等 | implemented | LifecycleCoordinator / Ingestion Module | R4/R5 | 条件式 IngestionGraph |
| 27 | 固定 RAG 问答 | implemented | EvidenceAwareRagChain | R2/R7 | 条件式 FixedRagGraph |
| 28 | KnowledgeBaseTool | implemented | GovernedAgentRuntime | R2/R7 | AgentGraph |
| 29 | LangGraph 状态、路由与循环 | implemented | GovernedAgentRuntime | R7 | AgentGraph |
| 30 | Checkpoint 与运行恢复 | implemented | GovernedAgentRuntime | R7 | AgentGraph |
| 31 | Human-in-the-loop | implemented | GovernedAgentRuntime | R7 | AgentGraph |
| 32 | 多 Agent 协作 | deferred | GovernedAgentRuntime | R7 | 继续 deferred |
| 33 | GraphRAG | experimental_off | AdvancedKnowledgeBuilder | R8 | 条件式 AdvancedBuildGraph |
| 34 | RAPTOR | experimental_off | AdvancedKnowledgeBuilder | R8 | 条件式 AdvancedBuildGraph |
| 35 | 多模态 RAG | experimental_off | DocumentCompiler / AdvancedKnowledgeBuilder | R3/R8 | 条件式 Ingestion/Advanced Graph |
| 36 | 模型注册与调用 | implemented | ModelRuntime | R2 | 无 Graph |
| 37 | FastAPI 服务接口 | implemented | Entrypoint Module | R9 | 无 Graph |
| 38 | 后台任务与 Ingestion 执行 | implemented | Ingestion Module | R5/R9 | 条件式 IngestionGraph |
| 39 | 评测与回归门禁 | implemented | EvaluationGate | R0/R10 | 全链路验证 |
| 40 | 日志、指标与链路追踪 | implemented | Observability Module | R9 | 全链路接入 |
| 41 | 权限与安全 | implemented | Authorization / GovernedAgentRuntime | R1/R6/R7/R10 | 全链路门禁 |
| 42 | 生产部署、备份与恢复 | implemented | Operations Module | R9/R10 | 无 LifecycleGraph |
| 43 | 时序 RAG | experimental_off | AdvancedKnowledgeBuilder | R8 | 条件式 AdvancedBuildGraph |

## 15. R0 至 R10 总路线图

| 阶段 | 状态 | 目标 | 主要 CAP | 核心出口 |
|---|---|---|---|---|
| R0 | 已完成 | 冻结能力、契约和验证基线 | 01–43 | 台账、快照、校验和现有门禁通过 |
| R1 | 已完成 | 建立 Deep Module Seam 和迁移骨架 | 全局 | 调用图/依赖图分离，tenant/KB 路由无行为变化 |
| R2 | 未开始 | 统一 ModelRuntime | 05–08、10、12–14、19、27–28、36 | 模型、Embedding、Prompt 和结构化输出契约通过 |
| R3 | 未开始 | 建立 DocumentCompiler | 01–07、35 解析部分 | 八格式、OCR、九策略、稳定来源黄金输出等价 |
| R4 | 未开始 | 先深化 LifecycleCoordinator | 24–26 | 发布、回滚、删除、重建和对账故障门禁通过 |
| R5 | 未开始 | 建立 Ingestion Workflow | 08、23、26、38 | 幂等、取消、重试、恢复和候选发布通过 |
| R6 | 未开始 | 深化 AuthorizedRetrieval | 09–22 | 候选、排序、权限、Citation、Trace 和质量等价 |
| R7 | 未开始 | 迁移 Fixed RAG 与 AgentGraph | 27–32 | RAG、Tool、Checkpoint、HITL、Memory、Budget 等价 |
| R8 | 未开始 | 高级知识构建进入版本闭环 | 05–07、33–35、43 | manifest、在线消费、fallback、默认关闭等价 |
| R9 | 未开始 | 入口、Worker、观测和部署装配 | 37、38、40、42 | 隔离部署、迁移、恢复、观测门禁通过 |
| R10 | 未开始 | 全量等价、切换和退役 | 39、41、全体 | 43 项签收、回滚演练、旧 Implementation 退役 |

## 16. 分阶段实施方案

### R0：能力与契约基线

**状态：已完成。**

已完成内容：

1. 冻结 CAP-01 至 CAP-43 的名称、状态、当前 Interface、目标归属和证据组。
2. 冻结 OpenAPI、领域、权限、生命周期、检索、Citation、Trace 和 Agent 契约。
3. 生成机器基线报告与 OpenAPI 快照。
4. 建立 `check_refactor_baseline.py` 和持续回归测试。
5. 固定版本化评测数据的 LF 字节语义。

出口证据：315 passed、19 skipped；Ruff/mypy 通过；22 条 OpenAPI 路径；唯一 Alembic
head `20260801_0006`。19 项 skip 不代表真实后端验证通过。

### R1：Deep Module Seam 与迁移骨架

**目标：**只建立可替换路径，不改变业务行为。

任务：

1. 更新旧目标架构文档，分别绘制运行时调用图和源码依赖图。
2. 冻结七个 Deep Module 的外部 Interface、错误、不变量和性能责任。
3. 建立按 tenant/KnowledgeBase 控制的实现选择器，读取路径支持 shadow/canary。
4. 写路径保证每个 KnowledgeBase 任一时刻只有一个活动 writer。
5. 建立新旧 Implementation 的统一 Trace correlation 和差异报告，影子结果不重复写权威 Trace。
6. 加入 import 规则，禁止 Domain 依赖框架或具体 SDK。
7. 为每个 Seam 建立 contract fake；只有出现第二种真实 Implementation 时才固化公共 Adapter Seam。

出口：默认仍走旧实现；公开契约和数据库无变化；跨 tenant 负向测试通过；路由可回滚；
调用图和依赖图不存在表面双向循环。

### R2：ModelRuntime

**目标：**所有模型能力通过统一治理入口，不保留各模块私建客户端。

任务：

1. 定义 Chat、Embedding、Rerank、Vision 和 Structured Output 的项目 Model Ports。
2. 用 LangChain Adapter 实现 Provider 选择、Prompt、Runnable 和结构化输出。
3. 统一模型版本、超时、重试、限流、usage、成本、Trace 和敏感信息规则。
4. 迁移 Query Transform、Embedding、Reranker、固定 RAG 和 Agent Planner。
5. 保留 deterministic Fake Provider，增加真实 Provider 的隔离验证入口但不提交密钥。
6. 对 Embedding 维度、token 截断、批处理、动态批次、局部重试和缓存建立契约。

出口：所有主链路的模型创建点可审计；Fake/真实 Adapter 使用同一 Interface；模型错误、
usage、预算和 Trace 等价；真实未验证状态未提升。

### R3：DocumentCompiler

**目标：**把文档版本稳定编译为 `ChunkManifest`。

任务：

1. 外部 Interface 固定为 DocumentVersion/Profile 到 ChunkManifest。
2. 内部收敛 Loader、Parser Registry、OCR/Vision、Normalize、Scenario Chunk 和来源映射。
3. 简单格式可使用 LangChain Loader/Splitter Adapter；复杂 PDF/OCR/表格继续自研。
4. 保留八格式、九种 Chunk 策略、`sha256-v1/v2` 稳定 ID、页码、bbox 和 source block。
5. 大型 ParsedDocument/OCR 工件写 Artifact Repository，调用方只持有引用。
6. 建立所有格式和策略的 golden、错误、资源上限和安全测试。

出口：现有黄金输出和来源语义等价；DocumentCompiler 没有承担 Embedding、索引或发布；
内部阶段可独立测试但没有泄漏为宽外部 Interface。

### R4：LifecycleCoordinator

**目标：**先稳定业务权威状态，再改入库编排。

任务：

1. 统一 update、reparse、publish、rollback、delete、restore、rebuild、reconcile 命令。
2. 收敛 UoW、operation fingerprint、CAS/revision、fencing、Outbox 和补偿。
3. 固化 staging generation、完整性验证、alias 切换和不明确结果收敛。
4. 保留软删除、恢复、保留期、物理清理和批量隔离语义。
5. 保证生命周期 Module 不依赖 Graph；Graph 只能调用该 Interface。
6. 建立跨 PostgreSQL/MinIO/Elasticsearch 故障注入与对账测试。

出口：更新失败不影响旧版本；删除立即不可见；发布和回滚幂等；故障最终收敛；无
`LifecycleGraph`。

### R5：Ingestion Workflow

**目标：**在 LifecycleCoordinator 之上完成可恢复入库。

任务：

1. 组合 load、compile、advanced build、embed、stage、validate、publish、finalize。
2. 每一步使用稳定 idempotency key，并在不可逆操作前检查取消和 fencing。
3. Graph 状态只保存 ID、stage、manifest refs、attempt 和错误摘要。
4. 评估普通确定性 Workflow 与 `IngestionGraph`；只有持久恢复收益充分时采用 Graph。
5. 保留 Redis/ARQ 至少一次投递、Outbox、dead letter 和 Worker ACK 语义。
6. 覆盖进程中断、节点重放、重复消息、部分批次失败和恢复测试。

出口：同一 Job 重放不重复发布；进度单调；取消、重试、dead letter 和恢复等价；大型
内容不进入 Checkpoint。

### R6：AuthorizedRetrieval

**目标：**形成唯一、确定性、授权优先的检索 Deep Module。

任务：

1. 收敛查询理解、改写、跨语言、关键词、Filter AST 和 Retrieval Policy。
2. 收敛中文全文查询、BM25、Vector、并行通道、RRF 和 Reranker。
3. 收敛 Parent、TOC、Neighbor 展开、清理、去重、阈值、TopK/TopN 和 context budget。
4. 保持召回前硬权限与返回前 PostgreSQL 活动版本复核。
5. 统一 Citation 与内容最小化 Retrieval Trace。
6. 为 LangChain 提供窄 Runnable/BaseRetriever Adapter，但领域返回仍是 `RetrievalResult`。
7. 用影子查询比较候选 ID、排名、score breakdown、Citation、fallback 和 Trace。

出口：固定 RAG 与 Knowledge Tool 使用同一个 Interface；检索质量和安全门禁达到基线；
无 `RetrievalGraph`。

### R7：Fixed RAG 与 Governed Agent Runtime

**目标：**统一回答证据语义，并深化现有真实 AgentGraph。

任务：

1. 建立 `EvidenceAwareRagChain`，固定回答、Citation、Evidence、usage 和拒答语义。
2. 简单固定 RAG 使用 Runnable；经证据证明后才建立条件式 `FixedRagGraph`。
3. 保持 `GovernedAgentRuntime → AgentGraph → Tools/Deep Modules` 调用方向。
4. 统一 Checkpointer、长期 Memory、Tool Registry、Policy、Budget、HITL 和 Trace 装配。
5. 减少 State 的 dict 往返，使用版本化类型 State/reducer，同时保持旧 Checkpoint 兼容迁移。
6. Tool 副作用建立幂等查询、Approval 绑定、输出限制和 resume 重放测试。
7. 多 Agent 保持 deferred，不实施无业务场景的 Subgraph。

出口：直接/Tool RAG 等价；Checkpoint 恢复、HITL、Memory、Budget 和 Trace 门禁通过；
Agent canary 可按 tenant 回滚。

### R8：Advanced Knowledge Build

**目标：**把高级能力纳入同一知识版本构建和在线消费闭环。

任务：

1. 定义统一 `AdvancedArtifactManifest` 和构建 Profile。
2. 接入关键词、问题、摘要、Parent/Neighbor/TOC 和多向量派生物。
3. GraphRAG、RAPTOR、多模态和时序算法保持独立 Adapter。
4. 复杂、多阶段构建才使用 `AdvancedBuildGraph`。
5. 派生物与基础 Chunk 写入相同 staging generation，并共同激活/退休。
6. 在线检索实现明确消费、兼容检查和基础检索 fallback。
7. 继续默认关闭；真实 Provider 和质量收益不足时保持 no-go。

出口：无孤立派生 Module；manifest 损坏、关闭或旧版本安全回退；当前 experimental/off
状态、预算和安全语义等价。

### R9：入口、Worker、观测和部署装配

**目标：**让新 Implementation 成为可运行、可观测、可恢复的候选路径。

任务：

1. FastAPI、Worker、Scheduler 只调用 Application Facade/Runtime。
2. 更新依赖装配、配置、健康检查和 feature routing。
3. 统一低基数日志、Metrics、OTel Trace 和 correlation ID。
4. 保持模型、Secret、Checkpoint、Memory、Queue 和对象存储的 tenant scope。
5. 验证 Alembic、Checkpoint setup、Docker、Compose、备份恢复和索引重建。
6. 在隔离环境执行 tenant/KB canary、容量短测和故障演练。

出口：本地/自有云部署和恢复门禁通过；旧路径仍处于可回滚窗口；观测后端失败不改变
业务结果。

### R10：全量等价、切换和退役

**目标：**完成 43 项签收并安全删除旧 Implementation。

任务：

1. 按能力台账逐项验证 43 项状态、契约、证据、允许差异和回滚。
2. 重跑所有 unit、contract、golden、integration、fault、E2E、evaluation、performance 和 security 门禁。
3. 完成 shadow、tenant canary、KB writer cutover、生命周期故障演练和 Agent canary。
4. 检查 OpenAPI、数据库、索引、Citation、Trace、Agent State 和 feature flag 漂移。
5. 记录真实 Provider、范围外和长期运行未验证项，不伪造完成。
6. 在回滚窗口结束后删除旧 Implementation、旧路由和迁移兼容代码。
7. 更新 ADR、运维手册、发布报告和最终能力台账。

出口：43 项全部签收；没有双 writer；回滚演练成功；旧 Implementation 通过删除测试；
只有此时才能声明框架等价重构完成。

## 17. 测试与验收矩阵

| 层级 | 验证内容 |
|---|---|
| Unit | Domain 不变量、纯策略、预算、状态转换、ID 和错误分类 |
| Contract | 每个 Deep Module Interface、Port、Adapter、公开 Schema |
| Golden | Parser、OCR、Chunk、来源坐标、Prompt/回答和 Citation |
| Integration | PostgreSQL、Redis、MinIO、Elasticsearch、Checkpointer、Provider Adapter |
| Fault | Outbox、重复消息、超时、partial failure、CAS 冲突、恢复和 node replay |
| E2E | 离线入库、固定 RAG、Agentic RAG、生命周期、部署和恢复 |
| Evaluation | Retrieval、回答、Citation、Agent、Advanced RAG 和安全数据集 |
| Performance | 批处理、检索延迟、队列积压、Graph state/checkpoint 增长和成本 |
| Security | tenant/ACL、Tool、SQL、SSRF、Secret、Prompt/Trace/Checkpoint 最小化 |
| Parity | 新旧候选、状态、错误、Trace、Citation、OpenAPI 和 feature flag 对比 |

每阶段至少执行：

```powershell
uv lock --check
uv pip check
uv run ruff check .
uv run mypy src/ragflow_agent tests
uv run pytest
uv run python scripts/check_refactor_baseline.py
```

涉及数据库、API、Worker、容器或真实后端时，必须追加 Alembic 往返、bootstrap、Compose、
隔离后端、故障注入、备份恢复和相关评测。未执行的验证不得标记通过。

## 18. 迁移、切换与回滚

### 18.1 状态

```text
baseline_frozen
→ shadow_verified
→ canary
→ cut_over
→ rollback_window
→ retired
```

### 18.2 固定顺序

```text
baseline
→ shadow read
→ tenant canary
→ knowledge-base writer cutover
→ lifecycle fault drill
→ agent canary
→ full cutover
→ rollback window
→ old implementation retirement
```

### 18.3 纪律

- 读取路径可以新旧双跑，但只能返回一份用户结果、写一份权威业务 Trace。
- 写路径按 KnowledgeBase 选择唯一 writer，禁止新旧双写。
- 路由选择由服务端配置确定，不能由客户端请求或模型输出覆盖。
- shadow 差异必须比较稳定 ID、候选、排序、Citation、Trace、状态和错误，而不只比较文本答案。
- 数据迁移优先使用 expand → backfill → verify → switch → contract。
- Checkpointer schema 与业务 Alembic schema 分开管理。
- 索引切换使用 generation/staging/alias；失败或结果不明确时读取实际 alias 和 PostgreSQL 状态收敛。
- 回滚不得恢复已删除或无权限内容，不得重置预算或重复 Tool 副作用。

## 19. 主要风险与控制

| 风险 | 控制 |
|---|---|
| 框架迁移导致契约漂移 | R0 快照、OpenAPI hash、黄金测试和逐 CAP parity |
| Checkpoint 被当作业务事务 | PostgreSQL 权威；Checkpoint 只存最小执行状态 |
| Graph replay 重复副作用 | 幂等键、fencing、Outbox、Tool 结果查询和恢复测试 |
| 浅 Graph/Module 增加复杂度 | 仅在真实分支/循环/恢复收益存在时建 Graph；执行 deletion test |
| 新旧写入造成状态分叉 | 每 KB 单 writer；禁止双写 |
| 高级派生物成为旁路 | 同一 version/manifest/staging/activation/retirement |
| 模型客户端和成本治理分散 | 统一 ModelRuntime 和 Model Ports |
| ACL 在 fallback/Agent 中丢失 | 前置硬过滤、返回前二次校验和负向测试 |
| 大型 State 导致 Checkpoint 膨胀 | State 只存 ID 和 artifact refs；监控大小和增长 |
| 过早删除旧实现 | shadow、canary、故障演练和回滚窗口完成后再退役 |

## 20. 完整完成标准

只有同时满足以下条件，R10 才能宣布完成：

- [ ] CAP-01 至 CAP-43 全部有签收结果；状态未被无依据提升。
- [ ] 公开 HTTP、领域 DTO、错误、队列、数据库、索引、Citation、Trace 和 Agent State 兼容。
- [ ] Domain 不依赖 LangChain、LangGraph、FastAPI、SQLAlchemy、Elasticsearch SDK。
- [ ] Adapter 明确实现项目 Port，Bootstrap 是唯一装配入口。
- [ ] `ModelRuntime` 被全部需要模型的真实主链路调用。
- [ ] `DocumentCompiler` 保持深 Interface，解析和 Chunk 等价。
- [ ] `LifecycleCoordinator` 独立保持业务权威状态，无 `LifecycleGraph`。
- [ ] 固定 RAG 与 Knowledge Tool 共用 `AuthorizedRetrieval`，无 `RetrievalGraph`。
- [ ] `GovernedAgentRuntime` 包裹真实 `AgentGraph`，Checkpointer 与长期 Memory 分离。
- [ ] 高级派生物进入同一版本构建、在线消费、激活和退休闭环。
- [ ] 三条主链路可运行并产生完整、最小化且 tenant-scoped 的 Trace。
- [ ] 全量质量、安全、故障、恢复、性能和发布门禁通过。
- [ ] 全量切换和回滚演练完成，没有新旧双 writer。
- [ ] 回滚窗口结束后旧 Implementation、旧路由和无用兼容层已删除。
- [ ] 没有只创建目录、Interface 或空 Graph node 就标记完成的能力。

## 21. 当前基线证据和明确限制

### 21.1 R0 证据

| 项目 | 结果 |
|---|---|
| 能力 | 43：35 implemented、6 experimental_off、1 mixed、1 deferred |
| pytest | 315 passed、19 skipped |
| mypy | 410 个源文件通过 |
| 依赖 | 162 个包兼容 |
| OpenAPI | 22 条路径 |
| OpenAPI SHA-256 | `3b8a5db4ae03c889cc87c4c535e3aaaf1bc5801bfec1e437a3ce95219eb2e459` |
| Alembic head | `20260801_0006` |
| Phase 09/10 数据集 | 各 5 个文件 hash 有效 |
| 发布结论 | `local_or_self_managed_ready` |

### 21.2 不能被重构掩盖的限制

- CAP-32 多 Agent 继续 `deferred`。
- CAP-05～07、CAP-33～35、CAP-43 相关能力保持 experimental/off/no-go。
- DeepSeek、BGE-M3、BGE Reranker、Vision 和 ASR 的真实质量未验证。
- Phase 09 高级能力证据来自 deterministic fake，不能代表真实 Provider 效果。
- 企业 IdP、复杂 RBAC、代表性业务质量、长期 SLO、ARM64、Kubernetes 和 UI 未完成。
- 跨进程高并发、长期 Worker kill/lease 混沌、生产 SQL/API 和高风险写 Tool 未验证。
- 19 项本地条件 skip 不代表真实 PostgreSQL/Redis/MinIO/Elasticsearch/Tesseract 已验证。

## 22. 维护规则

1. 本文是目标架构和实施蓝图，不覆盖能力台账的逐项状态。
2. 架构职责、Graph 使用边界或数据权威变化必须先更新 ADR。
3. 每完成一个 R 阶段，同步本文、路线图、能力台账、阶段记录和机器报告。
4. 新能力必须获得 CAP 编号或明确范围外状态，不能成为无归属实现。
5. 任何 Graph 必须证明其分支、循环、持久化、HITL 或恢复价值。
6. 任何新公共 Seam 必须有至少两种真实 Adapter，或记录为何现在必须预留。
7. 删除旧 Implementation 前必须通过 deletion test：复杂度不能重新散落到调用者。
