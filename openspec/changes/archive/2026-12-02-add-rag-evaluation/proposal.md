# Proposal

## Why

知识库已具备检索与对话 grounding，但缺少可重复评测：既无法量化「召回是否找对片段」，也无法量化「最终回答是否忠于资料、是否答上题」。补齐 Retrieval + Generation 评测后，调参与改 prompt 才能用指标对比，而不是靠肉眼点聊天。

## What Changes

- **Retrieval Evaluation**：题集（question + gold 文档/分块）维护；批量调用现有 search；产出 **Hit@K**、**MRR** 与逐题明细
- **Generation Evaluation**：同一题集可附 **参考答案（reference）**；跑批时走与线上一致的检索→拼上下文→生成；可开启 **Judge Model** 打分（Faithfulness / Answer Relevancy；有参考答案时含 Correctness）
- 统一落库评测运行报告（可只跑检索、只跑生成、或两者一起）
- 管理端轻量入口：题集、跑批选项、KPI 与明细（非实验室级面板）
- **不做**：RAGAS 全家桶强制依赖、LangSmith 强制接入、Milvus、多知识库空间、全自动搜参

## Capabilities

### New Capabilities

- `rag/retrieval-evaluation`: 检索评测题集中的 gold 命中、跑批、Hit@K/MRR 与结果查询
- `rag/generation-evaluation`: 基于参考答案与可选 Judge Model 的生成评测跑批、指标与结果查询

### Modified Capabilities

- （无）不改变现有检索/对话对外契约；评测消费现有 search 与模型配置

## Impact

- 后端：`rag/evaluation` 子域（题集/运行/明细）、Alembic、权限与菜单；生成路径复用检索 + Context Builder + 现有 LLM 配置；Judge 使用可配置的评测模型（可与对话模型分离）
- 前端：`module_rag/evaluation` 页扩展生成指标与 Judge 开关
- 成本：开启 Judge / 生成跑批会消耗额外 token（需在 UI 提示）
