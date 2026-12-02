# Design

## Context

见 `proposal.md`。当前约束：

- 检索：`RagDocumentService.search`（document_id / chunk_index / score）
- 对话 grounding：chat 侧检索 → Context Builder → LLM（Agno + OpenAI 兼容配置）
- 模块约定与权限前缀 `module_rag:*`；评测 UI 保持轻量

用户确认：继续本 change，Generation 采用 **参考答案 + 可选 Judge（方案 C）**。

## Goals / Non-Goals

**Goals:**

- 统一题集支撑 Retrieval 与 Generation
- 跑批可选：retrieval / generation / both；generation 可选 Judge
- 指标：Hit@K、MRR；Faithfulness、Answer Relevancy、Correctness（有参考 + Judge 时）
- 管理端闭环：题集 → 跑批选项 → 报告

**Non-Goals:**

- 强制接入 LangSmith / RAGAS 库
- 自建独立 Judge 训练；引入 Milvus
- 多知识库、自动搜参、流式评测 UI

## Decisions

### 1. 子域与权限

- `backend/app/modules/rag/evaluation/`
- `/api/v1/rag/evaluation`：cases、runs（含 modes）
- 权限：`module_rag:evaluation:query|create|execute|delete`

### 2. 题集模型（共享）

`rag_eval_case`：

- `question`（必填）
- `gold_targets` JSON：`[{document_id, chunk_index?}]`（跑检索时建议非空；仅生成时可放宽——实现时：检索模式要求至少 1 个 gold）
- `reference_answer` Text 可空（生成对照 / Judge Correctness）
- `enabled`、备注、审计字段

### 3. 运行与明细

`rag_eval_run`：

- `modes`：`retrieval` | `generation` | `both`
- `top_k`、`judge_enabled`
- 检索汇总：`case_count`、`hit_at_k`、`mrr`（未跑检索则为 null）
- 生成汇总：`faithfulness_avg`、`relevancy_avg`、`correctness_avg`（未跑或无数则为 null）
- `status`、`error_message`、配置快照占位（模型名等）

`rag_eval_run_item`：

- 检索：`hit`、`rank`、`retrieved` 摘要
- 生成：`generated_answer`、`context_summary`、`reference_answer` 快照
- Judge：`faithfulness`、`relevancy`、`correctness`、`judge_error`

### 4. 执行路径

1. **Retrieval**：`RagDocumentService.search`；命中规则见 retrieval-evaluation spec  
2. **Generation**：search（或复用本轮检索结果）→ 现有 context builder 语义 → 非流式调用对话模型 → 存答案  
3. **Judge（可选）**：另配置 `RAG_EVAL_JUDGE_*`（默认可回落到对话模型）；结构化 JSON 输出三维分数 0–1（或 0–5 再归一），prompt 固定版本号写入 run 快照  

同步跑小集（建议 ≤50 含生成+Judge）；超限提示缩小题集。Background 可后续化，首期同步 + 明确超时错误。

**备选**：只用字符串相似度代替 Judge——拒绝作为主路径（噪声大）；无 Judge 时允许人工看答案。

### 5. 前端

- 一页：题集（含参考答案列）、跑批弹层（模式 + Judge 开关 + top_k）、KPI（检索 + 生成）、明细表
- 费用提示文案在跑批确认处
- 菜单名建议「RAG 评测」（覆盖检索+生成）

### 6. 与既有「非目标」关系

历史 design 排除「复杂评测面板」——本期仍轻量三块（题集/跑批/报告），不引入实验平台级可视化。

## Risks / Trade-offs

- [Judge 偏差/不稳定] → 固定 prompt 版本 + 温度偏低；分数作相对对比非绝对真理  
- [生成+Judge 成本与耗时] → UI 提示；限制题量；Judge 默认可关  
- [检索与生成共用题集标注成本] → gold 与 reference 均可选填，按模式校验  
- [同步超时] → 限流题量；失败可观测  

## Migration Plan

1. Alembic 建表  
2. 路由/菜单/权限  
3. 前端上线  
4. 回滚下线入口，表可保留  

## Open Questions

- （已决）JSON 导入：实现期做简单导入，非阻塞  
- （已决）gold：document 必填于检索模式；chunk 可选  
- Judge 默认模型是否与对话模型分离：实现时配置项预留，默认回落对话模型  
