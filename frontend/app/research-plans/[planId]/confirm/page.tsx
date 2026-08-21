import { PlanConfirmationActions } from "../../../../components/plan-confirmation-actions";
import { ResearchPlanViewer } from "../../../../components/research-plan-viewer";
import { Badge } from "../../../../components/ui/badge";

export default async function ResearchPlanConfirmPage({ params }: { params: Promise<{ planId: string }> }) {
  const { planId } = await params;

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">任务管理 / {planId} / 研究计划确认</p>
          <h1 className="text-3xl font-semibold tracking-tight text-slate-950">研究计划确认</h1>
          <p className="text-sm text-slate-500">由 <span className="font-mono text-indigo-600">ChiefArchitect</span> 生成 · 2024-11-18 09:41</p>
        </div>
        <Badge className="bg-amber-50 text-amber-700">等待确认</Badge>
      </header>

      <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
        <p className="text-xs font-medium text-amber-800">阶段门控：未确认研究计划前，系统将阻止进入资料接入阶段。</p>
      </div>

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <ResearchPlanViewer />
        <PlanConfirmationActions />
      </section>
    </main>
  );
}
