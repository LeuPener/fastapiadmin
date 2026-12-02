# Proposal

## Why

知识库源文件管理与解析向量化已打通，但解析后几乎不做清洗：空白噪声、HTML 残留、控制字符、重复空行会直接进入切块与 Embedding，拉低检索质量。需要在切分/向量化之前增加可控的数据清洗层。

## What Changes

- 在「解析 → 切分 → 向量化」之间增加**文本清洗**步骤（默认开启）
- 清洗覆盖：控制字符/非法空白归一、多余空行压缩、HTML 实体与残留标签清理、全角空格等常见噪声
- 清洗结果写入 `parsed_text`，切块基于清洗后文本
- 提供可配置开关（环境变量），便于对比或临时关闭
- 已就绪文档需**重新索引**后才应用新清洗逻辑（非自动全量）
- **明确不做**：OCR 纠错、页眉页脚启发式删除、PII/脱敏、语义去重、查询侧清洗

## Capabilities

### New Capabilities

- `rag/document-cleaning`: 知识库解析文本在切分与向量化前的清洗规则与行为约束

### Modified Capabilities

- `rag/document-index`: 索引流水线 MUST 在切分前调用清洗；失败文档的错误语义保持不变

## Impact

- **后端**：`parser` / 新 `cleaner` 模块、`pipeline.run_index` 调用顺序；可选 `.env` 配置项
- **数据**：重索引后 `rag_document.parsed_text` 与 `rag_document_chunk` 内容会变化
- **API**：无新对外 API（复用现有 upload / reindex）；行为对「查看内容」可见
- **前置**：建立在 `add-rag-source-file-manage`（源文件）与 `add-rag-parse-vector-chat`（索引）之上
