# 行业信息助手文档结构化补强实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 对调研报告和 PRD 做结构化补强，统一 Agent 口径，补齐对象模型、状态机、质量路由、竞品事实表和合规执行表。

**架构：** 保留现有两份 Markdown 的主线结构，在原章节附近增量插入表格和规则。调研报告负责事实、竞品、市场和合规判断；PRD 负责产品对象、状态、功能边界、验收和指标定义。

**技术栈：** Markdown 文档，无代码依赖。验证方式为文档关键词、结构和术语一致性检查。

---

## 文件结构

- 修改：`specs/research/行业信息助手-产品调研报告.md`
  - 统一 6 个 Agent。
  - 扩展竞品事实表和国内替代方案。
  - 增加事实 / 推断 / 建议分层。
  - 量化质量指标。
  - 增加合规执行表。
- 修改：`specs/prd.md`
  - 收紧架构基线。
  - 增加核心对象模型和任务状态机。
  - 将 CodeWizard / 基础图表能力纳入 MVP。
  - 产品化 CriticMaster 质量路由。
  - 补 F3 输入限制、验收标准和指标定义。
- 修改：`docs/superpowers/specs/2026-08-14-industry-assistant-docs-improvement-design.md`
  - 仅作为已批准规格，不再改动。

---

### 任务 1：补强调研报告竞品与合规

**文件：**
- 修改：`specs/research/行业信息助手-产品调研报告.md`

- [ ] **步骤 1：扩展竞品分析表**

在第 4 章中替换原有直接竞品表和相邻竞品表，使表格包含：产品、核心功能、目标客户、交付物、引用、文件库、企业权限、价格 / 部署、差异与启示、证据来源。

- [ ] **步骤 2：补充国内替代方案**

在替代方案后增加国内替代方案表，覆盖秘塔 AI 搜索、Kimi 探索版、通义 / 夸克、飞书 / 钉钉知识库 AI、万得 / Choice、企查查 / 天眼查。

- [ ] **步骤 3：统一 6 个 Agent**

将产品形态章节的多智能体分工统一为 6 个：ChiefArchitect、DeepScout、DataAnalyst、CodeWizard、LeadWriter、CriticMaster。

- [ ] **步骤 4：增加依据强度说明**

在最终建议前增加事实 / 推断 / 建议分层表，说明文档中不同类型结论的使用方式。

- [ ] **步骤 5：量化质量指标**

更新第 11 章质量指标，增加 MVP 门槛列和关键指标定义。

- [ ] **步骤 6：增强合规可执行性**

在第 6.5 节后增加合规执行表，覆盖版权展示、快照保留、上传授权、删除机制、个人信息和受限来源。

---

### 任务 2：补强 PRD 对象、状态和功能边界

**文件：**
- 修改：`specs/prd.md`

- [ ] **步骤 1：收紧架构基线**

把第 2.4 节改为产品约束表达，不展开具体技术组件。

- [ ] **步骤 2：新增核心对象模型**

在第 6 章详细功能描述前增加核心对象模型章节，定义 Source、Evidence、Claim、ReportSection、QualityIssue、WorkspaceArtifact、ResearchState。

- [ ] **步骤 3：新增任务状态机**

在核心对象模型后增加任务状态机，说明状态、进入条件、退出条件和失败处理。

- [ ] **步骤 4：CodeWizard 图表能力进入 MVP**

更新 F0、F5、功能列表、MoSCoW 和 v1.1 候选能力，使基础图表进入 MVP，而非 Could。

- [ ] **步骤 5：产品化 CriticMaster 质量路由**

在 F7 质量门禁中增加 critical / major / minor 分级、问题类型和回流规则。

- [ ] **步骤 6：补 F3 输入限制**

在 F3 资料接入中增加 URL 数量、文件数量、文件大小、文件类型、来源上限、重试和超时策略。

---

### 任务 3：补强 PRD 验收与指标定义

**文件：**
- 修改：`specs/prd.md`

- [ ] **步骤 1：补充验收标准**

新增 AC-F3-03、AC-F3-04、AC-F3-05、AC-F5-03、AC-F7-03、AC-F8-03、AC-F8-04。

- [ ] **步骤 2：明确指标定义**

在第 11 章增加指标定义表，覆盖初稿可用率、人工抽检引用有效率、关键 Claim、Tier 1 / Tier 2 来源占比、数字类结论口径完整率。

- [ ] **步骤 3：统一术语格式**

确保首次出现使用英文（中文）格式，后续术语一致。

---

### 任务 4：验证文档一致性

**文件：**
- 检查：`specs/research/行业信息助手-产品调研报告.md`
- 检查：`specs/prd.md`

- [ ] **步骤 1：检查 Agent 数量**

运行：`rg "研究经理 Agent|信息检索 Agent|行业分析 Agent|数据处理 Agent|可视化 Agent|证据审计 Agent|报告编辑 Agent" specs/research specs/prd`

预期：没有旧 7 Agent 口径残留。

- [ ] **步骤 2：检查核心对象术语**

运行：`rg "Source|Evidence|Claim|ReportSection|QualityIssue|WorkspaceArtifact|ResearchState" specs/prd.md`

预期：所有核心对象均出现。

- [ ] **步骤 3：检查质量路由术语**

运行：`rg "critical|major|minor|回流|阻断" specs/prd.md`

预期：质量分级和路由规则均出现。

- [ ] **步骤 4：检查图表进入 MVP**

运行：`rg "基础图表|CodeWizard|趋势图|玩家对比图|产业链图" specs/prd.md specs/research/行业信息助手-产品调研报告.md`

预期：基础图表在 PRD 的 P0 / Must 或 MVP 范围中出现，不再只作为 Could。

---

## 自检

- 规格覆盖度：已覆盖用户批准的所有调研报告和 PRD 改造项。
- 占位符扫描：计划中没有待定、TODO、后续实现等占位符。
- 类型一致性：Agent、Source、Evidence、Claim、ReportSection、QualityIssue、WorkspaceArtifact、ResearchState 命名一致。
