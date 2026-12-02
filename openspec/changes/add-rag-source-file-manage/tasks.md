# Tasks

## 1. 后端源文件管理

- [x] 1.1 新增 `rag_document` 模型与 Alembic 迁移；执行后用 `\d rag_document` 确认
- [x] 1.2 实现 `POST /upload`（校验、落盘、建记录）并注册 `/rag` 路由；OpenAPI 可见且样例上传成功
- [x] 1.3 实现 `GET /list`（分页 + title/filename 关键字检索）；空列表与关键字筛选行为正确
- [x] 1.4 实现 `DELETE /delete`（软删 + 清理源文件）；删除后列表不可见

## 2. 权限与前端展示

- [x] 2.1 补充 create/delete 菜单按钮权限（种子 + 当前库）
- [x] 2.2 前端 API（upload/list/delete）+ 重写 `module_rag/document/index.vue`（上传、表格展示、搜索、删除）；本地完成一次上传→列表可见→检索→删除的验收
