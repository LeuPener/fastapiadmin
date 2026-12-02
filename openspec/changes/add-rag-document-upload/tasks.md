# Tasks

## 1. 后端上传

- [ ] 1.1 新增 `rag_document` 模型与 Alembic 迁移，执行后用 `\d rag_document` 确认表存在
- [ ] 1.2 实现 `POST /api/v1/rag/document/upload`（白名单/大小校验、落盘、建记录）并注册 `/rag` 路由；在 OpenAPI 可见且用样例文件手工上传成功
- [ ] 1.3 非法类型与超大文件返回明确错误；用接口或简单测试验证拒绝路径

## 2. 权限与前端

- [ ] 2.1 为文档管理增加「上传」按钮权限 `module_rag:document:create`（种子 + 当前库）
- [ ] 2.2 在 `module_rag/document/index.vue` 增加上传入口并调用 upload API；本地上传成功有提示
