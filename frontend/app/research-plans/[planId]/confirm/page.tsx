import { notFound } from "next/navigation";

import { PlanConfirmationActions } from "../../../../components/plan-confirmation-actions";
import { ResearchPlanViewer } from "../../../../components/research-plan-viewer";
import { Badge } from "../../../../components/ui/badge";
import { ApiError, getResearchPlan } from "../../../../lib/api-client";
import { planStatusBadgeClass, planStatusLabel } from "../../../../lib/status";

export default async function ResearchPlanConfirmPage({ params }: { params: Promise<{ planId: string }> }) {
  const { planId } = await params;
  const plan = await loadPlan(planId);

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">任务管理 / {plan.task_id} / 研究计划确认</p>
          <h1 className="text-3xl font-semibold tracking-tight text-slate-950">研究计划确认</h1>
          <p className="text-sm text-slate-500">
            由 <span className="font-mono text-indigo-600">ChiefArchitect</span> 生成
            {plan.created_at ? ` / ${formatDateTime(plan.created_at)}` : ""}
          </p>
        </div>
        <Badge className={planStatusBadgeClass(plan.status)}>{planStatusLabel(plan.status)}</Badge>
      </header>

      {plan.status === "waiting_confirmation" && (
        <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
          <p className="text-xs font-medium text-amber-800">阶段门控：未确认研究计划前，系统不会进入资料接入阶段。</p>
        </div>
      )}

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <ResearchPlanViewer plan={plan} />
        <PlanConfirmationActions planId={plan.plan_id} taskId={plan.task_id} planStatus={plan.status} />
      </section>
    </main>
  );
}

async function loadPlan(planId: string) {
  try {
    return await getResearchPlan(planId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      notFound();
    }
    throw error;
  }
}

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  }).format(date);
}
