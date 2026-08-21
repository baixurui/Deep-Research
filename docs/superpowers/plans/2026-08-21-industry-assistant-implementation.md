# 行业信息助手第一阶段后端与正式前端实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 基于已确认的技术基线，先完成可运行的后端闭环，再把 Figma 原型收敛为可维护的正式前端，并通过后端测试、前端测试和端到端测试验证 `F0 / F1 / F2`。

**架构：** 采用前后端分离的单仓实现。`backend/` 使用 FastAPI、PostgreSQL、SQLAlchemy、Alembic、pytest 和可切换的 `TaskRunner` / Celery；`frontend/` 使用 Next.js App Router、React 19、TypeScript、Tailwind CSS v4 和 shadcn/ui。当前 Figma 原型只作为 UI 基准，正式实现以 API 契约、状态机和测试为准。

**技术栈：** Python 3.12+，FastAPI，Pydantic v2，SQLAlchemy 2.x，Alembic，PostgreSQL，Celery，Redis，pytest，httpx，Next.js，React 19，TypeScript，Tailwind CSS v4，shadcn/ui，Playwright，pnpm。

**执行约束：** 当前工作区已初始化 git 仓库；实现阶段按任务做小步提交，每个任务完成后记录测试结果和变更清单，再进入下一任务。

---

## 文件结构

### 基础设施与后端骨架

**创建：**

- `docker-compose.yml`  
  提供本地 PostgreSQL 和 Redis。

- `.env.example`  
  提供后端、前端和任务队列所需的环境变量示例。

- `backend/requirements.txt`  
  固定后端依赖与测试依赖。

- `backend/.env.example`  
  提供后端专用环境变量示例。

- `backend/app/main.py`  
  FastAPI 应用入口，负责挂载路由和中间件。

- `backend/app/core/config.py`  
  统一读取环境变量、数据库地址、Redis 地址、任务执行模式。

- `backend/app/core/logging.py`  
  统一日志格式与日志级别。

- `backend/app/db/base.py`  
  聚合 SQLAlchemy 基类和模型导入。

- `backend/app/db/session.py`  
  提供数据库会话工厂。

- `backend/app/api/v1/health.py`  
  健康检查接口。

- `backend/app/api/v1/router.py`  
  聚合第一阶段路由。

- `backend/tests/conftest.py`  
  提供 API 测试客户端和数据库夹具。

- `backend/tests/api/test_health.py`  
  健康检查测试。

### 后端领域模型与迁移

**创建：**

- `backend/app/models/enums.py`  
  定义任务状态、工作区状态、计划状态、确认动作和产物状态枚举。

- `backend/app/models/research_task.py`  
  研究任务主表。

- `backend/app/models/shared_workspace.py`  
  任务级 Shared Workspace。

- `backend/app/models/research_plan.py`  
  研究计划主表。

- `backend/app/models/plan_confirmation.py`  
  研究计划确认记录。

- `backend/app/models/agent_run.py`  
  Agent 运行记录。

- `backend/app/models/workspace_artifact.py`  
  Workspace 产物记录。

- `backend/app/models/operation_log.py`  
  关键操作留痕。

- `backend/app/schemas/common.py`  
  公共枚举与通用响应片段。

- `backend/app/schemas/research_task.py`  
  任务创建、查询、列表相关 schema。

- `backend/app/schemas/shared_workspace.py`  
  工作区查询 schema。

- `backend/app/schemas/research_plan.py`  
  研究计划创建、读取、确认 schema。

- `backend/alembic.ini`  
  Alembic 配置入口。

- `backend/alembic/env.py`  
  Alembic 运行环境。

- `backend/alembic/versions/0001_initial.py`  
  第一版数据库迁移。

- `backend/tests/db/test_models.py`  
  模型关系与默认值测试。

### 后端服务层、Agent 适配和 API

**创建：**

- `backend/app/repositories/base.py`  
  基础仓储工具。

- `backend/app/repositories/research_task_repository.py`  
  任务读写。

- `backend/app/repositories/workspace_repository.py`  
  工作区读写。

- `backend/app/repositories/plan_repository.py`  
  计划读写。

- `backend/app/repositories/log_repository.py`  
  留痕写入。

- `backend/app/services/research_task_service.py`  
  创建任务、查询任务、终止任务。

- `backend/app/services/workspace_service.py`  
  初始化工作区与读取摘要。

- `backend/app/services/planning_service.py`  
  生成研究计划、确认计划、修改计划。

- `backend/app/services/logging_service.py`  
  写入操作留痕。

- `backend/app/agents/contracts.py`  
  6 个 Agent 的输入输出契约。

- `backend/app/agents/chief_architect.py`  
  `ChiefArchitect` 的计划生成适配层。

- `backend/app/workers/task_runner.py`  
  同步执行与 Celery 执行的切换层。

- `backend/app/workers/celery_app.py`  
  Celery 应用实例与配置。

- `backend/app/workers/planning_tasks.py`  
  计划生成任务入口。

- `backend/app/api/v1/research_tasks.py`  
  任务创建、查询、终止接口。

- `backend/app/api/v1/shared_workspaces.py`  
  工作区查询接口。

- `backend/app/api/v1/research_plans.py`  
  计划生成、读取、确认接口。

- `backend/tests/api/test_research_tasks.py`  
  任务与工作区 API 测试。

- `backend/tests/api/test_research_plans.py`  
  计划生成、读取、确认、终止 API 测试。

- `backend/tests/services/test_planning_service.py`  
  Planning service 与 `TaskRunner` 行为测试。

### 正式前端骨架与页面

**创建：**

- `frontend/package.json`  
  前端依赖与脚本。

- `frontend/tsconfig.json`  
  TypeScript 配置。

- `frontend/next.config.mjs`  
  Next.js 配置。

- `frontend/.env.local.example`  
  前端环境变量示例。

- `frontend/app/layout.tsx`  
  根布局。

- `frontend/app/page.tsx`  
  默认入口页，重定向到任务工作台或显示简短引导。

- `frontend/app/globals.css`  
  Tailwind 全局样式和字体基础。

- `frontend/app/loading.tsx`  
  路由级加载态。

- `frontend/app/error.tsx`  
  路由级错误态。

- `frontend/components/ui/button.tsx`  
  shadcn 风格按钮。

- `frontend/components/ui/input.tsx`  
  shadcn 风格输入框。

- `frontend/components/ui/textarea.tsx`  
  shadcn 风格文本域。

- `frontend/components/ui/card.tsx`  
  shadcn 风格卡片。

- `frontend/components/ui/badge.tsx`  
  状态标签。

- `frontend/components/ui/dialog.tsx`  
  二次确认弹窗。

- `frontend/components/ui/separator.tsx`  
  分隔线组件。

- `frontend/components/app-shell.tsx`  
  页面外壳和侧边栏。

- `frontend/components/research-task-form.tsx`  
  创建研究任务表单。

- `frontend/components/task-status-card.tsx`  
  任务状态与下一步提示卡。

- `frontend/components/shared-workspace-summary.tsx`  
  Workspace 摘要卡。

- `frontend/components/research-plan-viewer.tsx`  
  研究计划展示器。

- `frontend/components/plan-confirmation-actions.tsx`  
  研究计划确认操作区。

- `frontend/lib/api-client.ts`  
  后端 API 封装。

- `frontend/lib/types.ts`  
  前端类型定义。

- `frontend/lib/status.ts`  
  状态码与中文状态映射。

- `frontend/tests/unit/status.test.ts`  
  状态映射单元测试。

- `frontend/tests/unit/api-client.test.ts`  
  API 客户端单元测试。

- `frontend/playwright.config.ts`  
  前端端到端测试配置。

### 正式前端页面与端到端测试

**创建：**

- `frontend/app/research-tasks/new/page.tsx`  
  创建研究任务页。

- `frontend/app/research-tasks/[taskId]/page.tsx`  
  任务详情页。

- `frontend/app/research-plans/[planId]/confirm/page.tsx`  
  研究计划确认页。

- `frontend/tests/e2e/create-task.spec.ts`  
  创建任务到任务详情的端到端测试。

- `frontend/tests/e2e/task-detail.spec.ts`  
  任务详情状态与工作区摘要测试。

- `frontend/tests/e2e/plan-confirmation.spec.ts`  
  计划确认、修改和终止测试。

- `frontend/tests/e2e/live-smoke.spec.ts`  
  真实后端联调烟雾测试。

### 文档与运行说明

**修改：**

- `README.md`  
  补充本地启动顺序、环境变量、测试命令和目录说明。

- `specs/001-industry-assistant-first-phase/API文档.md`  
  如新增只读计划读取接口，则同步更新接口文档。

- `specs/001-industry-assistant-first-phase/数据模型.md`  
  如新增 `latest_plan_id` 或状态映射字段，则同步更新数据模型说明。

---

## 任务 1：搭建后端运行骨架与健康检查

**文件：**
- 创建：`backend/requirements.txt`
- 创建：`backend/.env.example`
- 创建：`backend/app/main.py`
- 创建：`backend/app/core/config.py`
- 创建：`backend/app/core/logging.py`
- 创建：`backend/app/db/base.py`
- 创建：`backend/app/db/session.py`
- 创建：`backend/app/api/v1/health.py`
- 创建：`backend/app/api/v1/router.py`
- 创建：`backend/tests/conftest.py`
- 创建：`backend/tests/api/test_health.py`
- 创建：`docker-compose.yml`
- 创建：`.env.example`

- [ ] **步骤 1：编写失败的测试**

```python
# backend/tests/api/test_health.py
from fastapi.testclient import TestClient
from app.main import create_app


def test_health_endpoint_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd backend && python -m pytest tests/api/test_health.py -q`

预期：失败，原因是 `create_app()`、路由注册或依赖尚未实现。

- [ ] **步骤 3：编写最少实现代码**

```python
# backend/app/main.py
from fastapi import FastAPI
from app.api.v1.health import router as health_router


def create_app() -> FastAPI:
    app = FastAPI(title="行业信息助手")
    app.include_router(health_router, prefix="/api/v1")
    return app


app = create_app()
```

```python
# backend/app/api/v1/health.py
from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

同时补齐 `config.py`、`session.py`、`docker-compose.yml` 和环境变量示例，让后续任务可以直接接 PostgreSQL 和 Redis。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd backend && python -m pytest tests/api/test_health.py -q`

预期：PASS。

再运行：`docker compose config`

预期：compose 文件语法正确。

- [ ] **步骤 5：记录本任务 checkpoint**

确认已创建后端骨架文件、健康检查接口和本地依赖文件，并把这一步的测试输出作为后续任务的输入，不做 commit。

---

## 任务 2：建立领域模型、枚举与数据库迁移

**文件：**
- 创建：`backend/app/models/enums.py`
- 创建：`backend/app/models/research_task.py`
- 创建：`backend/app/models/shared_workspace.py`
- 创建：`backend/app/models/research_plan.py`
- 创建：`backend/app/models/plan_confirmation.py`
- 创建：`backend/app/models/agent_run.py`
- 创建：`backend/app/models/workspace_artifact.py`
- 创建：`backend/app/models/operation_log.py`
- 创建：`backend/app/schemas/common.py`
- 创建：`backend/app/schemas/research_task.py`
- 创建：`backend/app/schemas/shared_workspace.py`
- 创建：`backend/app/schemas/research_plan.py`
- 创建：`backend/alembic.ini`
- 创建：`backend/alembic/env.py`
- 创建：`backend/alembic/versions/0001_initial.py`
- 创建：`backend/tests/db/test_models.py`

- [ ] **步骤 1：编写失败的测试**

```python
# backend/tests/db/test_models.py
from app.models.enums import TaskStatus
from app.models.research_task import ResearchTask


def test_research_task_defaults_to_created(session) -> None:
    task = ResearchTask(
        industry_name="中国新能源汽车行业",
        region="中国大陆",
        time_range="2022-2024",
        research_goal="评估进入机会",
        target_audience="研究员",
        exclusion_scope="不含海外市场",
    )
    session.add(task)
    session.flush()

    assert task.status == TaskStatus.CREATED
    assert task.shared_workspace is not None
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd backend && python -m pytest tests/db/test_models.py -q`

预期：失败，原因是模型、枚举或数据库配置未创建。

- [ ] **步骤 3：编写最少实现代码**

```python
# backend/app/models/enums.py
from enum import Enum


class TaskStatus(str, Enum):
    CREATED = "created"
    PLANNING = "planning"
    PENDING_CONFIRMATION = "pending_confirmation"
    READY_FOR_DATA_INGESTION = "ready_for_data_ingestion"
    WORKSPACE_INIT_FAILED = "workspace_init_failed"
    NEEDS_HUMAN_CLARIFICATION = "needs_human_clarification"
    BLOCKED_BY_MISSING_INPUT = "blocked_by_missing_input"
    CANCELLED = "cancelled"
```

补齐 SQLAlchemy 模型、Pydantic schema 和初始迁移，让 `research_tasks`、`shared_workspaces`、`research_plans`、`plan_confirmations`、`agent_runs`、`workspace_artifacts`、`operation_logs` 都能落库。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd backend && python -m pytest tests/db/test_models.py -q`

预期：PASS。

再运行：`cd backend && alembic upgrade head`

预期：迁移成功，数据库表创建完成。

- [ ] **步骤 5：记录本任务 checkpoint**

确认领域模型与迁移脚本已和第一阶段数据模型文档对齐，不做 commit。

---

## 任务 3：实现任务创建、工作区初始化与只读查询 API

**文件：**
- 创建：`backend/app/repositories/base.py`
- 创建：`backend/app/repositories/research_task_repository.py`
- 创建：`backend/app/repositories/workspace_repository.py`
- 创建：`backend/app/services/research_task_service.py`
- 创建：`backend/app/services/workspace_service.py`
- 创建：`backend/app/api/v1/research_tasks.py`
- 创建：`backend/app/api/v1/shared_workspaces.py`
- 创建：`backend/tests/api/test_research_tasks.py`
- 修改：`specs/001-industry-assistant-first-phase/API文档.md`
- 修改：`specs/001-industry-assistant-first-phase/数据模型.md`

- [ ] **步骤 1：编写失败的测试**

```python
# backend/tests/api/test_research_tasks.py
def test_create_task_creates_workspace_and_moves_to_planning(client) -> None:
    response = client.post(
        "/api/v1/research-tasks",
        json={
            "industry_name": "中国新能源汽车行业",
            "region": "中国大陆",
            "time_range": "2022-2024",
            "research_goal": "评估进入机会",
            "target_audience": "研究员",
            "exclusion_scope": "不含海外市场",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "planning"
    assert body["workspace_id"]
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd backend && python -m pytest tests/api/test_research_tasks.py -q`

预期：失败，原因是服务层、仓储层和路由尚未实现。

- [ ] **步骤 3：编写最少实现代码**

```python
# backend/app/api/v1/research_tasks.py
from fastapi import APIRouter

router = APIRouter()


@router.post("/research-tasks", status_code=201)
def create_research_task(payload: dict) -> dict:
    ...
```

在服务层完成：

- 创建任务主记录。
- 同步初始化 Shared Workspace。
- 返回 `task_id`、`workspace_id` 和 `planning` 状态。
- 提供 `GET /research-tasks/{task_id}` 与 `GET /shared-workspaces/{workspace_id}`。
- 如果后续需要前端展示计划详情，则在 `GET /research-tasks/{task_id}` 中返回 `latest_plan_id`，并同步更新 API 文档和数据模型说明。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd backend && python -m pytest tests/api/test_research_tasks.py -q`

预期：PASS。

再运行：`cd backend && python -m pytest tests/api -q`

预期：任务创建、任务查询和工作区查询都通过。

- [ ] **步骤 5：记录本任务 checkpoint**

确认任务创建、工作区初始化和只读查询接口已经对齐第一阶段 API 文档，不做 commit。

---

## 任务 4：实现计划生成、确认、终止与 TaskRunner / Celery 适配

**文件：**
- 创建：`backend/app/agents/contracts.py`
- 创建：`backend/app/agents/chief_architect.py`
- 创建：`backend/app/workers/task_runner.py`
- 创建：`backend/app/workers/celery_app.py`
- 创建：`backend/app/workers/planning_tasks.py`
- 创建：`backend/app/repositories/plan_repository.py`
- 创建：`backend/app/repositories/log_repository.py`
- 创建：`backend/app/services/planning_service.py`
- 创建：`backend/app/services/logging_service.py`
- 创建：`backend/app/api/v1/research_plans.py`
- 修改：`backend/app/api/v1/research_tasks.py`
- 创建：`backend/tests/services/test_planning_service.py`
- 创建：`backend/tests/api/test_research_plans.py`
- 修改：`specs/001-industry-assistant-first-phase/API文档.md`

- [ ] **步骤 1：编写失败的测试**

```python
# backend/tests/services/test_planning_service.py
def test_generate_plan_creates_five_hypotheses_and_logs_event(planning_service) -> None:
    result = planning_service.generate_plan(task_id="task_001")
    assert result.plan_id
    assert len(result.hypotheses) == 5
    assert result.status == "ready_for_confirmation"
```

```python
# backend/tests/api/test_research_plans.py
def test_confirm_plan_moves_task_to_ready_for_ingestion(client, created_plan_id) -> None:
    response = client.post(
        f"/api/v1/research-plans/{created_plan_id}/confirmations",
        json={"action": "confirm", "comment": "可以进入下一阶段"},
    )
    assert response.status_code == 201
    assert response.json()["next_status"] == "ready_for_data_ingestion"
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd backend && python -m pytest tests/services/test_planning_service.py tests/api/test_research_plans.py -q`

预期：失败，原因是 `TaskRunner`、`ChiefArchitect` 适配层和计划接口尚未实现。

- [ ] **步骤 3：编写最少实现代码**

```python
# backend/app/workers/task_runner.py
from typing import Protocol


class TaskRunner(Protocol):
    def run(self, task_name: str, payload: dict) -> dict: ...


class SyncTaskRunner:
    def run(self, task_name: str, payload: dict) -> dict:
        return payload
```

`planning_service` 负责：

- 调用 `ChiefArchitect` 生成结构化计划。
- 固定输出 5 个研究假设。
- 写入 `research_plans`、`plan_confirmations`、`agent_runs` 和 `operation_logs`。
- 支持 `confirm`、`modify`、`terminate` 三种确认动作。
- 更新任务状态流转为 `pending_confirmation`、`ready_for_data_ingestion`、`cancelled` 等。
- 如果 `TaskRunner` 后续切换到 Celery，业务代码不需要改调用点。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd backend && python -m pytest tests/services/test_planning_service.py tests/api/test_research_plans.py -q`

预期：PASS。

再运行：`cd backend && python -m pytest tests/api -q`

预期：计划生成、计划读取、计划确认、终止任务和留痕均通过。

- [ ] **步骤 5：记录本任务 checkpoint**

确认计划接口、状态流转和 `TaskRunner` 抽象已经收口，不做 commit。

---

## 任务 5：搭建正式前端骨架和共享 UI 基础

**文件：**
- 创建：`frontend/package.json`
- 创建：`frontend/tsconfig.json`
- 创建：`frontend/next.config.mjs`
- 创建：`frontend/.env.local.example`
- 创建：`frontend/app/layout.tsx`
- 创建：`frontend/app/page.tsx`
- 创建：`frontend/app/globals.css`
- 创建：`frontend/app/loading.tsx`
- 创建：`frontend/app/error.tsx`
- 创建：`frontend/components/ui/button.tsx`
- 创建：`frontend/components/ui/input.tsx`
- 创建：`frontend/components/ui/textarea.tsx`
- 创建：`frontend/components/ui/card.tsx`
- 创建：`frontend/components/ui/badge.tsx`
- 创建：`frontend/components/ui/dialog.tsx`
- 创建：`frontend/components/ui/separator.tsx`
- 创建：`frontend/components/app-shell.tsx`
- 创建：`frontend/lib/api-client.ts`
- 创建：`frontend/lib/types.ts`
- 创建：`frontend/lib/status.ts`
- 创建：`frontend/tests/unit/status.test.ts`
- 创建：`frontend/tests/unit/api-client.test.ts`
- 创建：`frontend/playwright.config.ts`

- [ ] **步骤 1：编写失败的测试**

```ts
// frontend/tests/unit/status.test.ts
import { describe, expect, it } from "vitest";
import { taskStatusLabel } from "@/lib/status";

describe("taskStatusLabel", () => {
  it("maps backend status codes to Chinese labels", () => {
    expect(taskStatusLabel("pending_confirmation")).toBe("等待确认");
  });
});
```

```ts
// frontend/tests/unit/api-client.test.ts
import { describe, expect, it } from "vitest";
import { buildTaskUrl } from "@/lib/api-client";

describe("buildTaskUrl", () => {
  it("builds the task detail URL", () => {
    expect(buildTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001");
  });
});
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd frontend && pnpm vitest run tests/unit/status.test.ts tests/unit/api-client.test.ts`

预期：失败，原因是 `status.ts` 和 `api-client.ts` 尚未实现。

- [ ] **步骤 3：编写最少实现代码**

```ts
// frontend/lib/status.ts
export function taskStatusLabel(code: string): string {
  const mapping: Record<string, string> = {
    created: "已创建",
    planning: "规划中",
    pending_confirmation: "等待确认",
    ready_for_data_ingestion: "可进入资料接入",
  };

  return mapping[code] ?? code;
}
```

补齐 `app/layout.tsx`、`app/globals.css` 和 shadcn 风格 UI primitives，使正式前端先有稳定的壳、统一的字体、颜色和布局。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd frontend && pnpm vitest run tests/unit/status.test.ts tests/unit/api-client.test.ts`

预期：PASS。

再运行：`cd frontend && pnpm build`

预期：Next.js 项目可构建。

- [ ] **步骤 5：记录本任务 checkpoint**

确认前端骨架、共享 UI 基础和状态映射已经固定，不做 commit。

---

## 任务 6：把 Figma 原型收敛成正式前端页面

**文件：**
- 创建：`frontend/app/research-tasks/new/page.tsx`
- 创建：`frontend/app/research-tasks/[taskId]/page.tsx`
- 创建：`frontend/app/research-plans/[planId]/confirm/page.tsx`
- 创建：`frontend/components/research-task-form.tsx`
- 创建：`frontend/components/task-status-card.tsx`
- 创建：`frontend/components/shared-workspace-summary.tsx`
- 创建：`frontend/components/research-plan-viewer.tsx`
- 创建：`frontend/components/plan-confirmation-actions.tsx`
- 创建：`frontend/tests/e2e/create-task.spec.ts`
- 创建：`frontend/tests/e2e/task-detail.spec.ts`
- 创建：`frontend/tests/e2e/plan-confirmation.spec.ts`

- [ ] **步骤 1：编写失败的测试**

```ts
// frontend/tests/e2e/create-task.spec.ts
import { expect, test } from "@playwright/test";

test("creates a task and opens the detail page", async ({ page }) => {
  await page.route("**/api/v1/research-tasks", async (route) => {
    await route.fulfill({
      json: {
        task_id: "task_001",
        workspace_id: "workspace_001",
        status: "planning",
      },
    });
  });

  await page.goto("/research-tasks/new");
  await page.getByLabel("行业名称").fill("中国新能源汽车行业");
  await page.getByRole("button", { name: "创建研究任务" }).click();
  await expect(page.getByText("task_001")).toBeVisible();
});
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd frontend && pnpm playwright test tests/e2e/create-task.spec.ts`

预期：失败，原因是路由页面、表单组件和 API 调用尚未完成。

- [ ] **步骤 3：编写最少实现代码**

```tsx
// frontend/app/research-tasks/new/page.tsx
import ResearchTaskForm from "@/components/research-task-form";

export default function NewResearchTaskPage() {
  return <ResearchTaskForm />;
}
```

把原型中已经确认的三页迁移为正式页面，并保持以下产品语义：

- 创建研究任务页只负责收集最小输入并触发后端创建任务。
- 任务详情页展示任务状态、Workspace 摘要和下一步操作。
- 研究计划确认页展示研究假设、报告大纲、Agent 分工、阶段计划和门控操作区。

页面组件要继续保留 Figma 原型中的信息层级，但要去掉 demo 感和多余装饰，统一成 `shadcn/ui` 风格。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd frontend && pnpm playwright test tests/e2e/create-task.spec.ts tests/e2e/task-detail.spec.ts tests/e2e/plan-confirmation.spec.ts`

预期：PASS。

再运行：`cd frontend && pnpm build`

预期：正式前端页面可构建。

- [ ] **步骤 5：记录本任务 checkpoint**

确认正式前端页面已替换原型切页逻辑，不做 commit。

---

## 任务 7：做端到端联调、补运行说明和最终验收

**文件：**
- 创建：`frontend/tests/e2e/live-smoke.spec.ts`
- 修改：`README.md`
- 修改：`specs/001-industry-assistant-first-phase/API文档.md`
- 修改：`specs/001-industry-assistant-first-phase/数据模型.md`
- 修改：`backend/.env.example`
- 修改：`frontend/.env.local.example`

- [ ] **步骤 1：编写失败的测试**

```ts
// frontend/tests/e2e/live-smoke.spec.ts
import { expect, test } from "@playwright/test";

test("full stack smoke flow", async ({ page }) => {
  await page.goto("/research-tasks/new");
  await expect(page.getByText("创建行业研究任务")).toBeVisible();
});
```

- [ ] **步骤 2：运行测试验证失败**

运行：

```bash
cd backend && python -m pytest -q
cd frontend && pnpm playwright test tests/e2e/live-smoke.spec.ts
```

预期：至少有一个环节失败，直到后端、前端和环境变量都对齐。

- [ ] **步骤 3：编写最少实现代码**

补齐：

- 本地启动顺序。
- 环境变量说明。
- 后端启动命令。
- 前端启动命令。
- PostgreSQL 和 Redis 启动命令。
- 后端与前端联调顺序。
- 只读计划读取接口或状态映射若有变更，则同步回写到 API 文档和数据模型说明。

- [ ] **步骤 4：运行测试验证通过**

运行：

```bash
docker compose up -d
cd backend && python -m pytest -q
cd frontend && pnpm vitest run tests/unit/status.test.ts tests/unit/api-client.test.ts
cd frontend && pnpm playwright test tests/e2e/create-task.spec.ts tests/e2e/task-detail.spec.ts tests/e2e/plan-confirmation.spec.ts
```

预期：后端测试、前端单测、前端端到端测试全部通过。

- [ ] **步骤 5：记录最终验收点**

确认后端闭环、正式前端、文档和本地运行说明都已经闭合，当前版本可以进入用户审查，不做 commit。

---

## 自检

- [ ] 后端骨架、领域模型、任务流程、计划流程和前端页面都有对应任务。
- [ ] `F0 / F1 / F2` 的范围没有被扩成后续阶段功能。
- [ ] `TaskRunner`、`Celery` 和数据库状态的职责边界清晰，没有互相抢权。
- [ ] 前端三页、共享 UI、状态映射和测试都与 Figma 原型对齐。
- [ ] 没有占位符、空步骤或“后续补充”类措辞。
- [ ] 所有测试命令都对应到实际要创建的测试文件。
- [ ] 类型名、状态名和 API 路径在各任务中保持一致。

---

## 交接

计划已完成并保存到 `docs/superpowers/plans/2026-08-21-industry-assistant-implementation.md`。两种执行方式：

1. **子代理驱动（推荐）** - 每个任务调度一个新的子代理，任务间进行审查，适合后端、前端、测试并行推进。
2. **内联执行** - 在当前会话中使用 `executing-plans` 按任务推进，适合你想一轮一轮看结果。

**选哪种方式？**
