# Design

## Context

见 `proposal.md`。约束：菜单与权限前缀已有 `module_rag:document:query`；前端页为占位 `module_rag/document/index.vue`；通用上传在 `/common/file/upload`，但 RAG 需要独立业务表，不能只记临时路径。

## Goals / Non-Goals

**Goals:**

- 一个上传 API + 一张源文档表 + 前端上传入口
- 类型/大小校验与安全落盘

**Non-Goals:**

- 列表、详情、删除、重试
- 解析、分块、embedding、检索、AI 工具

## Decisions

### 1. 接口

| 方法 | 路径 | 权限 |
|------|------|------|
| `POST` | `/api/v1/rag/document/upload` | `module_rag:document:create` |

- 请求：`multipart/form-data`，字段 `file`；可选 `title`（默认取文件名去扩展名）
- 响应：文档元数据（id、title、filename、file_size、status、created_time 等）
- 模块：`backend/app/modules/rag/document/`，挂到 `DOMAIN_CONTROLLERS["/rag"]`

### 2. 数据表 `rag_document`（仅源文件）

必要字段：`title`、`filename`、`stored_name`、`content_type`、`file_size`、`storage_path`、`file_url`、`status`（本阶段固定 `0=已上传`）、审计字段（`ModelMixin` + `UserMixin`）。

不建 chunk / 向量表。

### 3. 校验与存储

- 白名单：`.pdf` `.docx` `.doc` `.md` `.txt`
- 大小：对齐现有 `MAX_FILE_SIZE`（当前 10MB），或单独配置（默认同全局）
- 落盘目录：`static/upload/rag/YYYY/MM/DD/`
- 安全：沿用文件名消毒、路径穿越防护（参考 `UploadUtil`）；可扩展全局 `ALLOWED_EXTENSIONS` 或在 RAG 服务内单独校验

### 4. 前端

在 `document/index.vue` 增加上传按钮（权限 `module_rag:document:create`），选文件后调 upload；成功提示即可。本变更不做表格列表（列表另开变更）。

### 5. 权限

种子/现库为文档管理菜单增加按钮：`module_rag:document:create`（名称「上传」）。

## Risks / Trade-offs

- [无列表时用户看不到历史文件] → 接受；下一变更做 list
- [上传成功后进程重启文件仍在] → 落盘 + DB 记录，足够本阶段
- [扩展名与内容不一致] → 首期以扩展名白名单为主；内容嗅探可后续加强

## Migration Plan

1. Alembic 建 `rag_document`
2. 注册路由与菜单 create 权限
3. 前端上传入口
4. 回滚：下线路由/菜单；表可保留

## Open Questions

- 无（本阶段默认 10MB、上述白名单即可）
