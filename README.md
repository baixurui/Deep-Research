# 行业信息助手

本项目是行业信息助手 V1 第一阶段的前后端骨架，覆盖研究任务创建、Shared Workspace 初始化、研究计划生成与用户确认的本地联调路径。

## 当前边界

- 当前 `ChiefArchitect` 已从固定占位向百炼真实 LLM 接入推进，六个 Agent 统一走百炼兼容 API。
- 当前 `TaskRunner` 已有同步边界，默认使用 `TASK_RUNNER=sync`；Celery + Redis 生产队列仍为后续增强。
- 第一阶段仍不实现资料接入、完整报告生成、图表生成和质量门禁；但六个 Agent 的模型路由和百炼真实接入已启用。

## 环境要求

- Python 3.11 或兼容版本。
- Node.js 20 或兼容版本。
- pnpm。
- Docker 与 Docker Compose。

## 环境变量

- 后端示例：复制 `backend/.env.example` 为 `backend/.env`，其中包含 `DATABASE_URL`、`REDIS_URL`、`TASK_RUNNER=sync`、百炼 `BAILIAN_API_KEY`、`BAILIAN_BASE_URL` 与模型名占位。
- 前端示例：复制 `frontend/.env.local.example` 为 `frontend/.env.local`，默认 `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`。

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
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

健康检查地址：`http://127.0.0.1:8000/api/v1/health`。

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
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 ./node_modules/.bin/playwright test tests/e2e/live-smoke.spec.ts
```
