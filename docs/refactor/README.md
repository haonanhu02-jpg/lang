---
document_id: FRAMEWORK-REFACTOR-INDEX
status: active
last_updated_at: "2026-08-13"
current_stage: R0-R1 completed; R2 not started
---

# LangChain 与 LangGraph 等价重构

本目录记录 Phase 00 至 Phase 10 完成后的新一轮框架重构。它不是 Phase 11，
也不追溯修改旧阶段的实现和验收事实。

R0 已于 2026-08-04 完成，R1 已于 2026-08-13 完成；R2 尚未开始。

目标是在完整保留当前能力、权限、生命周期、Citation、Trace、Agent 治理和
生产运行语义的前提下，以 LangChain 提供标准能力，以 LangGraph 提供工作流
运行时，并将必须自研的知识领域能力深化为少数高 Leverage、高 Locality 的 Module。

## 文档入口

- [最新版目标架构与完整实施方案](./target-architecture-and-implementation-plan.md)
- [重构路线图](./roadmap.md)
- [R0 能力与契约基线](./phases/r0-capability-baseline.md)
- [R1 Deep Module Seam 与迁移骨架](./phases/r1-deep-module-seams.md)
- [R1 机器验证报告](../../reports/refactor-r1/verification.json)
- [CAP-01 至 CAP-43 等价迁移台账](./capability-parity.md)
- [契约基线](./contract-baseline.md)
- [ADR-027](../07-decisions-and-risks.md#adr-027langchainlanggraph-完整能力等价重构)

## 状态语义

- `baseline_frozen`：R0 已冻结当前行为和证据，尚未迁移 Implementation。
- `shadow_verified`：新旧读取路径双跑且等价门禁通过。
- `canary`：按 tenant/KnowledgeBase 小范围接管。
- `cut_over`：新 Implementation 成为唯一活动路径，旧路径仍在回滚窗口内。
- `retired`：回滚窗口结束，旧 Implementation 已删除。

`experimental_off`、`deferred` 和 `provider_unverified` 是需要保留的事实，不能在
重构过程中自动提升为已启用、已实现或真实质量已验证。

## 编号规则

- 重构阶段使用 `R0` 至 `R10`。
- 阶段任务使用 `FR-Rx-Tyy`。
- 原 `P00-*` 至 `P10-*` 只表示已经归档的旧阶段任务。
