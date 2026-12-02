# Tasks

## 1. 数据模型与配置

- [x] 1.1 新增 `ai_token_usage` 模型与 Alembic 迁移，启动/upgrade 后表结构可用
- [x] 1.2 增加计量开关与模型单价配置（如 `AI_USAGE_METERING_ENABLED`、`AI_TOKEN_PRICE_JSON`），在 `.env.example` 注明字段含义并可被 settings 读取
- [x] 1.3 编写费用估算纯函数单测（有单价/无单价），`pytest` 通过

## 2. 落账与查询 API

- [x] 2.1 实现用量写入服务（失败只打日志），并写单测覆盖成功写入与失败不抛到调用方
- [x] 2.2 在聊天流式/非流式完成路径接入落账，手工或单测验证产生 `scene=chat` 记录
- [x] 2.3 在 Embedding 批次完成后接入落账，验证索引失败不被计量异常拖死
- [x] 2.4 实现 summary / trend / breakdown / list API + `module_ai:usage:query` 权限，无权限返回拒绝；有数据/空数据契约用单测或接口断言验证

## 3. 前端看板与菜单

- [x] 3.1 新增 `frontend/web/src/api/module_ai/usage.ts` 与类型，对接四个查询接口
- [x] 3.2 实现 `module_ai/usage/index.vue`：monitor 风格 head + FaKpiCard + 趋势/拆分/空态；浅色主题下视觉与监控页一致（CSS 变量）
- [x] 3.3 更新 `sys_menu.json`（及必要的权限种子说明），登录后 AI 管理可见「Token 用量与费用」且路由可打开
- [x] 3.4 无数据与费用不可用两种状态有可读提示（截图或手测清单勾选）

## 4. 集成校验

- [x] 4.1 跑相关后端单测并通过；本地发起一次聊天后刷新看板能看到新增用量（或测试夹具等价验证）
