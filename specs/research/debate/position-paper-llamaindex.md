# Position Paper: 检索与知识处理基线

> 代言人：检索方案评估者  
> 推荐：LlamaIndex 作为 MVP 检索与知识处理基线

---

## 1. 架构总览

LlamaIndex 位于规范化文档和业务证据层之间，负责文档切分、索引、元数据过滤、
向量召回和候选片段返回。Claim 级证据绑定不交给框架自动完成。

```mermaid
graph TD
  A[Document] --> B[Chunk/Node]
  B --> C[Index]
  C --> D[Retriever]
  D --> E[Evidence Candidate]
  E --> F[Evidence Store]
```

## 2. 核心能力清单

- 稳定支持：多文档摄取、节点化、元数据保留。
- 稳定支持：向量检索、过滤检索、source nodes 返回。
- 适合 MVP：快速验证资料入库、召回和引用回溯。
- 不直接支持：Claim 级引用正确性、证据审计和业务质量门禁。

## 3. 数据模型

关键对象：

- Document：清洗后的文档文本与结构。
- Node：检索粒度片段，保留来源、页码、标题、时间等元数据。
- Evidence Candidate：可进入证据表的候选片段。
- Retrieval Run：一次召回记录，用于回放和质量分析。

## 4. 扩展点

- 可替换底层解析器和向量存储。
- 可增加 reranker、关键词检索、元数据过滤。
- 可按来源可信度、发布时间和文档类型做过滤。

## 5. 改造成本估算

| 改造项 | 估算 | 风险 |
|---|---:|---|
| 基础摄取和索引 | 2-4 人日 | 低 |
| 元数据贯穿 | 2-3 人日 | 中 |
| Evidence Candidate 生成 | 3-5 人日 | 中 |
| Claim-Evidence 绑定 | 4-7 人日 | 高 |

总估算：11-19 人日。

## 6. 致命缺陷自述

1. source nodes 不等于 Claim 级引用，容易形成“看似可追溯”的假象。
2. 对复杂 PDF、Excel 和表格数据的可靠性取决于上游解析质量。
3. 框架抽象较多，版本演进快，深度绑定高级特性有维护风险。

## 7. 集成可行性

- 与 LangGraph：可配合，作为检索节点或工具节点被调用。
- 与 Crawl4AI/MarkItDown：可配合，消费规范化 Document。
- 与自研 Evidence Store：必须通过稳定 ID 和元数据桥接。

## 总结

LlamaIndex 最适合 MVP 快速跑通知识处理闭环。Haystack 更适合后续生产级管线治理，
纯自研则应限定在 Evidence、Claim 和质量审计层，不应一开始自研整条检索链路。