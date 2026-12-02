# Design

## Context

See proposal.md — Why。当前 AI 聊天经 Agno/OpenAI 兼容接口流式输出，Embedding 在 RAG 索引路径调用；二者均无持久化 usage。前端 AI 菜单已有「智能助手」「会话记录」；监控页（`module_monitor/server`）已沉淀 `monitor-page` + `FaKpiCard` + `ElCard` 面板模式，图表栈为 ECharts（`useChart` / `FaLineChart` 等）。

## Goals / Non-Goals

**Goals:**

- 异步友好的用量落账：不拖垮聊天延迟
- 可查询的汇总 API + AI 管理下新路由看板
- 费用为「估算」：单价可配，缺省不阻断 token 可见性
- 前端视觉对齐现有后台（监控 KPI 语言），在主题内做一点可辨识的费用「燃耗」表达

**Non-Goals:**

- 额度/RPM/熔断/模型路由（见 proposal 不做项）
- 对接厂商账单 API 做精确对账
- 独立设计系统或脱离 Layout 的全屏营销页

## Decisions

### 1. 数据模型：明细表 + 查询时聚合

- **选择**：`ai_token_usage`（或等价）存每次调用一行；看板 KPI/趋势 SQL 聚合。
- **理由**：明细可审计；首版量级可控，避免过早上预聚合任务。
- **备选**：仅 Redis 日计数 —— 丢明细、难按用户/模型拆分，否决。

关键字段（逻辑）：`user_id`、`dept_id?`、`model`、`scene`（chat|embedding）、`prompt_tokens`、`completion_tokens`、`total_tokens`、`estimated`（bool）、`unit_cost_snapshot?`、`created_at`。

### 2. 落账点

- **Chat**：流式/非流式结束后，从 provider usage 或近似估算写入；失败只打日志。
- **Embedding**：`embed_texts` 批次结束后按文本数/返回 usage 写入；失败不阻断索引。
- **理由**：覆盖当前两大成本源；不在每个 SSE chunk 写库。

### 3. 费用估算

- **选择**：配置 `AI_TOKEN_PRICE_JSON`（或系统参数）映射 `model → { input_per_1m, output_per_1m, currency }`；查询时计算。
- **理由**：厂商价变动频繁，快照可选存单价版本；缺配置时 `cost_available=false`。
- **备选**：写死 SiliconFlow 价 —— 难维护，否决。

### 4. API 形状（示意）

- `GET /api/v1/ai/usage/summary?from=&to=` → KPI
- `GET /api/v1/ai/usage/trend?from=&to=&granularity=day`
- `GET /api/v1/ai/usage/breakdown?by=model|user&from=&to=`
- `GET /api/v1/ai/usage/list` 分页明细  
权限：`module_ai:usage:query`；超管/具备权限看全局，普通用户仅本人（若开放入口）。

### 5. 前端路由与页面结构

- 菜单：AI管理 → `Token 用量与费用`，`route_path: usage`，`component_path: module_ai/usage/index`
- 页面结构（对齐 monitor）：

```
+--------------------------------------------------+
| head: 标题 + 日期范围 + 刷新                      |
+--------------------------------------------------+
| KPI x4: 调用次数 | Token | 估算费用 | 今日环比    |
+--------------------------------------------------+
| 趋势图 (FaLineChart / echarts)   | 模型占比      |
+--------------------------------------------------+
| 用户消耗排行 / 明细表                             |
+--------------------------------------------------+
```

### 6. 前端视觉（符合整体主题 — frontend-design 约束下的「壳内」方案）

**Subject / audience / job：** 企业内部 AI 费用运维看板；对象是管理员；单页任务是「看清区间消耗与谁/哪个模型在烧钱」。

**不另起一套营销皮肤**（会与 Layout/侧栏冲突）。在现有 FA 变量上做辨识：

| Token | 用途 | 取值 |
| --- | --- | --- |
| Surface | 面板底 | `var(--fa-surface)` / `--fa-surface-2` |
| Border | 卡片边 | `var(--fa-border-subtle)` |
| Text | 层级 | `--fa-text-1/2/3` |
| Accent | 主色强调 | `var(--el-color-primary)`（`--fa-primary` oklch 蓝紫） |
| Warn/Danger | 费用升高 | `--fa-warning` / `--fa-danger` |
| Radius | 面板 | 12px（与 `.monitor-panel` 一致） |

**Type：** 沿用后台现有中文 UI 字体栈；KPI 数字用表格/等宽感字重（`font-variant-numeric: tabular-nums`），避免再引入展示衬线破坏管理端一致性。

**Signature（唯一记忆点）：** 顶栏「费用燃耗条」—— 当日估算费用为主 KPI，旁侧一条极细的按小时/按日 sparkline（主色描边、无花哨渐变），表示 burn rate；其余模块保持监控页克制排版。

**Motion：** 仅 KPI 数字与图表首次载入短 fade（尊重 `prefers-reduced-motion`）；不做紫色光晕/大面积渐变英雄区。

**Critique vs AI 默认风：** 刻意避开 cream+terracotta、黑底酸绿、报纸栏；也避开「独立落地页英雄图」。辨识度来自燃耗条 + 监控同源 KPI，而不是新主题色。

### 7. 菜单与初始化

- 更新 `backend/sql/sys_menu.json`；dev 已有菜单数据时提供幂等补丁说明或手动插入指引（与既有 RAG 菜单做法一致）。

## Risks / Trade-offs

- [流式接口不返回 usage] → 用字符近似估算并 `estimated=true`；看板注明含估算  
- [单价过期导致费用偏差] → 文案标明「估算」；后续可加单价生效时间  
- [高并发写明细] → 首版同步写；若成为瓶颈再改后台队列（不改 API 契约）  
- [历史会话无计量] → 看板仅覆盖上线后数据；空态文案说明  

## Migration Plan

1. Alembic 建表 + 配置项  
2. 接入 chat / embedding 落账  
3. API + 前端页 + 菜单权限  
4. 回滚：停落账开关（可选 `AI_USAGE_METERING_ENABLED`）并隐藏菜单；表可保留  

## Open Questions

- 普通用户是否允许看「仅本人」用量页，还是仅运维全局看板？（默认：**仅具备 `module_ai:usage:query` 的角色看全局**；不做普通用户自助页，除非产品后续要求。）
