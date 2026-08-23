"use client";

import { Loader2, Send } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { createResearchTask, generateResearchPlan, isGeneratedResearchPlan, translateApiErrorMessage } from "../lib/api-client";
import { isReportTemplateKey, reportTemplateOptions } from "../lib/status";
import type { ReportTemplateKey } from "../lib/types";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";

type FieldName = "industry_name" | "region" | "time_range" | "research_goal" | "target_audience" | "exclusion_scope";

type FieldConfig = {
  name: FieldName;
  label: string;
  placeholder: string;
  type: "input" | "textarea";
  maxLength: number;
};

type SubmitState = "idle" | "creating" | "planning";

const flowText = "创建任务 -> 初始化工作区 -> 生成研究计划 -> 用户确认";
const fields: FieldConfig[] = [
  { name: "industry_name", label: "行业名称", placeholder: "例：中国新能源汽车行业", type: "input", maxLength: 255 },
  { name: "region", label: "研究地区", placeholder: "例：中国大陆、长三角地区", type: "input", maxLength: 255 },
  { name: "time_range", label: "时间范围", placeholder: "例：2022 年 - 2024 年", type: "input", maxLength: 255 },
  {
    name: "research_goal",
    label: "研究目的",
    placeholder: "例：评估市场规模、竞争格局及未来进入机会。",
    type: "textarea",
    maxLength: 2000
  },
  { name: "target_audience", label: "目标读者", placeholder: "例：投资委员会成员、行业分析师", type: "input", maxLength: 255 },
  {
    name: "exclusion_scope",
    label: "排除范围",
    placeholder: "例：不涉及海外市场、不分析零部件供应链",
    type: "textarea",
    maxLength: 2000
  }
];

export function ResearchTaskForm() {
  const router = useRouter();
  const [submitState, setSubmitState] = useState<SubmitState>("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [createdTaskPath, setCreatedTaskPath] = useState<string | null>(null);
  const [selectedTemplate, setSelectedTemplate] = useState<ReportTemplateKey>("industry_entry");
  const isSubmitting = submitState !== "idle";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);

    setErrorMessage(null);
    setCreatedTaskPath(null);
    setSubmitState("creating");

    try {
      const task = await createResearchTask({
        industry_name: getRequiredFormValue(formData, "industry_name"),
        region: getRequiredFormValue(formData, "region"),
        time_range: getRequiredFormValue(formData, "time_range"),
        research_goal: getRequiredFormValue(formData, "research_goal"),
        target_audience: getRequiredFormValue(formData, "target_audience"),
        exclusion_scope: getRequiredFormValue(formData, "exclusion_scope"),
        report_template: getReportTemplateValue(formData),
        created_by: "local-user"
      });

      const taskPath = `/research-tasks/${task.task_id}`;
      setCreatedTaskPath(taskPath);
      setSubmitState("planning");

      const planResponse = await generateResearchPlan(task.task_id);
      if (isGeneratedResearchPlan(planResponse)) {
        router.push(`/research-plans/${planResponse.plan_id}/confirm`);
        router.refresh();
        return;
      }

      router.push(taskPath);
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "提交失败，请稍后重试。");
      setSubmitState("idle");
    }
  }

  return (
    <section className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_320px]">
      <form className="overflow-hidden rounded-xl border border-slate-200 bg-white" onSubmit={handleSubmit}>
        <div className="space-y-5 px-6 py-6">
          <fieldset className="space-y-3">
            <legend className="text-sm font-medium text-slate-700">报告模板</legend>
            <div className="grid gap-3 md:grid-cols-3">
              {reportTemplateOptions.map((template) => {
                const isSelected = selectedTemplate === template.key;
                return (
                  <label
                    key={template.key}
                    className={`block min-h-[154px] cursor-pointer rounded-lg border px-4 py-4 transition-colors ${
                      isSelected ? "border-indigo-300 bg-indigo-50" : "border-slate-200 bg-white hover:border-slate-300"
                    } ${isSubmitting ? "cursor-not-allowed opacity-70" : ""}`}
                  >
                    <input
                      className="sr-only"
                      type="radio"
                      name="report_template"
                      value={template.key}
                      checked={isSelected}
                      disabled={isSubmitting}
                      onChange={() => setSelectedTemplate(template.key)}
                    />
                    <span className="text-sm font-semibold text-slate-900">{template.label}</span>
                    <span className="mt-2 block text-xs leading-5 text-slate-500">{template.description}</span>
                    <span className="mt-3 flex flex-wrap gap-1.5">
                      {template.subjects.map((subject) => (
                        <span
                          key={subject}
                          className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                            isSelected ? "bg-white text-indigo-700" : "bg-slate-100 text-slate-500"
                          }`}
                        >
                          {subject}
                        </span>
                      ))}
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>
          {fields.map((field) => (
            <label key={field.name} className="block space-y-2">
              <span className="text-sm font-medium text-slate-700">{field.label}</span>
              {field.type === "textarea" ? (
                <Textarea
                  name={field.name}
                  rows={field.name === "research_goal" ? 4 : 3}
                  placeholder={field.placeholder}
                  maxLength={field.maxLength}
                  required
                  disabled={isSubmitting}
                />
              ) : (
                <Input name={field.name} placeholder={field.placeholder} maxLength={field.maxLength} required disabled={isSubmitting} />
              )}
            </label>
          ))}
        </div>
        <div className="border-t border-slate-100 bg-slate-50 px-6 py-5">
          <p className="mb-4 text-xs text-slate-500">提交后将自动创建 Shared Workspace，并触发 ChiefArchitect 生成研究计划。</p>
          <Button type="submit" className="gap-2 bg-indigo-600 hover:bg-indigo-700" disabled={isSubmitting}>
            {isSubmitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Send className="size-4" aria-hidden="true" />}
            {submitState === "creating" ? "正在创建任务" : submitState === "planning" ? "正在生成计划" : "创建研究任务"}
          </Button>
          {errorMessage && (
            <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">
              <p>{errorMessage}</p>
              {createdTaskPath && (
                <Link href={createdTaskPath} className="mt-2 inline-flex font-medium text-red-800 underline">
                  查看已创建任务
                </Link>
              )}
            </div>
          )}
        </div>
      </form>

      <aside className="space-y-5">
        <section className="rounded-xl border border-slate-200 bg-white px-5 py-4">
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">第一阶段流程</p>
          <p className="mt-3 text-sm font-medium text-slate-700">{flowText}</p>
          <div className="mt-4 space-y-3 text-sm text-slate-500">
            {flowText.split(" -> ").map((step, index) => (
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

function getRequiredFormValue(formData: FormData, name: FieldName): string {
  const value = formData.get(name);
  if (typeof value !== "string") {
    throw new Error("请完整填写任务信息。");
  }

  const trimmedValue = value.trim();
  if (!trimmedValue) {
    throw new Error("请完整填写任务信息。");
  }

  return trimmedValue;
}

function getReportTemplateValue(formData: FormData): ReportTemplateKey {
  const value = formData.get("report_template");
  return isReportTemplateKey(value) ? value : "industry_entry";
}
