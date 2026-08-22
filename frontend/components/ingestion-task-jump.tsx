"use client";

import { ArrowRight } from "lucide-react";
import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import { buildTaskIngestionPath } from "../lib/routes";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

export function IngestionTaskJump() {
  const router = useRouter();
  const [taskId, setTaskId] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedTaskId = taskId.trim();
    if (trimmedTaskId) {
      router.push(buildTaskIngestionPath(trimmedTaskId));
    }
  }

  return (
    <form className="flex flex-col gap-3 sm:flex-row" onSubmit={submit}>
      <Input value={taskId} onChange={(event) => setTaskId(event.target.value)} placeholder="输入任务 ID" aria-label="任务 ID" />
      <Button type="submit" className="gap-2 bg-indigo-600 hover:bg-indigo-700">
        <ArrowRight className="size-4" aria-hidden="true" />
        打开
      </Button>
    </form>
  );
}
