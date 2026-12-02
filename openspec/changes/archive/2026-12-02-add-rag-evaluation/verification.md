# Verification notes（任务 5.x）

## 前置

1. 应用 Alembic 迁移 `d4e5f6a7b8c9`（`rag_eval_*` 三表）
2. 重新同步/分配菜单权限（种子含「RAG 评测」与 `module_rag:evaluation:*`）
3. 知识库至少 1 篇 **就绪** 文档；对话模型已配置（生成/Judge 需要）

## 5.1 检索 Hit@K / MRR

1. 在「RAG 评测」新建 2 条启用用例：
   - **命中题**：`question` 能召回目标文档；`gold_targets` 填该 `document_id`（可选 `chunk_index`）
   - **未命中题**：`question` 与库无关，或 gold 填不存在的 `document_id`
2. 跑批：模式 **仅检索**，`top_k=5`
3. 预期：运行 `status=completed`；命中题 `hit=true` 且 `rank>=1`；未命中 `hit=false`；汇总 `Hit@K`≈0.5、`MRR` 为命中题 `1/rank` 的平均

自动化补充：`pytest tests/test_rag_eval_metrics_unit.py`（命中判定与聚合）

## 5.2 生成 + 参考答案 + Judge

1. 至少 1 条用例带 `reference_answer`
2. 跑批 **仅生成** 或 **both**，**关闭 Judge**：明细可见 `generated_answer` 与 `reference_answer`，Judge 分为空
3. 再跑一批 **开启 Judge**：成功则有 Faithfulness/Relevancy（有参考时 Correctness）；失败题有 `judge_error`，汇总均值跳过失败题

自动化补充：`pytest tests/test_rag_eval_judge_unit.py`、`tests/test_rag_eval_service_unit.py`（空题集 / 缺 gold / modes schema）

## 本地冒烟结果（2026-12-02）

- 迁移 `d4e5f6a7b8c9` / `e5f6a7b8c9d0` 已 upgrade；`rag_eval_*` 表与「RAG 评测」菜单写入成功
- 检索 2 题：`status=completed`，`hit_at_k=0.5`，`mrr=0.5`（命中 rank=1 / 未命中）
- 生成关 Judge：`generated_answer` + `reference_answer` 均有；开 Judge：`faithfulness/relevancy/correctness` 有值且无 `judge_error`
