# 任务 1 简报：搭建后端运行骨架与健康检查

你现在在 `D:\myproject\产品调研\my-project` 工作。先读这份简报——它是你的需求，里面有要逐字使用的精确取值。

## 任务位置

第一阶段后端基础设施。

## 目标

搭建 FastAPI 后端骨架、配置、日志、数据库会话和健康检查接口，提供最小可运行的后端基础设施。

## 必做范围

- 创建后端 FastAPI 骨架。
- 创建配置、日志、数据库会话和路由聚合。
- 创建健康检查接口 `GET /api/v1/health`，返回 `{ "status": "ok" }`。
- 提供最小可运行的 `backend/requirements.txt`、`backend/.env.example`、`docker-compose.yml`、`.env.example`。
- 用 TDD：先写失败测试，再实现最少代码，再验证通过。
- 目录和职责必须保持专注：`main.py`、`core/config.py`、`core/logging.py`、`db/base.py`、`db/session.py`、`api/v1/health.py`、`api/v1/router.py`、`tests/conftest.py`、`tests/api/test_health.py`。

## 已确认的技术基线

- 后端：FastAPI。
- 数据库：PostgreSQL。
- ORM：SQLAlchemy。
- 迁移：Alembic。
- 后台任务：Celery + Redis，但通过 `TaskRunner` 分阶段启用。
- 测试：pytest。
- 前端还不是本任务范围。

## 允许的实现边界

- 允许创建最小的依赖文件和 Docker Compose 文件。
- 允许创建最小的健康检查和数据库会话实现。
- 允许为后续任务预留配置，但不要实现后续资料接入、报告生成、图表、质量门禁、导出或权限后台。

## 不要做的事

- 不要开始正式前端。
- 不要实现任务创建、工作区初始化、计划生成或计划确认。
- 不要实现 Celery 的完整生产编排。
- 不要提交 git commit。

## 你要交付什么

- 直接修改代码文件。
- 运行必要测试。
- 写一个报告文件：`docs/superpowers/plans/task-1-report.md`。

## 报告要求

报告里只写：
- 状态
- 变更文件
- 测试命令
- 测试结果
- 疑虑

## 需要你遵守的格式

完成后只返回：`DONE` / `DONE_WITH_CONCERNS` / `NEEDS_CONTEXT` / `BLOCKED` 之一，以及报告文件路径。
