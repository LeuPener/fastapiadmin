# Tasks

## 1. 依赖与数据模型

- [x] 1.1 在后端依赖中加入 `langchain-core`、`langchain-community`、`langchain-text-splitters`、`pypdf`、`docx2txt`，并在 postgres extra 或核心依赖中加入 `pgvector`；`uv sync --extra postgres` 成功
- [x] 1.2 在 settings / `.env.example` / `.env.dev` 增加 `OPENAI_EMBEDDING_MODEL`、可选 `OPENAI_EMBEDDING_BASE_URL`、`EMBEDDING_DIMENSIONS`、chunk 默认 `800/120`；启动后配置可被读取
- [x] 1.3 Alembic 迁移：启用 `vector` 扩展、`rag_document` 增加 `parsed_text`/`chunk_count`、新建 `rag_document_chunk`（含向量列与 document 外键）；迁移 upgrade 后表结构可用 `\d` 或 ORM 探测确认

## 2. 解析 / 切分 / 向量化流水线

- [x] 2.1 实现按扩展名选择 loader 的解析服务（pdf/docx/md/txt/html），单测覆盖样例文件提取非空文本与损坏文件失败路径
- [x] 2.2 实现 RecursiveCharacterTextSplitter 切分 + OpenAI 兼容 embedding 批量写入 `rag_document_chunk`；单测用假 embedding 验证 ready/failed 状态与 chunk 行数
- [x] 2.3 上传成功后异步投递索引任务；`POST /document/reindex/{id}` 仅允许失败（及设计约定的可重试状态）；集成测试覆盖成功与非法重试拒绝
- [x] 2.4 删除文档时级联删除 chunk；测试删除后 search 不再命中

## 3. 文档查看与检索 API

- [x] 3.1 实现 `GET /document/content/{id}` 返回解析文本，权限 `module_rag:document:query`；无权限返回 403，手工或集成测试验证
- [x] 3.2 实现 `POST /document/search`（query + top_k，仅 ready）；集成测试验证命中字段与空结果
- [x] 3.3 列表/详情响应补充 status、error_message、chunk_count；OpenAPI 与前端类型对齐无编译错误

## 4. 前端文档管理

- [x] 4.1 补充 reindex 菜单权限（若缺失）并更新 `sys_menu.json` / 当前库；权限标识可在菜单或 DB 中查到
- [x] 4.2 文档列表增加状态列、查看抽屉/对话框、失败重试；本地打开页面可查看解析内容并对失败项重试

## 5. AI 对话 retrieve-first 与源文件引用

- [x] 5.1 在 `ChatService` 提问路径先检索知识库；命中则注入上下文再生成；单测或集成测试验证有/无命中两条路径
- [x] 5.2 WebSocket 在 `[DONE]` 前发送 `[RAG_SOURCES]{...}` 控制帧；无命中不发送；用单元/集成断言帧格式
- [x] 5.3 前端解析 `RAG_SOURCES`，消息展示源文件入口，点击调用 content API 查看；手工验收：上传→就绪→提问命中→可点开源文件

## 6. 联调验收

- [x] 6.1 端到端：样例 pdf/docx/md 上传→ready→search 命中→聊天 grounded 回答并打开源文件；记录结果
- [x] 6.2 回归：未配置 embedding 时索引失败原因可读；未授权 content/search 为 403；`openspec validate --change add-rag-parse-vector-chat` 通过
