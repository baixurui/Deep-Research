# F15 PDF 和 PPTX 发布级导出增量

## 1. 目标

F15 在 F9 可追溯版本导出包和 F13 DOCX 发布包基础上，新增 `PDF` 与 `PPTX` 两类发布级交付物，让同一份通过质量门禁的 ReportDraft 可以用于转发阅读和汇报编辑。

核心目标：

- 新增 `pdf_zip` 与 `pptx_zip` 导出格式。
- 导出包继续保持可追溯 ZIP 结构，保留 `report.md`、`manifest.json`、任务/草稿快照和已勾选的追溯快照。
- `pdf_zip` 包内包含合法 `report.pdf`。
- `pptx_zip` 包内包含合法 Office Open XML 演示文稿 `report.pptx`。
- 复用既有正式导出质量门禁、ExportRecord、artifact、operation log、checksum 和下载接口。
- 前端版本导出工作台支持 `DOCX 发布包`、`PDF 发布包`、`PPTX 汇报包` 和 `Markdown ZIP` 四种格式。

## 2. 范围

### In Scope

- 后端 `ExportFormat` 新增：
  - `pdf_zip`
  - `pptx_zip`
- 数据库迁移：
  - PostgreSQL `export_format` enum 新增 `pdf_zip` 与 `pptx_zip`。
- 后端导出服务：
  - 在 ZIP 中写入 `report.pdf` 或 `report.pptx`。
  - `report.pdf` 由后端直接生成 PDF 对象、页面内容流、字体资源和 xref 表。
  - `report.pptx` 由后端直接生成 PresentationML 包，包含 presentation、slide、slide master、slide layout、theme、relationships 和 docProps。
  - `included_artifacts` 分别标记 `report.pdf` 为 `report_pdf`、`report.pptx` 为 `report_pptx`。
  - `manifest.deliverables` 声明对应主交付文件和同源 Markdown。
- 前端版本导出工作台：
  - 新增 `PDF 发布包` 和 `PPTX 汇报包` 格式选项。
  - 导出结果、历史和状态标签使用中文格式名称。
- 测试覆盖：
  - `pdf_zip` 与 `pptx_zip` 能通过 API 创建。
  - ZIP 包包含主交付物、`report.md`、manifest 和追溯文件。
  - PDF 具备合法 PDF 头、EOF 和可解析页面。
  - PPTX 是合法 ZIP，并包含必要 OOXML 部件。

### Out of Scope

- 不做像素级排版预览。
- 不接入浏览器渲染服务、Office 转换服务或外部对象存储。
- 不做企业 VI 模板、封面上传、主题模板市场或在线协同编辑。
- 不保证 PDF/PPTX 与 DOCX 在视觉上完全一致。

## 3. 导出格式

### pdf_zip

新增 F15 行为：

- `report.pdf`
- `report.md`
- `manifest.json`
- `draft.json`
- `task.json`
- 可选 `citations.json`、`quality-review.json`、`human-review.json`、`evidence.json`、`sources.json`

说明：

- `report.pdf` 是主要发布稿，用于阅读、归档和转发。
- `report.md` 作为同源正文保留，便于 diff、代码审阅和回归排查。
- JSON 快照继续承担可追溯、可复核职责。

### pptx_zip

新增 F15 行为：

- `report.pptx`
- `report.md`
- `manifest.json`
- `draft.json`
- `task.json`
- 可选 `citations.json`、`quality-review.json`、`human-review.json`、`evidence.json`、`sources.json`

说明：

- `report.pptx` 是主要汇报稿，可用演示软件打开和继续编辑。
- PPTX 从报告标题、研究目标、章节摘要、Claim、图表建议和追溯说明生成基础汇报页。
- `report.md` 与 JSON 快照保留完整追溯上下文。

## 4. API 行为变化

`POST /api/v1/research-tasks/{task_id}/drafts/{draft_id}/exports`

请求体 `export_format` 支持：

- `markdown_zip`
- `docx_zip`
- `pdf_zip`
- `pptx_zip`

示例：

```json
{
  "created_by": "local-user",
  "export_format": "pdf_zip",
  "require_quality_passed": true,
  "include_citations": true,
  "include_quality_review": true,
  "include_human_review": true,
  "include_evidence": true,
  "include_sources": true
}
```

响应中：

- `export.export_format = "pdf_zip"` 或 `"pptx_zip"`
- `export.included_artifacts` 包含 `{"path": "report.pdf", "kind": "report_pdf"}` 或 `{"path": "report.pptx", "kind": "report_pptx"}`
- `export.manifest.options.export_format` 保留实际导出格式
- `export.manifest.deliverables` 包含主交付物和 `report.md`

## 5. 验收

- 创建 `pdf_zip` 或 `pptx_zip` 时必须仍校验正式导出门禁。
- 成功创建后必须写入 ExportRecord、ZIP 文件、checksum、artifact 和 operation log。
- 下载 ZIP 后必须能看到主交付物、`report.md`、`manifest.json` 和已选择的追溯快照。
- `report.pdf` 必须以 `%PDF-` 开头，以 `%%EOF` 结束，并至少包含一个可解析页面。
- `report.pptx` 必须能作为 ZIP 打开，并包含 `[Content_Types].xml`、`ppt/presentation.xml`、`ppt/slides/slide1.xml`、`ppt/theme/theme1.xml` 等必要 OOXML 部件。
- 前端版本导出工作台必须能选择 `PDF 发布包` 和 `PPTX 汇报包`。
