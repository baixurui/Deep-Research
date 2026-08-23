# 行业信息助手

本项目是行业信息助手的前后端骨架，已覆盖 V1 研究任务创建、Shared Workspace 初始化、研究计划生成、用户确认、F3 资料接入、F4 证据池、F5 报告初稿生成、F6 引用溯源、F7 质量门禁、F8 人审修订、F9 版本导出、F10 博查资料发现、F11 资料质量增强、F12 资料发现导入护栏、F13 DOCX 发布级导出、F14 Agent 运行轨迹、F15 PDF/PPTX 发布级导出、F16 图表资产落地、F17 首页任务工作台，以及 V2-01 报告模板体系、V2-02 模板感知资料发现、V2-03 交互式证据图谱、V2-04 图谱导出与交付包集成、V2-05 模板图表库、V2-06 图表解释增强、V2-07 图表编辑增强的本地联调路径。

## 当前边界

- V1.0 已进入发布收口阶段，收口记录见 `specs/001-industry-assistant-first-phase/V1.0发布收口记录.md`。
- V2-01 报告模板体系已支持 `行业进入研究`、`竞品扫描`、`政策影响分析` 三类模板，任务创建、报告生成、图表建议、草稿元数据和前端展示均会携带模板信息。
- V2-02 模板感知资料发现已支持按报告模板生成资料发现建议词、模板主题、优先来源、博查 boost 查询和候选模板匹配评分。
- V2-03 交互式证据图谱已支持把任务上下文、报告草稿、章节、Claim、Evidence、Source、Chart、实体和补证缺口投影为可筛选图谱，并复用 CitationTrace 标记直接支撑、弱证据、缺证、来源不可复查和未溯源链路。
- V2-03 知识图谱已支持持久化 `knowledge_graphs`、`knowledge_graph_nodes` 和 `knowledge_graph_edges`，接口与前端主视图已转为三元组模型，提供 subject/predicate/object、证据 ID、来源 ID、溯源、关系状态、图谱指纹和重建接口。
- V2-04 图谱导出与交付包集成已支持在版本导出 ZIP 中默认纳入 `evidence-map.json`/`evidence-map.svg` 和 `knowledge-graph.json`/`knowledge-graph.svg`，并在 manifest、artifact 清单和前端导出选项中分别追踪两类图谱快照。
- V2-05 模板图表库已支持把图表 recipe 从报告生成服务提升为后端目录，提供 `GET /api/v1/report-chart-recipes` 查询接口，并在报告初稿页展示模板期望图表、已生成资产、待补数据状态和 SVG/JSON 下载入口。
- V2-06 图表解释增强已支持为每个生成图表写入结构化 `interpretation`，包含解读摘要、关键观察、复核提示和数据画像，并进入图表 JSON、报告 Markdown、导出 manifest、PPTX 图表页和前端图表库。
- V2-07 图表编辑增强已支持在模板图表库内编辑图表标题、类型、说明、数据点和解释，保存后重写草稿、图表 SVG/JSON、报告 Markdown、导出 manifest，并记录编辑版本和操作日志。
- 当前 `ChiefArchitect` 已从固定占位向百炼真实 LLM 接入推进，六个 Agent 统一走百炼兼容 API。
- 当前 `TaskRunner` 已有同步边界，默认使用 `TASK_RUNNER=sync`；Celery + Redis 生产队列仍为后续增强。
- F3 资料接入已支持指定 URL、白名单 URL、批量 URL、授权文件上传、来源合规拦截、来源去重、原始快照、规范化文档和失败来源清单。
- F4 证据池已支持从规范化文档抽取事实、指标和表格行，写入 Evidence 表，并在资料接入页展示可筛选证据表。
- F5/F16/V2-07 报告初稿已支持基于证据池生成版本化 Markdown、章节结构、Claim-Evidence 绑定、基础图表草稿建议、SVG 图表资产、JSON 图表数据快照、图表解释、图表编辑、模板图表库对齐视图和覆盖率统计。
- F6 引用溯源已支持把报告 Claim 展开为可回跳 Evidence、来源卡片、原文位置和引用片段的 CitationTrace 记录，并标记弱证据、无证据和来源不可复查。
- F7 质量门禁已支持基于 CitationTrace 生成 ReviewRecord，判断通过、需修订或阻断，写入审核记录池、质量门禁快照和操作日志。
- F8 人审修订已支持基于质量门禁 findings 生成新版 ReportDraft，保存章节快照、Markdown diff、人审修订 artifact 和操作日志。
- F9/F13/F15/F16 版本导出已支持把通过质量门禁的 ReportDraft 打包为可下载 Markdown ZIP、DOCX 发布包、PDF 发布包或 PPTX 汇报包，包含 manifest、报告正文、图表 SVG/JSON、引用溯源、质量门禁、人审修订、证据与来源快照，并写入导出记录、artifact 和操作日志。
- F10/F11/F12 博查资料发现已支持在资料接入页调用博查 Web Search API 发现公开候选来源，按可信度重排/跳过低质来源，推荐来源默认勾选，一般公开网页需人工确认后复用 F3 URL 接入链路。
- F14 Agent 运行轨迹已支持把 ChiefArchitect、DeepScout、DataAnalyst、LeadWriter、CodeWizard 和 CriticMaster 的主链路运行摘要写入 `agent_runs`，并在任务详情页展示时间线。
- F17 首页任务工作台已支持基于任务列表摘要展示阶段进度、下一步动作、来源/证据/草稿/图表/审核/导出计数、阶段分布和最近交付包。

## 下一阶段

V2 已从 `V2-01 报告模板体系`、`V2-02 模板感知资料发现`、`V2-03 交互式证据图谱`、`V2-04 图谱导出与交付包集成`、`V2-05 模板图表库`、`V2-06 图表解释增强` 和 `V2-07 图表编辑增强` 开始推进。下一步可以继续增强 PPTX 汇报编排和更细的研究质量说明。

## 环境要求

- Python 3.11 或兼容版本。
- Node.js 20 或兼容版本。
- pnpm。
- Docker 与 Docker Compose。

## 环境变量

- 后端示例：复制 `backend/.env.example` 为 `backend/.env`，其中包含 `DATABASE_URL`、`REDIS_URL`、`TASK_RUNNER=sync`、百炼 `BAILIAN_API_KEY`、`BAILIAN_BASE_URL`、模型名占位，以及博查 `BOCHA_API_KEY`、`BOCHA_BASE_URL`。
- 前端示例：复制 `frontend/.env.local.example` 为 `frontend/.env.local`，默认 `API_BASE_URL=http://127.0.0.1:8000`。

## 启动基础设施

在项目根目录启动 PostgreSQL 和 Redis：

```bash
docker compose up -d
```

## 后端运行

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
$env:PYTHONPATH="."; alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

健康检查地址：`http://127.0.0.1:8000/api/v1/health`。

资料接入相关接口：

- `GET /api/v1/source-policies`
- `GET /api/v1/research-tasks/{task_id}/sources`
- `POST /api/v1/research-tasks/{task_id}/sources/url`
- `POST /api/v1/research-tasks/{task_id}/sources/batch`
- `POST /api/v1/research-tasks/{task_id}/sources/files`

证据池相关接口：

- `GET /api/v1/research-tasks/{task_id}/evidence`
- `GET /api/v1/research-tasks/{task_id}/sources/{source_id}/evidence`
- `POST /api/v1/research-tasks/{task_id}/evidence/extract`

报告初稿相关接口：

- `GET /api/v1/report-templates`
- `GET /api/v1/report-chart-recipes`
- `GET /api/v1/research-tasks/{task_id}/drafts`
- `GET /api/v1/research-tasks/{task_id}/drafts/latest`
- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}`
- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}/svg`
- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}/data`
- `POST /api/v1/research-tasks/{task_id}/drafts/generate`

交互式证据图谱相关接口：

- `GET /api/v1/research-tasks/{task_id}/evidence-map/latest`
- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}/evidence-map`

知识图谱相关接口：

- `GET /api/v1/research-tasks/{task_id}/knowledge-graph/latest`
- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}/knowledge-graph`
- `POST /api/v1/research-tasks/{task_id}/drafts/{draft_id}/knowledge-graph/rebuild`

引用溯源相关接口：

- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}/citations`
- `GET /api/v1/research-tasks/{task_id}/citations/latest`
- `POST /api/v1/research-tasks/{task_id}/drafts/{draft_id}/citations/trace`

质量门禁相关接口：

- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}/quality-reviews`
- `GET /api/v1/research-tasks/{task_id}/quality-reviews/latest`
- `POST /api/v1/research-tasks/{task_id}/drafts/{draft_id}/quality-reviews/run`

人审修订相关接口：

- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}/human-reviews`
- `GET /api/v1/research-tasks/{task_id}/human-reviews/latest`
- `POST /api/v1/research-tasks/{task_id}/drafts/{draft_id}/human-reviews/apply`

版本导出相关接口：

- `GET /api/v1/research-tasks/{task_id}/drafts/{draft_id}/exports`
- `GET /api/v1/research-tasks/{task_id}/exports/latest`
- `POST /api/v1/research-tasks/{task_id}/drafts/{draft_id}/exports`
- `GET /api/v1/research-tasks/{task_id}/exports/{export_id}/download`

创建版本导出时，`export_format` 支持 `markdown_zip`、`docx_zip`、`pdf_zip` 和 `pptx_zip`。前端默认创建 `DOCX 发布包`，也可切换到 `PDF 发布包`、`PPTX 汇报包` 或 `Markdown ZIP`。下载结果仍为可追溯 ZIP，包内包含主交付物、`report.md`、`charts/` 图表资产和已勾选的追溯快照；V2-04 后默认同时纳入证据图谱与知识图谱 JSON/SVG 快照，可分别通过 `include_evidence_map` 和 `include_knowledge_graph` 关闭；V2-06 后图表 JSON 和 manifest 会包含结构化图表解释，V2-07 后会包含图表编辑版本和最后编辑信息。

Agent 运行轨迹相关接口：

- `GET /api/v1/research-tasks/{task_id}/agent-runs`

AgentRun 仅保存输入/输出摘要、状态、失败原因和交接对象；摘要会脱敏 API Key、token、secret、password、authorization 等字段，不保存来源正文、证据正文或报告全文。

## 博查资料发现

资料接入页新增博查资料发现工作台，用于把公开网页搜索结果变成候选来源，再由用户勾选导入现有 Source Ingestion 链路。候选会按官方、监管、协会、交易所、可信出版方和低质域名规则重排；推荐来源默认勾选，一般公开网页需人工确认后导入。搜索摘要只作为来源线索，Evidence 仍以实际抓取解析正文为准。

V2-02 后，资料发现会读取任务报告模板生成建议搜索词、模板主题、优先来源和模板感知 boost 查询。候选质量画像会记录模板匹配分和命中的模板主题，发现运行、artifact、操作日志和 AgentRun 摘要也会保留模板上下文。

相关接口：

- `GET /api/v1/research-tasks/{task_id}/sources/discovery-runs`
- `GET /api/v1/research-tasks/{task_id}/sources/discovery-candidates`
- `GET /api/v1/research-tasks/{task_id}/sources/discovery-suggestions`
- `POST /api/v1/research-tasks/{task_id}/sources/discover`
- `POST /api/v1/research-tasks/{task_id}/sources/import-discovered`

启用前需在 `backend/.env` 配置：

```bash
BOCHA_API_KEY=your-bocha-api-key
BOCHA_BASE_URL=https://api.bochaai.com/v1
BOCHA_SEARCH_TIMEOUT_SECONDS=15
```

## Celery 队列运行

默认 `TASK_RUNNER=sync`，生成研究计划时同步返回计划。若要启用生产队列模式，将 `backend/.env` 中的 `TASK_RUNNER` 改为 `celery`，并启动 Worker：

```bash
cd backend
python -m celery -A app.workers.celery_app.celery_app worker --loglevel=INFO --pool=solo
```

Celery 使用 `CELERY_BROKER_URL` 和 `CELERY_RESULT_BACKEND` 连接 Redis。API 在队列模式下会返回 `202` 和 `job_id`，可通过 `GET /api/v1/jobs/{job_id}` 查询任务状态。

## 后端测试

```bash
cd backend
python -m pytest -q
```

## 前端运行

```bash
cd frontend
pnpm install
pnpm dev
```

默认访问地址：`http://127.0.0.1:3000`。

首页任务工作台：`http://127.0.0.1:3000`。该页面展示所有研究任务的阶段摘要、下一步入口和最近交付包。

任务详情页：`http://127.0.0.1:3000/research-tasks/{task_id}`。该页面展示任务状态、共享工作区摘要和 Agent 运行轨迹。

确认研究计划后可访问：`http://127.0.0.1:3000/research-tasks/{task_id}/ingestion`。该页面同时包含资料接入工作台、证据池工作台和报告初稿入口。

生成报告初稿后可访问：`http://127.0.0.1:3000/research-tasks/{task_id}/draft`。该页面展示章节结构、Claim-Evidence 绑定、基础图表建议、图表解读、Markdown 预览、模板图表库、交互式证据图谱、完整知识图谱、引用溯源工作台、质量门禁工作台、人审修订工作台和版本导出工作台。完整知识图谱也可单独访问：`http://127.0.0.1:3000/research-tasks/{task_id}/knowledge-graph`。

## 前端测试和构建

运行单测：

```bash
cd frontend
./node_modules/.bin/vitest run tests/unit/status.test.ts tests/unit/api-client.test.ts
```

运行构建：

```bash
cd frontend
./node_modules/.bin/next build
```

## Playwright E2E

本地运行前需要先启动后端和前端，或让 Playwright 配置自动启动前端开发服务。若浏览器依赖缺失，先在 `frontend` 目录补装：

```bash
cd frontend
pnpm exec playwright install chromium
```

如系统提示缺少原生依赖，可按 Playwright 提示安装系统依赖后重试。当前环境可能受 Chromium 未安装或 pnpm build approval 限制影响，Playwright 结果以本机实际环境为准。

运行 live smoke：

```bash
cd frontend
API_BASE_URL=http://127.0.0.1:8000 ./node_modules/.bin/playwright test tests/e2e/live-smoke.spec.ts
```
