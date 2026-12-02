# Proposal

## Why

侧栏已有「RAG → 文档管理」入口，但尚无上传知识库源文件的能力。需要先落地「选文件 → 校验 → 落盘 → 建库记录」这一最小闭环，再考虑向量化与检索。

## What Changes

- 新增 RAG 文档上传接口：接收源文件，校验类型/大小，保存到服务器，写入文档元数据
- 补充创建权限 `module_rag:document:create`
- 在 `frontend/web/src/views/module_rag/document/index.vue` 提供上传操作

**明确不做（本变更）**：列表分页、删除、重试、解析切分、向量化、语义检索、AI 工具注入。

## Capabilities

### New Capabilities

- `rag/document-upload`: 知识库源文件上传（校验、存储、元数据落库）

### Modified Capabilities

- （无）

## Impact

- **后端**：新增轻量 `rag` 文档上传模块与表（仅源文件元数据）；注册 `/api/v1/rag` 路由；可能扩展全局允许的文件扩展名
- **前端**：文档管理页增加上传入口与成功反馈
- **依赖**：复用现有 `UploadUtil` 安全校验思路与本地上传目录；无 pgvector / embedding 依赖
