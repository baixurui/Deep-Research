"use client";

import { Ban, CheckCircle2, Loader2, MessageSquare } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { confirmResearchPlan, translateApiErrorMessage } from "../lib/api-client";
import { buildTaskIngestionPath, buildTaskPath } from "../lib/routes";
import { isPlanWaitingConfirmation, planStatusLabel } from "../lib/status";
import type { ConfirmationAction, PlanStatus } from "../lib/types";
import { Button } from "./ui/button";
import { Textarea } from "./ui/textarea";

type PlanConfirmationActionsProps = {
  planId: string;
  taskId: string;
  planStatus: PlanStatus;
};

export function PlanConfirmationActions({ planId, taskId, planStatus }: PlanConfirmationActionsProps) {
  const router = useRouter();
  const [comment, setComment] = useState("");
  const [pendingAction, setPendingAction] = useState<ConfirmationAction | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const isWaiting = isPlanWaitingConfirmation(planStatus);

  async function submitAction(action: ConfirmationAction) {
    if (action === "modify" && !comment.trim()) {
      setErrorMessage("请先填写修改意见。");
      return;
    }

    setPendingAction(action);
    setMessage(null);
    setErrorMessage(null);

    try {
      const result = await confirmResearchPlan(planId, {
        action,
        comment: comment.trim() || null,
        confirmed_by: "local-user"
      });

      if (action === "modify") {
        setMessage("修改意见已提交。");
        setComment("");
        router.refresh();
        return;
      }

      router.push(buildTaskIngestionPath(result.task_id || taskId));
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "操作失败，请稍后重试。");
    } finally {
      setPendingAction(null);
    }
  }

  return (
    <aside className="sticky top-6 overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="border-b border-slate-200 bg-slate-50 px-5 py-4">
        <p className="text-xs font-semibold uppercase tracking-widest text-slate-500">计划确认操作区</p>
      </div>
      {!isWaiting ? (
        <div className="space-y-4 px-5 py-5">
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700" role="status">
            计划当前状态：{planStatusLabel(planStatus)}
          </div>
          <Button asChild className="w-full gap-2 bg-indigo-600 hover:bg-indigo-700">
            <Link href={planStatus === "confirmed" ? buildTaskIngestionPath(taskId) : buildTaskPath(taskId)}>
              <CheckCircle2 className="size-4" aria-hidden="true" />
              {planStatus === "confirmed" ? "进入资料接入" : "返回任务详情"}
            </Link>
          </Button>
        </div>
      ) : (
      <div className="space-y-5 px-5 py-5">
        <section className="space-y-2">
          <p className="text-xs font-medium text-slate-500">主操作</p>
          <Button
            type="button"
            className="w-full gap-2 bg-indigo-600 hover:bg-indigo-700"
            disabled={pendingAction !== null}
            onClick={() => submitAction("confirm")}
          >
            {pendingAction === "confirm" ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <CheckCircle2 className="size-4" aria-hidden="true" />}
            确认研究计划
          </Button>
          <p className="text-center text-xs leading-5 text-slate-400">确认后任务状态更新为可进入资料接入</p>
        </section>

        <div className="border-t border-slate-100" />

        <section className="space-y-2">
          <p className="text-xs font-medium text-slate-500">次操作</p>
          <Textarea
            rows={5}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
            placeholder="请描述希望调整的内容，例如：扩大竞争分析范围、增加消费者访谈章节、调整报告大纲结构。"
            disabled={pendingAction !== null}
          />
          <Button type="button" variant="outline" className="w-full gap-2" disabled={pendingAction !== null} onClick={() => submitAction("modify")}>
            {pendingAction === "modify" ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <MessageSquare className="size-4" aria-hidden="true" />}
            提交修改意见
          </Button>
        </section>

        <div className="border-t border-slate-100" />

        <section className="space-y-2">
          <p className="text-xs font-medium text-slate-400">风险操作</p>
          <Button
            type="button"
            variant="outline"
            className="w-full gap-2 border-red-200 text-red-600 hover:bg-red-50"
            disabled={pendingAction !== null}
            onClick={() => submitAction("terminate")}
          >
            {pendingAction === "terminate" ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Ban className="size-4" aria-hidden="true" />}
            终止任务
          </Button>
          <p className="text-center text-xs text-slate-400">终止后不可撤销，计划将归档。</p>
        </section>

        {(message || errorMessage) && (
          <div
            className={`rounded-lg border px-4 py-3 text-sm ${
              errorMessage ? "border-red-200 bg-red-50 text-red-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"
            }`}
            role="status"
          >
            {errorMessage ?? message}
          </div>
        )}
      </div>
      )}
    </aside>
  );
}
