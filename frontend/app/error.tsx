"use client";

import { Button } from "../components/ui/button";
import { translateApiErrorMessage } from "../lib/api-client";

export default function ErrorPage({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <main className="mx-auto flex min-h-[60vh] max-w-xl flex-col items-start justify-center gap-4 px-6">
      <p className="text-sm font-medium text-red-600">页面加载失败</p>
      <h1 className="text-2xl font-semibold text-slate-950">请稍后重试</h1>
      <p className="text-sm text-slate-600">{translateApiErrorMessage(error.message)}</p>
      <Button onClick={reset}>重新加载</Button>
    </main>
  );
}
