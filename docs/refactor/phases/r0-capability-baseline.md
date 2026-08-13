---
document_id: FRAMEWORK-REFACTOR-R0
status: completed
last_updated_at: "2026-08-04"
baseline_commit: "ce74c58e664275ff239bcbb8c841771bc4649557"
---

# R0：完整能力与契约基线

## 1. 目标

冻结 CAP-01 至 CAP-43、公开契约、数据语义和当前验证证据，为 R1 至 R10 提供
可执行的等价门禁。R0 不改变业务 Implementation、数据库迁移、HTTP 行为或 feature
flag 默认值。

## 2. 任务

| 任务 | 内容 | 状态 |
|---|---|---|
| FR-R0-T01 | 确认 Git、HEAD、范围和新一轮编号 | 已完成 |
| FR-R0-T02 | 形成 R0～R10 路线图并接受 ADR-027 | 已完成 |
| FR-R0-T03 | 建立 CAP-01～CAP-43 等价迁移台账 | 已完成 |
| FR-R0-T04 | 冻结 HTTP、领域、生命周期、检索、Agent 和数据契约 | 已完成 |
| FR-R0-T05 | 建立机器可读 OpenAPI 与仓库基线报告 | 已完成 |
| FR-R0-T06 | 建立能力连续性和证据路径校验工具 | 已完成 |
| FR-R0-T07 | 重跑 lint、类型、测试、数据集、评测和启动检查 | 已完成 |
| FR-R0-T08 | 执行 R0 出口审查并同步主文档 | 已完成 |

## 3. 已发现的基线问题

首次在 Windows `core.autocrlf=true` checkout 执行全套测试时，版本化 JSONL 数据被
检出为 CRLF，导致 manifest SHA-256 校验失败。结果为 `309 passed, 19 skipped,
3 failed`；三项失败均由 phase09/phase10 数据集 hash 不匹配触发。

R0 增加 `.gitattributes`，强制版本化 JSON/JSONL 使用 LF。数据语义和 manifest hash
不变；修复后的实际结果在第 5 节记录。

## 4. 退出门禁

1. CAP-01 至 CAP-43 连续、无重复、名称与原能力矩阵一致。
2. 每项能力都有当前 Module/Interface、保留模式、目标阶段、目标 Module/Graph 和证据组。
3. HTTP、领域 DTO、错误、状态机、Queue、数据库、索引、Citation、Trace 和 Agent State
   有明确基线。
4. 当前 `experimental_off`、`deferred` 和真实 Provider 未验证状态未被提升。
5. OpenAPI 和机器基线报告可重复生成。
6. Ruff、strict mypy、pytest、数据集校验、确定性评测、治理扫描和 bootstrap 通过。
7. R0 没有修改业务源码、迁移或默认 feature flag。

## 5. 实际验证

| 验证 | 结果 |
|---|---|
| `uv lock --check`、`uv pip check` | 通过；锁文件可解析，162 个包兼容 |
| `uv run ruff check .` | 通过 |
| `uv run mypy src/ragflow_agent tests` | 通过；410 个源文件无问题 |
| `uv run pytest -q` | 通过；315 passed，19 skipped |
| R0 基线校验 | 通过；43 项能力、22 条 OpenAPI 路径，OpenAPI SHA-256 为 `3b8a5db4ae03c889cc87c4c535e3aaaf1bc5801bfec1e437a3ce95219eb2e459` |
| phase09/phase10 数据集 | 通过；各 5 个版本化文件 hash 有效 |
| phase09 高级能力评测 | 通过；安全违规为 0，仍保持真实 Provider 未验证与 `no-go` |
| phase10 评测/治理/发布 | 通过；release gate 无失败，`production_exit=local_or_self_managed_ready` |
| Secret hygiene、治理扫描 | 通过 |
| Alembic、API/Worker bootstrap | 通过；唯一 head 为 `20260801_0006` |
| 开发/生产 Compose 配置 | 通过；使用仓库 CI 规定的非敏感测试变量完成插值 |

19 项跳过均为本机未提供真实 PostgreSQL、Redis、Elasticsearch、S3、Tesseract 或
完整隔离环境时的既有条件跳过，不被记作真实后端验证通过；CI 中的隔离后端门禁保持不变。

## 6. 出口结论

第 4 节七项门禁全部满足，R0 于 2026-08-04 完成：

- CAP-01 至 CAP-43 连续冻结，其中 35 项 `implemented`、6 项 `experimental_off`、
  1 项 `mixed`、1 项 `deferred`；全部迁移状态为 `baseline_frozen`。
- 未修改 `src/ragflow_agent`、数据库迁移或 feature flag 默认值。
- Windows 换行修复只保证版本化评测数据的字节可重复性，不改变数据语义。
- R1 尚未开始；进入 R1 前必须按本基线复审 Seam、回滚和 tenant/KB 路由设计。
