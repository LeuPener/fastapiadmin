# Tasks

## 1. 数据模型与指标内核

- [x] 1.1 新增 `rag_eval_case` / `rag_eval_run` / `rag_eval_run_item` 模型与 Alembic 迁移（含 reference_answer、modes、judge 字段），upgrade 后表结构可用
- [x] 1.2 实现检索命中判定与 Hit@K/MRR 纯函数单测（document/chunk/未命中），`pytest` 通过
- [x] 1.3 实现 Judge 响应解析与分数聚合纯函数单测（缺维、非法 JSON、单题失败跳过），`pytest` 通过

## 2. 题集与检索评测 API

- [x] 2.1 实现题集 CRUD（含可选 reference_answer），权限 `module_rag:evaluation:*`；无权限拒绝
- [x] 2.2 实现检索跑批：调用 `RagDocumentService.search`，写入 Hit@K/MRR 与逐题明细；空题集或检索模式无 gold 返回明确错误
- [x] 2.3 实现运行列表/详情查询，断言检索汇总与明细字段

## 3. 生成评测与 Judge API

- [x] 3.1 实现生成跑批：检索→上下文拼装→非流式生成，落库 generated_answer 与上下文摘要；模型不可用时运行失败可读
- [x] 3.2 实现可选 Judge：写入 Faithfulness/Relevancy/Correctness（有参考答案时）；单题 Judge 失败记 error 且不记满分
- [x] 3.3 跑批支持 modes=`retrieval|generation|both` 与 `judge_enabled`；both 时一次 run 含两类指标；相关单测或接口断言通过
- [x] 3.4 （可选）JSON 导入题集：合法写入、非法结构业务错误

## 4. 前端与菜单

- [x] 4.1 新增 `frontend/web/src/api/module_rag/evaluation.ts` 与类型
- [x] 4.2 实现 `module_rag/evaluation/index.vue`：题集（含参考答案）、跑批选项（模式/Judge/top_k）、费用提示、检索+生成 KPI 与明细
- [x] 4.3 注册菜单与权限（`sys_menu.json` 等），有权限可见「RAG 评测」

## 5. 集成校验

- [x] 5.1 手工 2 条检索用例（命中/未命中）验证 Hit@K/MRR
- [x] 5.2 至少 1 条带 reference_answer 的生成跑批：关 Judge 可看到答案对照；开 Judge 可见维度分或失败原因可观测
