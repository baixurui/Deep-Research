# 行业信息助手 V1 第一阶段 Spec-Kit 规格

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 将 V1 第一阶段定义为可确认、可执行、可验收的产品规格，只覆盖 `F0 / F1 / F2`。

**架构：** 第一阶段只解决任务级 `Shared Workspace` 初始化、研究任务创建和研究计划确认三件事。规范底座和第一阶段技术方案已经先行固化，本规格只描述产品行为、状态、验收和边界，为后续 `plan` 与 `tasks` 提供稳定输入。

**技术栈：** Markdown 规格文档；无需新增依赖；验证使用文本一致性检查。

---

## 文件结构

**参考：**

- `docs/superpowers/specs/2026-08-20-industry-assistant-spec-backbone-design.md`  
  规范底座，包含 6 个 Agent 总表、阶段门和统一术语。

- `docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-tech-design.md`  
  第一阶段技术方案，包含 `F0 / F1 / F2` 的技术边界、轻量 `API / 数据库 / 评估` 草案和版本边界。

- `specs/prd.md`  
  主 PRD，提供 V1 产品定位、业务闭环、角色、质量门禁和版本规划背景。

**不修改：**

- 不修改代码文件。
- 不修改主 PRD。
- 不修改调研报告。
- 不进入实现计划或代码实现阶段。

---

## 任务 1：锁定第一阶段产品范围

**文件：**

- 创建：`docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md`

- [ ] **步骤 1：写明第一阶段目标**

加入以下说明：

```markdown
第一阶段只实现 `F0 / F1 / F2`：`Shared Workspace` 初始化、研究任务创建、研究计划确认。
```

- [ ] **步骤 2：写明第一阶段不做什么**

加入以下说明：

```markdown
第一阶段不做资料接入、来源与证据表、图表生成、报告生成、质量门禁主流程和版本导出完整实现。
```

- [ ] **步骤 3：验证范围边界**

运行：

```bash
rg -n "F0 / F1 / F2|Shared Workspace|资料接入|报告生成|质量门禁|版本导出" docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md
```

预期：`F0 / F1 / F2` 和不做项均被明确命中。

---

## 任务 2：定义第一阶段用户行为

**文件：**

- 创建：`docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md`

- [ ] **步骤 1：定义创建任务的用户行为**

加入以下用户故事：

```markdown
作为研究员，我希望输入行业、地区、时间范围、研究目的、目标读者和排除范围，以便系统创建可继续推进的研究任务。
```

- [ ] **步骤 2：定义计划确认的用户行为**

加入以下用户故事：

```markdown
作为报告负责人，我希望在系统进入后续研究前确认研究计划和大纲，以便避免研究方向跑偏。
```

- [ ] **步骤 3：定义工作区初始化的用户行为**

加入以下用户故事：

```markdown
作为系统，我希望在任务创建后初始化任务级 `Shared Workspace`，以便后续来源、证据、草稿和图表都有统一承载位置。
```

- [ ] **步骤 4：验证用户行为**

运行：

```bash
rg -n "研究员|报告负责人|Shared Workspace|研究任务|研究计划" docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md
```

预期：三个核心行为均被命中。

---

## 任务 3：定义 `F0 / F1 / F2` 产品流程

**文件：**

- 创建：`docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md`

- [ ] **步骤 1：写 `F0` 行为说明**

加入以下说明：

```markdown
`F0` 的产品目标是创建任务级 `Shared Workspace`，并为来源池、证据池、草稿池、图表池和审核记录建立可追踪的占位结构。
```

- [ ] **步骤 2：写 `F1` 行为说明**

加入以下说明：

```markdown
`F1` 的产品目标是让用户提交最小必填信息，生成任务 ID、任务摘要和初始状态。
```

- [ ] **步骤 3：写 `F2` 行为说明**

加入以下说明：

```markdown
`F2` 的产品目标是由 `ChiefArchitect` 生成研究计划、报告大纲、假设清单、任务分工和阶段编排，并等待用户确认、修改或终止。
```

- [ ] **步骤 4：写状态衔接说明**

加入以下说明：

```markdown
第一阶段的状态衔接为：`created → planning → waiting_confirmation`。
```

- [ ] **步骤 5：验证流程描述**

运行：

```bash
rg -n "created → planning → waiting_confirmation|Shared Workspace|任务 ID|研究计划|报告大纲|假设清单" docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md
```

预期：流程和状态词均被命中。

---

## 任务 4：定义第一阶段验收标准

**文件：**

- 创建：`docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md`

- [ ] **步骤 1：写 `F0` 验收标准**

加入以下验收点：

```markdown
- `Shared Workspace` 可以成功创建。
- 来源池、证据池、草稿池、图表池和审核记录存在占位结构。
- 工作区创建失败时会明确阻断后续流程。
```

- [ ] **步骤 2：写 `F1` 验收标准**

加入以下验收点：

```markdown
- 必填字段缺失时不能创建任务。
- 任务创建成功后能得到任务 ID 和任务摘要。
- 创建结果能进入 `F2` 的计划生成入口。
```

- [ ] **步骤 3：写 `F2` 验收标准**

加入以下验收点：

```markdown
- 系统能生成研究计划和报告大纲。
- 用户能确认、修改或终止计划。
- 未确认前不能进入后续资料接入。
```

- [ ] **步骤 4：验证验收标准**

运行：

```bash
rg -n "工作区创建|任务 ID|任务摘要|研究计划|报告大纲|确认|终止" docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md
```

预期：三个阶段的验收点均命中。

---

## 任务 5：定义第一阶段的非目标

**文件：**

- 创建：`docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md`

- [ ] **步骤 1：写出明确非目标**

加入以下说明：

```markdown
第一阶段不负责资料接入、来源与证据表、图表和报告生成、质量门禁和版本导出完整流程。
```

- [ ] **步骤 2：写出保留项**

加入以下说明：

```markdown
虽然不实现上述能力，但第一阶段需要保留对象占位、状态占位和交接信息，以便后续阶段接续。
```

- [ ] **步骤 3：验证非目标**

运行：

```bash
rg -n "不负责|不做|保留对象|状态占位|交接信息" docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md
```

预期：非目标和保留项都被命中。

---

## 自检

- [ ] 本规格只覆盖 `F0 / F1 / F2`。
- [ ] 用户行为、流程、验收和非目标都已明确。
- [ ] 没有出现占位符、空步骤或“后续补充”类措辞。
- [ ] 没有把后续阶段写入当前阶段。
- [ ] 文档结构与前置规范底座、技术方案一致。

---

## 交接

规格已完成并保存到 `docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-spec.md`。下一步进入第一阶段技术方案的实现计划拆分，或直接转入 `/speckit.plan`。

**选哪种方式？**
