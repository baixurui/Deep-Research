# Debate Transcript: 架构基线法庭辩论纪要

> 日期：2026-08-11  
> 输入：`specs/research/行业信息助手-产品调研报告.md`

---

## Round 1 · 代言人主张

### 编排代言人

推荐 LangGraph 作为 6 周 MVP 的主编排基线。理由是行业研究流程需要状态、分支、
人审中断、失败重试和章节重跑。但 2 周原型可先用显式 pipeline 模拟固定流程。

### 检索代言人

推荐 LlamaIndex 作为知识处理基线。它能较快建立 Document、Node、Index、Retriever、
source nodes 的闭环。但 Claim 级引用必须由应用层自研。

### 数据接入代言人

推荐 Crawl4AI + Playwright + MarkItDown。三者覆盖网页、动态页面和文件解析。但默认路径
必须收缩为白名单来源、指定 URL 和用户上传。

---

## Round 1 · 红队质疑

1. 该组合容易把 MVP 变成平台工程，偏离“30 分钟可审阅报告”的验证目标。
2. 工具组合不能自然解决证据是否支撑结论的问题。
3. 如果人审成本过高，所谓自动生成只是把写作负担变成审错负担。

---

## Round 1 · 代言人回应

### 编排回应

接受降级。2 周原型不强制完整 LangGraph，只要求流程状态和人工确认点的对象边界清晰。
6 周 MVP 再引入图编排支撑重跑、恢复和审计。

### 检索回应

同意 source nodes 不是证据。最终架构必须显式区分 Chunk、Evidence Candidate、Evidence、Claim，
并让质量门禁检查 Claim-Evidence 对齐。

### 数据接入回应

同意收缩抓取范围。MVP 默认不做开放互联网深度爬取，只做白名单、指定 URL 和上传资料；
Playwright 作为兜底能力。

---

## Round 2 · 集成评估

组合可行，但 Lead 只能批准收缩版 MVP：固定行业进入研究模板、半自动人审、明确证据对象。
最小闭环应先证明可追溯报告流水线，而不是通用 Agent 平台。

---

## Lead 观察结论

- LangGraph 可作为架构基线，但不能让编排先行吞掉产品验证。
- LlamaIndex 可作为检索基线，但 Evidence 和 Claim 是核心自研资产。
- 三件套数据接入合理，但必须有合规门禁和失败降级。
- MVP 的核心不是“自动搜很多”，而是“每条关键结论可被审”。
