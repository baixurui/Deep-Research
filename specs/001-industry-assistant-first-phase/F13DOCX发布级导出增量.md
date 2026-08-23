# F13 DOCX 发布级导出增量

## 1. 目标

F13 在 F9 可追溯版本导出包基础上新增 `DOCX` 发布包，让通过质量门禁的报告草稿不仅能作为 Markdown 版本包交付，也能生成可直接打开、编辑和转发的 Word 文档。

核心目标：

- 新增 `docx_zip` 导出格式。
- 导出包内包含 `report.docx`、`report.md`、`manifest.json` 和可选追溯快照。
- `report.docx` 必须是合法 Office Open XML 文档，不使用简单改后缀方式伪造。
- 保持 F9 的质量门禁、ExportRecord、artifact、operation log、checksum 和下载接口不变。
- 前端版本导出工作台支持在 `DOCX 发布包` 与 `Markdown ZIP` 之间切换，默认创建 `DOCX 发布包`。

## 2. 范围

### In Scope

- 后端 `ExportFormat` 新增：
  - `docx_zip`
- 数据库迁移：
  - PostgreSQL `export_format` enum 新增 `docx_zip`。
- 后端导出服务：
  - 在 ZIP 中写入 `report.docx`。
  - `report.docx` 由 Markdown 标题、段落、列表转换为 WordprocessingML。
  - DOCX 包含 `[Content_Types].xml`、`_rels/.rels`、`docProps/core.xml`、`docProps/app.xml`、`word/document.xml` 和 `word/styles.xml`。
  - `included_artifacts` 标记 `report.docx` 为 `report_docx`。
  - `manifest.deliverables` 声明主要交付文件。
- 前端版本导出工作台：
  - 新增导出格式切换控件。
  - 默认选择 `DOCX 发布包`。
  - 导出历史和结果摘要展示 `DOCX 发布包` 中文标签。
- 测试覆盖：
  - `docx_zip` 能通过 API 创建。
  - ZIP 包包含 `report.docx` 和追溯文件。
  - 内层 DOCX 是合法 ZIP，且包含必要 OOXML 部件。

### Out of Scope

- 不做 PPTX 导出。
- 不做 PDF 渲染、分页预览或复杂排版模板。
- 不接入远程对象存储或公网分享链接。
- 不实现 Word 模板上传、自定义封面和企业 VI 样式。

## 3. 导出格式

### markdown_zip

沿用 F9 行为：

- `report.md`
- `manifest.json`
- `draft.json`
- `task.json`
- 可选 `citations.json`、`quality-review.json`、`human-review.json`、`evidence.json`、`sources.json`

### docx_zip

新增 F13 行为：

- `report.docx`
- `report.md`
- `manifest.json`
- `draft.json`
- `task.json`
- 可选 `citations.json`、`quality-review.json`、`human-review.json`、`evidence.json`、`sources.json`

说明：

- `report.docx` 是主要发布稿。
- `report.md` 作为同源正文保留，便于 diff、代码审阅和回归排查。
- JSON 快照继续承担可追溯、可复核职责。

## 4. API 行为变化

`POST /api/v1/research-tasks/{task_id}/drafts/{draft_id}/exports`

请求体 `export_format` 支持：

- `markdown_zip`
- `docx_zip`

示例：

```json
{
  "created_by": "local-user",
  "export_format": "docx_zip",
  "require_quality_passed": true,
  "include_citations": true,
  "include_quality_review": true,
  "include_human_review": true,
  "include_evidence": true,
  "include_sources": true
}
```

响应中：

- `export.export_format = "docx_zip"`
- `export.included_artifacts` 包含 `{"path": "report.docx", "kind": "report_docx"}`
- `export.manifest.options.export_format = "docx_zip"`
- `export.manifest.deliverables` 包含 `report.docx` 和 `report.md`

## 5. 验收

- 创建 `docx_zip` 时必须仍校验正式导出门禁。
- 成功创建后必须写入 ExportRecord、ZIP 文件、checksum、artifact 和 operation log。
- 下载 ZIP 后必须能看到 `report.docx`、`report.md`、`manifest.json` 和已选择的追溯快照。
- `report.docx` 必须能作为 ZIP 打开，并包含 `word/document.xml` 和 `word/styles.xml`。
- 前端默认导出格式为 `DOCX 发布包`，且可切换回 `Markdown ZIP`。
