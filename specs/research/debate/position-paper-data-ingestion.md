# Position Paper: 数据接入与解析基线

> 代言人：数据接入方案评估者  
> 推荐：Crawl4AI + Playwright + MarkItDown 组合

---

## 1. 架构总览

数据接入层负责把网页、指定 URL、用户上传文件转换为统一 RawArtifact 和 Document。
MVP 默认走白名单来源、指定 URL 和上传资料；Playwright 只作为动态网页兜底。

```mermaid
graph TD
  A[URL / 文件上传] --> B[采集器]
  B --> C[RawArtifact]
  C --> D[Markdown / Text]
  D --> E[Document]
  E --> F[Chunk / Evidence Candidate]
```

## 2. 核心能力清单

- Crawl4AI：网页转 Markdown / 结构化内容。
- Playwright：处理少量必须动态渲染的网页。
- MarkItDown：PDF、Word、Excel、PPT 等文件转 Markdown。
- 统一输出：RawArtifact、Document、解析日志和失败原因。

## 3. 数据模型

关键对象：

- Source：来源 URL、文件、发布方、发布时间、访问方式。
- RawArtifact：原始 HTML、文件、截图或正文快照。
- ParsedDocument：清洗后的 Markdown / Text。
- ParseResult：成功、失败、部分成功、警告和质量评分。

## 4. 扩展点

- 可增加站点白名单策略。
- 可增加 PDF 表格专项解析器。
- 可增加 OCR 和结构化表格抽取。
- 可替换某个组件而不影响证据和报告层。

## 5. 改造成本估算

| 改造项 | 估算 | 风险 |
|---|---:|---|
| URL 抓取和文件上传 | 3-5 人日 | 中 |
| 解析结果标准化 | 2-4 人日 | 中 |
| RawArtifact 快照 | 2-3 人日 | 中 |
| 失败降级与合规记录 | 3-5 人日 | 高 |

总估算：10-17 人日。

## 6. 致命缺陷自述

1. 动态网页、验证码、登录和反爬无法通过工具组合彻底解决。
2. PDF、扫描件、复杂 Excel 的解析质量会波动。
3. 多工具组合增加运行环境、错误模型和维护成本。

## 7. 集成可行性

- 与 LlamaIndex：可配合，输出规范 Document。
- 与 Evidence Store：可配合，保留来源、页码、片段和 checksum。
- 与合规门禁：必须配合，禁止绕过登录、验证码、付费墙和授权边界。

## 总结

三件套是 MVP 的合理折中：比单一工具覆盖更完整，比自研管线更快。默认路径必须收缩为
白名单、指定 URL 和用户上传，不应首版承诺开放互联网深度爬取。