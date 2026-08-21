import type { ReactNode } from "react";

export const researchPlan = {
  hypothesis:
    "中国新能源汽车行业正处于从政策驱动向市场驱动的转型节点，头部品牌具备规模壁垒，但中段价位市场存在结构性进入窗口。预计 2024—2026 年市场集中度将进一步提升。",
  outline: [
    ["第一章", "行业概览与政策环境", "市场规模、渗透率趋势、核心政策梳理"],
    ["第二章", "竞争格局分析", "主要玩家市场份额、定位与战略对比"],
    ["第三章", "消费者需求研究", "购车动机、价格敏感度、品类偏好"],
    ["第四章", "技术与供应链", "电池技术路线、智能驾驶竞争维度"],
    ["第五章", "进入机会评估", "目标细分、时机判断、风险矩阵"],
    ["第六章", "结论与建议", "战略选项、优先行动项"]
  ],
  agents: [
    ["ChiefArchitect", "主规划", "研究计划、假设制定、阶段编排、Agent 分工"],
    ["DeepScout", "来源搜集 / 递归溯源", "原始来源发现、溯源验证、来源池写入"],
    ["DataAnalyst", "结构化抽取 / 分析", "数据清洗、指标计算、证据池写入"],
    ["CodeWizard", "图表 / 可视化", "图表生成、数据可视化资产输出至图表池"],
    ["LeadWriter", "报告生成 / 润色", "章节撰写、报告结构化输出、草稿池维护"],
    ["CriticMaster", "质量门禁 / 审校", "事实核查、逻辑一致性校验、审核记录写入"]
  ],
  phases: [
    ["P1", "来源采集", "3—5 天", "DeepScout"],
    ["P2", "数据分析", "2—3 天", "DataAnalyst、CodeWizard"],
    ["P3", "报告生成", "2—3 天", "LeadWriter"],
    ["P4", "质量审校", "1 天", "CriticMaster"]
  ],
  handoffTarget: "投资委员会研究主管 · 分发给投委全体委员"
};

export function ResearchPlanViewer() {
  return (
    <div className="space-y-5">
      <PlanSection num="01" title="研究假设">
        <p className="text-sm leading-7 text-slate-700">{researchPlan.hypothesis}</p>
      </PlanSection>

      <PlanSection num="02" title="报告大纲">
        <div className="space-y-3">
          {researchPlan.outline.map(([chapter, title, description]) => (
            <div key={chapter} className="flex gap-4 border-b border-slate-100 pb-3 last:border-0 last:pb-0">
              <span className="w-14 shrink-0 text-xs font-mono text-slate-400">{chapter}</span>
              <div>
                <p className="text-sm font-semibold text-slate-800">{title}</p>
                <p className="mt-1 text-xs text-slate-400">{description}</p>
              </div>
            </div>
          ))}
        </div>
      </PlanSection>

      <PlanSection num="03" title="Agent 分工">
        <div className="grid gap-3 sm:grid-cols-2">
          {researchPlan.agents.map(([name, role, responsibility]) => (
            <article key={name} className="rounded-lg border border-slate-200 bg-white px-4 py-3">
              <p className="font-mono text-sm font-semibold text-indigo-600">{name}</p>
              <p className="mt-1 text-xs font-medium text-slate-600">{role}</p>
              <p className="mt-2 text-xs leading-5 text-slate-400">{responsibility}</p>
            </article>
          ))}
        </div>
      </PlanSection>

      <PlanSection num="04" title="阶段计划">
        <div className="space-y-3">
          {researchPlan.phases.map(([phase, label, duration, agents]) => (
            <div key={phase} className="flex items-start gap-3">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-xs font-mono font-bold text-indigo-700">
                {phase}
              </span>
              <div>
                <p className="text-sm font-semibold text-slate-800">{label} <span className="font-mono text-xs font-normal text-slate-400">{duration}</span></p>
                <p className="mt-1 text-xs font-mono text-indigo-600">{agents}</p>
              </div>
            </div>
          ))}
        </div>
      </PlanSection>

      <PlanSection num="05" title="交接对象">
        <p className="text-sm text-slate-700">{researchPlan.handoffTarget}</p>
      </PlanSection>
    </div>
  );
}

function PlanSection({ num, title, children }: { num: string; title: string; children: ReactNode }) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center gap-3 border-b border-slate-100 px-6 py-4">
        <span className="text-xs font-mono font-bold text-slate-300">{num}</span>
        <h2 className="text-sm font-semibold text-slate-800">{title}</h2>
      </div>
      <div className="px-6 py-5">{children}</div>
    </section>
  );
}
