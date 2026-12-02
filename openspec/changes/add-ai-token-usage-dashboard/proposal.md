# Proposal

## Why

项目已接通大模型对话与 Embedding，但缺少 token 计量与费用可见性，运维无法回答「今天花了多少、谁最费、哪个模型最贵」。需要先补齐用量统计与费用看板，作为后续限流/额度/熔断的数据基础。

## What Changes

- 在 AI 调用链路中记录每次请求的 token 用量（输入/输出/合计）及模型、用户、场景（chat / embedding 等）
- 按可配置单价估算费用（默认按每百万 token），支持按日汇总
- 提供查询 API：总览 KPI、按日趋势、按模型/用户拆分、明细列表
- 新增前端路由与页面：AI 管理下的「Token 用量与费用」看板（符合现有 monitor/KPI 主题）
- 补充菜单与权限（查询）

**明确不做（本变更）**：按用户/部门日额度、RPM 限流、模型分级路由、`max_tokens` 强约束、预算告警/熔断（可后续变更基于本看板数据再做）。

## Capabilities

### New Capabilities

- `ai/token-usage`: AI 调用 token 计量、费用估算与用量查询
- `ai/usage-dashboard`: Token 用量与费用看板路由、页面行为与权限可见性

### Modified Capabilities

- （无）

## Impact

- **后端**：新增用量记录表与 `ai` 用量模块 API；对话流式/非流式与 Embedding 索引路径需落账
- **前端**：`module_ai/usage` 新页面 + `sys_menu` 菜单项；复用 `FaKpiCard` / ECharts / monitor 布局模式
- **配置**：模型单价表（环境或系统参数）；无单价时仍展示 token，费用显示为未知/零并提示配置
- **依赖**：不影响现有聊天可用性；计量失败不得阻断主流程（记日志后跳过）
