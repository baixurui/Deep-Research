"use client";

import { AlertTriangle, Ban, Loader2, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { deleteResearchTask, terminateResearchTask, translateApiErrorMessage } from "../lib/api-client";
import type { TaskStatus } from "../lib/types";
import { Button } from "./ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";

type TaskLifecycleActionsProps = {
  taskId: string;
  status: TaskStatus;
};

type PendingAction = "terminate" | "delete" | null;

export function TaskLifecycleActions({ taskId, status }: TaskLifecycleActionsProps) {
  const router = useRouter();
  const [pendingAction, setPendingAction] = useState<PendingAction>(null);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);

  const isTerminated = status === "cancelled";
  const isBusy = pendingAction !== null;

  async function handleTerminate() {
    if (isTerminated || isBusy) {
      return;
    }

    setPendingAction("terminate");
    setFeedbackMessage(null);
    setErrorMessage(null);

    try {
      await terminateResearchTask(taskId, "手动终止");
      setFeedbackMessage("任务已终止，数据库记录保留。");
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "操作失败，请稍后重试。");
    } finally {
      setPendingAction(null);
    }
  }

  async function handleDelete() {
    if (isBusy) {
      return;
    }

    setPendingAction("delete");
    setFeedbackMessage(null);
    setErrorMessage(null);

    try {
      await deleteResearchTask(taskId);
      setDeleteDialogOpen(false);
      router.push("/");
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "永久删除失败，请稍后重试。");
    } finally {
      setPendingAction(null);
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white px-6 py-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">任务操作</p>
          <p className="text-sm text-slate-500">终止只改状态，永久删除会清理数据库和任务文件。</p>
        </div>
        <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${isTerminated ? "bg-slate-100 text-slate-500" : "bg-amber-50 text-amber-700"}`}>
          {isTerminated ? "已终止" : "可终止"}
        </span>
      </div>

      <div className="mt-5 space-y-3">
        <Button
          type="button"
          variant="outline"
          className="w-full gap-2 border-amber-200 text-amber-700 hover:bg-amber-50"
          disabled={isBusy || isTerminated}
          onClick={handleTerminate}
        >
          {pendingAction === "terminate" ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Ban className="size-4" aria-hidden="true" />}
          {isTerminated ? "任务已终止" : "终止任务"}
        </Button>

        <Dialog
          open={deleteDialogOpen}
          onOpenChange={(open) => {
            if (pendingAction === "delete" && !open) {
              return;
            }
            setDeleteDialogOpen(open);
            if (!open) {
              setErrorMessage(null);
            }
          }}
        >
          <Button
            type="button"
            className="w-full gap-2 bg-red-600 hover:bg-red-700"
            disabled={isBusy}
            onClick={() => setDeleteDialogOpen(true)}
          >
            <Trash2 className="size-4" aria-hidden="true" />
            永久删除
          </Button>

          <DialogContent className="max-w-md">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2 text-red-700">
                <AlertTriangle className="size-5" aria-hidden="true" />
                永久删除任务
              </DialogTitle>
              <DialogDescription className="space-y-2 pt-1 text-slate-600">
                <p>这会删除数据库中的任务、工作区和所有关联记录。</p>
                <p>任务文件夹也会被清理，操作后无法恢复。</p>
              </DialogDescription>
            </DialogHeader>

            {errorMessage && (
              <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">
                {errorMessage}
              </div>
            )}

            <div className="mt-6 flex flex-wrap justify-end gap-2">
              <DialogClose asChild>
                <Button type="button" variant="outline" className="gap-2" disabled={isBusy}>
                  取消
                </Button>
              </DialogClose>
              <Button type="button" className="gap-2 bg-red-600 hover:bg-red-700" disabled={isBusy} onClick={handleDelete}>
                {pendingAction === "delete" ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Trash2 className="size-4" aria-hidden="true" />}
                确认永久删除
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {feedbackMessage && <p className="mt-4 text-sm text-emerald-700">{feedbackMessage}</p>}
      {!feedbackMessage && !errorMessage && <p className="mt-4 text-xs text-slate-400">永久删除前请先确认不再需要任何历史记录。</p>}
    </section>
  );
}
