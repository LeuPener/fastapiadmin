# Tasks

## 1. 数据模型与依赖

- [ ] 1.1 在依赖中引入 `pgvector` 及 pdf/docx 解析库，并在 `.env.example` / `backend/env/.env.example` 增加 `OPENAI_EMBEDDING_MODEL` 占位；用 `uv sync`（含 postgres extra）验证可安装
- [ ] 1.2 新增 `rag_document` / `rag_document_chunk` 模型与 Alembic 迁移（含 `CREATE EXTENSION IF NOT EXISTS vector` 与向量列）；对 Docker Postgres 执行迁移后用 `\d rag_document` 确认表结构
- [ ] 1.3 编写模型/迁移相关单测或集成探测（扩展可用、表可插入），验证测试通过

## 2. 文档管理 API（rag/document）

- [ ] 2.1 搭建 `backend/app/modules/rag/document/`（model/schema/crud/service/controller）并在 `routers.py` 注册 `/rag` 域；启动后确认 OpenAPI 出现文档相关路径
- [ ] 2.2 实现 `POST /upload`：白名单类型与大小校验、落盘、创建 `pending` 记录并投递后台任务；用集成测试验证成功与非法类型拒绝
- [ ] 2.3 实现 `GET /list`、`GET /detail/{id}`、`DELETE /delete`、`POST /reindex/{id}` 与权限点；用集成测试覆盖分页筛选、失败重试拒绝非 failed、删除后列表不可见
- [ ] 2.4 实现解析→分块→embedding→写 chunk 流水线及状态机（含卡住 `processing` 的恢复策略）；用假 embedding 单测验证 ready/failed 路径

## 3. 检索与 AI 工具（rag/retrieval）

- [ ] 3.1 实现 `POST /search`（query + top_k，仅 ready 分块）；用集成测试验证命中排序字段与空结果
- [ ] 3.2 在 `build_readonly_tools` 增加 `knowledge_search`，并保证签名无闭包泄漏；扩展 `test_ai_readonly_tools` 相关断言并通过
- [ ] 3.3 确认 AI 对话在 `use_tools=true` 时工具列表包含知识库检索；用现有工具注入单测或手工联调记录结果

## 4. 菜单权限与前端页面

- [ ] 4.1 为文档管理补充 create/delete/reindex 按钮菜单，更新 `sys_menu.json` 并写入当前库；在菜单管理或 DB 中确认权限标识存在
- [ ] 4.2 新增前端 API 封装（list/upload/detail/delete/reindex/search）并对齐权限常量；TypeScript 编译无新增错误
- [ ] 4.3 重写 `frontend/web/src/views/module_rag/document/index.vue`（上传、表格、状态、删除/重试）；本地打开页面完成一次上传→状态变为就绪（或失败可重试）的手工验收

## 5. 联调验收

- [ ] 5.1 端到端：上传样例 md/pdf → ready → search 命中 → AI 开启工具可引用；记录验收步骤与结果
- [ ] 5.2 回归：未授权接口返回 403；删除文档后 search 不再命中；`openspec validate --change add-rag-document-knowledge` 保持通过
