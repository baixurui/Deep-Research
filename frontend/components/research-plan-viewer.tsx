import type { ReactNode } from "react";

import type { ResearchPlan } from "../lib/types";

type DisplayItem = {
  title: string;
  description?: string;
  meta?: string;
};

type ResearchPlanViewerProps = {
  plan: ResearchPlan;
};

export function ResearchPlanViewer({ plan }: ResearchPlanViewerProps) {
  const hypotheses = normalizeList(plan.hypotheses, "假设");
  const outline = normalizeOutline(plan.outline);
  const agents = normalizeRecord(plan.agent_split);
  const phases = normalizeList(plan.stage_plan, "阶段");

  return (
    <div className="space-y-5">
      <PlanSection num="01" title="研究假设">
        <div className="space-y-3">
          {hypotheses.length > 0 ? hypotheses.map((item) => <DisplayRow key={`${item.title}-${item.description}`} item={item} />) : <EmptyText />}
        </div>
      </PlanSection>

      <PlanSection num="02" title="报告大纲">
        <div className="space-y-3">
          {outline.length > 0 ? outline.map((item) => <DisplayRow key={`${item.title}-${item.description}`} item={item} />) : <EmptyText />}
        </div>
      </PlanSection>

      <PlanSection num="03" title="Agent 分工">
        <div className="grid gap-3 sm:grid-cols-2">
          {agents.length > 0 ? (
            agents.map((item) => (
              <article key={item.title} className="rounded-lg border border-slate-200 bg-white px-4 py-3">
                <p className="font-mono text-sm font-semibold text-indigo-600">{item.title}</p>
                {item.description && <p className="mt-2 text-xs leading-5 text-slate-500">{item.description}</p>}
              </article>
            ))
          ) : (
            <EmptyText />
          )}
        </div>
      </PlanSection>

      <PlanSection num="04" title="阶段计划">
        <div className="space-y-3">
          {phases.length > 0 ? (
            phases.map((item, index) => (
              <div key={`${item.title}-${index}`} className="flex items-start gap-3">
                <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-xs font-mono font-bold text-indigo-700">
                  {item.meta ?? String(index + 1).padStart(2, "0")}
                </span>
                <div>
                  <p className="text-sm font-semibold text-slate-800">{item.title}</p>
                  {item.description && <p className="mt-1 text-xs leading-5 text-slate-500">{item.description}</p>}
                </div>
              </div>
            ))
          ) : (
            <EmptyText />
          )}
        </div>
      </PlanSection>

      <PlanSection num="05" title="交接对象">
        <p className="text-sm text-slate-700">{plan.handoff_to || "HumanReviewer"}</p>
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

function DisplayRow({ item }: { item: DisplayItem }) {
  return (
    <div className="border-b border-slate-100 pb-3 last:border-0 last:pb-0">
      <p className="text-sm font-semibold text-slate-800">{item.title}</p>
      {item.description && <p className="mt-1 text-xs leading-5 text-slate-500">{item.description}</p>}
    </div>
  );
}

function EmptyText() {
  return <p className="text-sm text-slate-400">暂无内容</p>;
}

function normalizeList(items: unknown[], fallbackTitle: string): DisplayItem[] {
  return items.map((item, index) => {
    if (isRecord(item)) {
      const title =
        readString(item, ["title", "label", "statement", "name", "phase"]) ?? `${fallbackTitle} ${String(index + 1).padStart(2, "0")}`;
      const description = readString(item, ["description", "detail", "validation_path", "responsibility"]) ?? stringifyRecord(item, ["id", "title", "label", "statement", "name", "phase"]);
      const meta = readString(item, ["phase", "id"]);
      return { title, description, meta };
    }

    return { title: `${fallbackTitle} ${String(index + 1).padStart(2, "0")}`, description: stringifyValue(item) };
  });
}

function normalizeOutline(outline: Record<string, unknown>): DisplayItem[] {
  const sections = outline.sections;
  if (Array.isArray(sections)) {
    return normalizeList(sections, "章节");
  }

  return normalizeRecord(outline);
}

function normalizeRecord(record: Record<string, unknown>): DisplayItem[] {
  return Object.entries(record).map(([title, value]) => ({
    title,
    description: stringifyValue(value)
  }));
}

function readString(record: Record<string, unknown>, keys: string[]): string | undefined {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === "string" || typeof value === "number") {
      return String(value);
    }
  }

  return undefined;
}

function stringifyRecord(record: Record<string, unknown>, excludedKeys: string[]): string | undefined {
  const parts = Object.entries(record)
    .filter(([key]) => !excludedKeys.includes(key))
    .map(([key, value]) => `${key}: ${stringifyValue(value)}`)
    .filter((value) => value.trim().length > 0);

  return parts.length > 0 ? parts.join("；") : undefined;
}

function stringifyValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "";
  }
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return value.map((item) => stringifyValue(item)).filter(Boolean).join("、");
  }
  if (isRecord(value)) {
    return Object.entries(value)
      .map(([key, nestedValue]) => `${key}: ${stringifyValue(nestedValue)}`)
      .join("；");
  }

  return String(value);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
