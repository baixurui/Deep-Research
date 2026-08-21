import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";

const flowText = "创建任务 → 初始化工作区 → 生成研究计划 → 用户确认";
const fields = [
  { label: "行业名称", placeholder: "例：中国新能源汽车行业", type: "input" },
  { label: "研究地区", placeholder: "例：中国大陆、长三角地区", type: "input" },
  { label: "时间范围", placeholder: "例：2022 年 — 2024 年", type: "input" },
  { label: "研究目的", placeholder: "例：评估市场规模、竞争格局及未来进入机会。", type: "textarea" },
  { label: "目标读者", placeholder: "例：投资委员会成员、行业分析师", type: "input" },
  { label: "排除范围", placeholder: "例：不涉及海外市场、不分析零部件供应链", type: "textarea" }
];

export function ResearchTaskForm() {
  return (
    <section className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_320px]">
      <form className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="space-y-5 px-6 py-6">
          {fields.map((field) => (
            <label key={field.label} className="block space-y-2">
              <span className="text-sm font-medium text-slate-700">{field.label}</span>
              {field.type === "textarea" ? (
                <Textarea rows={field.label === "研究目的" ? 4 : 3} placeholder={field.placeholder} />
              ) : (
                <Input placeholder={field.placeholder} />
              )}
            </label>
          ))}
        </div>
        <div className="border-t border-slate-100 bg-slate-50 px-6 py-5">
          <p className="mb-4 text-xs text-slate-500">提交后将自动创建 Shared Workspace 并触发 ChiefArchitect 生成研究计划。</p>
          <Button type="button" className="bg-indigo-600 hover:bg-indigo-700">创建研究任务</Button>
        </div>
      </form>

      <aside className="space-y-5">
        <section className="rounded-xl border border-slate-200 bg-white px-5 py-4">
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">第一阶段流程</p>
          <p className="mt-3 text-sm font-medium text-slate-700">{flowText}</p>
          <div className="mt-4 space-y-3 text-sm text-slate-500">
            {flowText.split(" → ").map((step, index) => (
              <div key={step} className="flex items-center gap-3">
                <span className="flex size-7 items-center justify-center rounded-full bg-indigo-50 text-xs font-mono font-bold text-indigo-700">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <span>{step}</span>
              </div>
            ))}
          </div>
        </section>
        <section className="rounded-xl border border-indigo-100 bg-indigo-50 px-5 py-4 text-xs leading-6 text-indigo-700">
          行业名称越精确，AI 规划质量越高；研究目的请包含具体问题；排除范围有助于缩短研究周期。
        </section>
      </aside>
    </section>
  );
}
