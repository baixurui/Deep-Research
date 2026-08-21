# 行业信息助手 V1 第一阶段实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 将已确认的规范底座和第一阶段技术方案，整理成可直接进入 Spec-Kit 的第一阶段实现计划。

**架构：** 本计划仍是文档改造任务，不涉及代码实现。`docs/superpowers/specs/2026-08-20-industry-assistant-spec-backbone-design.md` 承载规范底座，`docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-tech-design.md` 承载第一阶段技术方案，`docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md` 负责把这些材料拆成可执行的 Spec-Kit 输入骨架。

**技术栈：** Markdown 文档；无需新增依赖；验证使用文本一致性检查。

---

## 文件结构

**创建：**

- `docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md`  
  第一阶段实现计划。需要把规范底座、技术方案和后续 Spec-Kit 入口整理成按任务执行的计划骨架。

**参考：**

- `docs/superpowers/specs/2026-08-20-industry-assistant-spec-backbone-design.md`  
  规范底座，包含 6 个 Agent 的总表、第一阶段阶段门和统一术语。

- `docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-tech-design.md`  
  第一阶段技术方案，包含目录、`F0 / F1 / F2` 技术边界、轻量 `API / 数据库 / 评估` 草案和版本边界。

- `specs/prd.md`  
  已完成的主 PRD，提供产品范围、业务闭环、角色、质量门禁和版本规划背景。

- `docs/superpowers/plans/2026-08-18-industry-assistant-prd-improvement.md`  
  既有计划样例，用于对齐写法、任务粒度和验证风格。

**不修改：**

- 不修改代码文件。
- 不修改 `specs/prd.md`。
- 不修改调研报告。
- 不直接进入 `/speckit.specify`、`/speckit.plan`、`/speckit.tasks` 的执行阶段。

---

## 任务 1：锁定第一阶段输入材料

**文件：**

- 创建：`docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md`

- [ ] **步骤 1：写清计划依赖**

在计划开头列出本计划依赖的三份材料：

```markdown
- 规范底座：`docs/superpowers/specs/2026-08-20-industry-assistant-spec-backbone-design.md`
- 第一阶段技术方案：`docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-tech-design.md`
- 主 PRD：`specs/prd.md`
```

说明本计划只把这些材料整理为 Spec-Kit 可执行输入，不再扩写新的产品范围。

- [ ] **步骤 2：确认第一阶段目标**

加入一句明确目标：

```markdown
第一阶段只进入 `F0 / F1 / F2` 的 Spec-Kit 准备，不做资料接入、报告生成、图表生成和质量门禁主流程。
```

- [ ] **步骤 3：验证输入边界**

运行：

```bash
rg -n "F0 / F1 / F2|Shared Workspace|Spec-Kit|资料接入|报告生成|质量门禁" docs/superpowers/specs/2026-08-20-industry-assistant-first-phase-tech-design.md
```

预期：`F0 / F1 / F2`、`Shared Workspace` 和 `Spec-Kit` 命中，后续阶段能力只出现在“不做什么”或“留白”区域。

---

## 任务 2：整理第一阶段目录为执行骨架

**文件：**

- 创建：`docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md`

- [ ] **步骤 1：写出计划结构**

在计划文件中加入以下骨架章节：

```markdown
## 1. 锁定输入材料
## 2. 收敛第一阶段目标
## 3. 整理规范底座
## 4. 整理第一阶段技术方案
## 5. 准备 Spec-Kit 输入
## 6. 验证范围与术语
## 7. 进入 `specify / plan / tasks`
```

- [ ] **步骤 2：补每章职责**

为每章补一句职责说明，例如：

```markdown
- 第 1 章：确认本计划的唯一输入来源。
- 第 2 章：明确第一阶段不扩展到后续模块。
- 第 3 章：将 6 个 Agent 契约、阶段门和术语统一成底座。
- 第 4 章：将 `F0 / F1 / F2` 和轻量 `API / 数据库 / 评估` 草案写成可执行目录。
- 第 5 章：把目录转换为 `specify / plan / tasks` 需要的输入。
- 第 6 章：检查范围是否仍然只聚焦第一阶段。
- 第 7 章：进入 Spec-Kit 执行入口。
```

- [ ] **步骤 3：验证骨架完整**

运行：

```bash
rg -n "锁定输入材料|收敛第一阶段目标|整理规范底座|准备 Spec-Kit 输入|进入 `specify / plan / tasks`" docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md
```

预期：章节标题和职责说明均命中。

---

## 任务 3：补输入材料引用和版本关系

**文件：**

- 创建：`docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md`

- [ ] **步骤 1：列出输入材料关系**

增加一个表格，说明每个输入材料在本计划中的作用：

```markdown
| 输入材料 | 作用 |
|---|---|
| 规范底座 | 提供 6 个 Agent 总表、阶段门、术语和规则 |
| 第一阶段技术方案 | 提供 `F0 / F1 / F2` 技术边界、轻量草案和版本边界 |
| 主 PRD | 提供产品范围、业务闭环、角色和验收背景 |
```

- [ ] **步骤 2：补版本关系说明**

加入以下说明：

```markdown
本计划不修改版本规划，只把已确认的 V1 第一阶段内容整理为可进入 Spec-Kit 的输入；V2 / V3 / V4 只作为边界存在，不拆任务。
```

- [ ] **步骤 3：验证版本与引用**

运行：

```bash
rg -n "规范底座|第一阶段技术方案|V2 / V3 / V4|Spec-Kit" docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md
```

预期：输入材料和版本边界均被命中。

---

## 任务 4：补计划的质量门控

**文件：**

- 创建：`docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md`

- [ ] **步骤 1：定义计划完成标准**

加入以下完成标准：

```markdown
- 规范底座已作为稳定输入。
- 第一阶段技术方案已可直接转成 Spec-Kit 目录。
- `F0 / F1 / F2` 的范围、边界和验收已明确。
- 轻量 `API / 数据库 / 评估` 草案不再扩展为全量工程设计。
```

- [ ] **步骤 2：定义计划失败标准**

加入以下失败标准：

```markdown
- 如果计划把 `F3-F9` 写成当前阶段任务，则视为失败。
- 如果计划开始扩写代码实现，则视为失败。
- 如果计划无法说明后续 `specify / plan / tasks` 的入口，则视为失败。
```

- [ ] **步骤 3：验证质量门控**

运行：

```bash
rg -n "完成标准|失败标准|F3-F9|specify / plan / tasks" docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md
```

预期：完成标准和失败标准均命中。

---

## 任务 5：补执行入口和后续动作

**文件：**

- 创建：`docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md`

- [ ] **步骤 1：写 Spec-Kit 入口说明**

在计划末尾加入：

```markdown
当本计划确认后，下一步进入 `/speckit.specify`，再进入 `/speckit.plan`，最后进入 `/speckit.tasks`。
```

- [ ] **步骤 2：写执行方式建议**

加入：

```markdown
建议采用 `subagent-driven-development` 或 `executing-plans` 按任务推进，每个任务完成后先做文本验证，再进入下一任务。
```

- [ ] **步骤 3：验证入口说明**

运行：

```bash
rg -n "`/speckit.specify`|`/speckit.plan`|`/speckit.tasks`|subagent-driven-development|executing-plans" docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md
```

预期：三个入口和执行方式建议均命中。

---

## 自检

- [ ] 计划只覆盖第一阶段，不把后续阶段写进当前执行项。
- [ ] 计划明确依赖规范底座和技术方案，不重复写产品需求。
- [ ] 计划中所有验证命令都对应实际文本。
- [ ] 计划结构与既有文档风格一致。
- [ ] 没有占位符、空步骤或“后续补充”类措辞。

---

## 交接

计划已完成并保存到 `docs/superpowers/plans/2026-08-20-industry-assistant-first-phase.md`。两种执行方式：

1. **子代理驱动（推荐）** - 每个任务调度一个新的子代理，任务间进行审查，快速迭代。
2. **内联执行** - 在当前会话中使用 `executing-plans` 执行任务，批量执行并设有检查点。

**选哪种方式？**
