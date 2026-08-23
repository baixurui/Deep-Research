# Domain Context

## Research Task

一次有明确行业、区域、时间范围、研究目标、受众和排除范围的研究工作。

## Report Draft

某个研究任务在一个版本下生成的可审阅报告内容，包含章节、结论、证据绑定和图表资产。

## Claim

报告中的可验证判断或结论。Claim 应能回到 Evidence；没有足够 Evidence 时必须保留风险状态。

## Evidence

从研究资料中抽取的事实、指标或表格记录，用于支撑一个或多个 Claim。

## Source

Evidence 的原始资料来源。Source 的可复查性和合规状态会影响支撑链路风险。

## Evidence Map

面向引用审阅的支撑链路视图，重点回答“哪个 Claim 由哪些 Evidence 和 Source 支撑”。

## Knowledge Graph

面向完整研究语义的关系视图，覆盖研究任务上下文、报告草稿、章节、Claim、Evidence、Source、Chart、实体和补证缺口。它不仅表达引用支撑，也表达实体提及、图表关联、上下文归属和风险关系。

## Graph Snapshot

某个报告草稿在一个时间点的知识图谱快照。快照用于离线审阅、导出和重建幂等性判断；当快照存在但缺少可查询的图谱记录时，应补齐对应的图谱关系。

## Terminate

把任务状态改成 `cancelled`，保留数据库记录和已有产物，用于停止继续推进。

## Delete

物理清除任务及其可级联删除的数据库关联记录。这个动作不是终止；如果要做，还要额外清理磁盘上的导出包、快照和原始文件。
