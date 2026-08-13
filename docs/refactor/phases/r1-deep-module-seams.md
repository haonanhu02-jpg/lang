---
document_id: FRAMEWORK-REFACTOR-R1
status: completed
last_updated_at: "2026-08-13"
depends_on: FRAMEWORK-REFACTOR-R0
---

# R1：Deep Module Seam 与迁移骨架

## 1. 目标与范围

R1 只建立可替换路径，不迁移 R2 至 R10 的业务 Implementation，不改变 HTTP、数据库、
索引、队列、Citation、Trace 或 feature flag 默认语义。默认运行路径必须继续执行现有
legacy Implementation。

## 2. 任务状态

| 任务 | 内容 | 状态 |
|---|---|---|
| FR-R1-T01 | 复审 R0、ADR-027、回滚、tenant/KnowledgeBase 路由 | 已完成 |
| FR-R1-T02 | 冻结七个 Deep Module Interface、错误、不变量和性能责任 | 已完成 |
| FR-R1-T03 | 建立 tenant/KnowledgeBase 实现路由和默认 legacy 配置 | 已完成 |
| FR-R1-T04 | 建立读取 shadow/canary 骨架与 fail-closed candidate 路由 | 已完成 |
| FR-R1-T05 | 保证写路径任一时刻只有一个 selected writer | 已完成 |
| FR-R1-T06 | 建立统一 correlation 和内容最小化 shadow 差异遥测 | 已完成 |
| FR-R1-T07 | 建立 Domain/Ports 依赖方向门禁和 CI 检查 | 已完成 |
| FR-R1-T08 | 为七个 Seam 建立 contract fake | 已完成 |
| FR-R1-T09 | 更新运行时调用图和源码依赖图 | 已完成 |
| FR-R1-T10 | 执行专项、全量与 R0 回归门禁并完成出口审查 | 已完成 |

## 3. 实现

### 3.1 Deep Module Interface

`src/ragflow_agent/refactor/interfaces.py` 冻结七个 Module 的：

- operation 集；
- 调用者必须遵守的不变量；
- 稳定错误族；
- Module 自己承担的性能和资源责任。

R1 不提前定义 R2 至 R8 的最终领域 DTO；各阶段只能在保持这些调用者可见义务的前提下
深化 Interface。

### 3.2 路由和单 writer

`ImplementationRouter` 使用可信 `AuthorizationContext.tenant_id` 和服务端配置的
KnowledgeBase rule 决策：

| mode | 用户可见 read | shadow | writer |
|---|---|---|---|
| `legacy` | legacy | 无 | legacy |
| `shadow` | legacy | candidate | legacy |
| `canary` | candidate | 无 | legacy |
| `cutover` | candidate | 无 | candidate |

`canary` 只表示 read candidate；写入必须到 `cutover` 才能切换。这样同一 KnowledgeBase
任一时刻只有一个 selected writer。跨多个 KnowledgeBase 的请求如果命中不同 mode，
路由 fail closed，禁止将不同 Implementation 结果静默拼接。

当前只有 `AuthorizedRetrieval` 接入真实路由 Seam；candidate 尚未安装，误开
`canary/cutover` 会显式抛出 `CandidateImplementationUnavailable`。默认配置为
`legacy`，因此现有行为不变。

### 3.3 Shadow 约束

- 主路径只返回一份用户结果并保留原权威 Retrieval Trace；
- shadow Adapter 必须显式声明 `shadow_safe=True`，不得写权威 Trace 或业务状态；
- shadow 受服务端 `shadow_timeout_seconds` 限制，超时只产生差异遥测；
- 差异报告只保存 ID、状态、候选来源/排名摘要和 SHA-256，不保存查询正文、Chunk 内容或
  完整 Citation quote；
- shadow 执行或遥测失败不得替换 primary 结果。

### 3.4 依赖方向

`scripts/check_architecture_dependencies.py` 禁止 Domain 导入框架、基础设施、Runtime 或
R1 迁移 Module，并禁止 Ports 新增同类依赖。已有
`agent/ports/checkpoint.py → LangChain/LangGraph` 是显式登记的唯一历史 Port 例外；它在
R7 AgentGraph 收敛时处理，不因 R1 偷跑 Agent 迁移。

## 4. 回滚

1. `RAGFLOW_AGENT_REFACTOR__DEFAULT_MODE=legacy` 且清空 `routes`，立即恢复全局 legacy。
2. 更细粒度回滚可将对应 tenant/KnowledgeBase rule 改为 `legacy`。
3. R1 没有数据库迁移、索引 schema 或业务数据写入，因此无需数据回滚。
4. 若路由 Module 自身产生异常，可从 `knowledge/runtime.py` 移除
   `RoutedAuthorizedRetrieval` 包装，恢复 `KnowledgeQueryService → OnlineRetrievalService`。
5. shadow 遥测不是权威业务 Trace，删除其日志不影响业务恢复。

## 5. 出口门禁

- [x] 默认仍走 legacy Implementation。
- [x] tenant/KnowledgeBase 路由由可信上下文和服务端配置决定。
- [x] 写路由不支持 shadow 或双 writer。
- [x] candidate 未安装时 fail closed。
- [x] Domain 不依赖框架或具体 SDK；Port 历史例外被精确冻结。
- [x] 运行时调用图和源码依赖图已分离。
- [x] 无数据库迁移、公开 HTTP 契约或 OpenAPI 变化。
- [x] Ruff、strict mypy、完整 pytest、R0 baseline 和 bootstrap 全量通过。

## 6. 验证记录

| 验证 | 结果 |
|---|---|
| `ruff check .` | 通过 |
| strict mypy | 通过；420 个源文件无问题 |
| 完整 pytest | 通过；337 passed、19 skipped |
| R1 专项测试 | 通过；22 项 R1 测试包含 Interface、路由、shadow、单 writer 和依赖门禁 |
| R0 baseline | 通过；43 项能力、22 条 OpenAPI 路径，OpenAPI SHA-256 未变化 |
| Architecture dependency | 通过；Domain 无框架依赖，Port 历史例外集合无漂移 |
| API/Worker bootstrap | 通过；未增加公开路径 |

机器可读结果见 [`reports/refactor-r1/verification.json`](../../../reports/refactor-r1/verification.json)。

19 项 skip 与 R0 相同，均由本机未配置真实 PostgreSQL、Redis、Elasticsearch、S3、
Tesseract 或完整真实后端环境导致，不表示对应真实后端已验证。

## 7. 出口结论

R1 于 2026-08-13 完成。默认 legacy、公开契约、数据库和业务 Trace 语义保持不变；
R2 尚未开始。R2 只能在本阶段共享 Router 和七个 Interface 的基础上建立
`ModelRuntime`，不得提前切换其他 Module。
