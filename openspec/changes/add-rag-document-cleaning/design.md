# Design

## Context

见 `proposal.md`。当前流水线在 `pipeline.run_index`：`parse_file` → `split_text` → `embed_texts` → 写 `rag_document_chunk`。`parser.py` 仅有 HTML 去 script/style/剥标签与整体 `strip`，无独立清洗层。源文件管理见已完成变更 `add-rag-source-file-manage`。

## Goals / Non-Goals

**Goals:**

- 抽出可单测的 `clean_text`（或等价模块），由索引流水线默认调用
- 规则确定、可开关、不改对外 API 形状
- 与现有 reindex 兼容，便于存量文档应用清洗

**Non-Goals:**

- 不改切分策略（`RAG_CHUNK_SIZE` / overlap）本身
- 不做查询侧 query rewriting / 清洗
- 不做 ML 去噪、OCR、PII 脱敏

## Decisions

### 1. 插入点：解析后、切分前

在 `run_index` 中：`text = parse_file(...)` → `text = clean_text(text)` → `split_text(text)`。  
`parsed_text` 存清洗后文本，与「查看内容」一致。

**备选**：解析器内清洗 — 拒绝，因会与按类型解析耦合，难以单测与开关。

### 2. 清洗规则（第一期确定性规则）

建议顺序：

1. Unicode 规范化（NFKC）——合并兼容字符、全角空格等
2. 去除 C0/C1 控制字符（保留 `\n` `\t`）
3. HTML 实体反解 + 残留标签剥离（兜底，补 HTML 解析漏网）
4. 空白：行内多空格/`\t` 压成单空格；连续 ≥3 空行压成 2 行
5. 首尾 `strip`；空则失败

**不做**（避免误删正文）：固定页眉页脚正则、按行频率去页码、语义去重。

### 3. 配置

| 变量 | 默认 | 含义 |
|------|------|------|
| `RAG_TEXT_CLEANING_ENABLED` | `true` | 关闭则跳过扩展清洗（仍可做最小 strip） |

不新增用户级 UI 开关（运维/环境配置即可）。

### 4. 模块位置

`backend/app/modules/rag/document/cleaner.py`（纯函数 + 单测），`pipeline` / 可选 `parser` 出口不重复大段规则。

### 5. 存量数据

不自动全量重索引。文档说明：清洗上线后对失败/需更新文档点「重试索引」；可选后续加管理端批量重索引（本期不做）。

## Risks / Trade-offs

- [NFKC 可能改变少数特殊符号外观] → 接受；中文知识库收益大于风险；单测覆盖常见样例
- [过度剥离把合法 `<` 比较符号误伤] → 仅剥离完整标签形态 `</?\\w+...>`，保留裸 `<`
- [关闭清洗后与历史向量混用] → 维度不变则仍可检索；内容分布略异，文档提示环境一致

## Migration Plan

1. 落地 `cleaner` + 流水线接入 + 单测  
2. 配 `RAG_TEXT_CLEANING_ENABLED`  
3. 对样例文档 reindex，对比 `parsed_text` / chunk  
4. 回滚：关开关并 reindex，或回退代码

## Open Questions

- 无（第一期规则集已定为确定性清洗；页眉页脚等留待后续变更）
