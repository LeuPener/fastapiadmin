# Tasks

## 1. 清洗模块与配置

- [x] 1.1 新增 `RAG_TEXT_CLEANING_ENABLED`（默认 true）到 `setting.py` 与 `.env.example`，启动后打印/读取配置值可确认
- [x] 1.2 实现 `cleaner.clean_text`（NFKC、控制字符、HTML 实体/残留标签、空白压缩），并添加单测覆盖：实体与标签清理、空行压缩、清洗后为空；`pytest` 相关用例通过

## 2. 接入索引流水线

- [x] 2.1 在 `pipeline.run_index` 于 `parse_file` 与 `split_text` 之间调用清洗（受开关控制）；清洗后空文本走失败路径；用单元/集成方式验证 `parsed_text` 与 chunk 来自清洗结果
- [x] 2.2 开关为 false 时跳过扩展清洗且索引仍可就绪；用测试或手工开关对比确认

## 3. 回归与存量

- [x] 3.1 对至少一篇含噪声样例文档执行 reindex，确认查看内容与 `rag_document_chunk.content` 已去噪且向量维度仍符合当前 Embedding 配置
- [x] 3.2 确认未 reindex 的旧就绪文档分块未被静默改写（抽查 DB 前后一致或时间戳未变）
