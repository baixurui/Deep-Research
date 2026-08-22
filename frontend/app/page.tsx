import Link from "next/link";

import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";
import { Input } from "../components/ui/input";
import { Separator } from "../components/ui/separator";
import { Textarea } from "../components/ui/textarea";
import { taskStatusLabel } from "../lib/status";

export default function HomePage() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-6 py-10">
      <section className="space-y-4">
        <Badge>{taskStatusLabel("waiting_confirmation")}</Badge>
        <div className="space-y-3">
          <h1 className="text-3xl font-semibold tracking-tight text-slate-950">行业信息助手前端骨架</h1>
          <p className="max-w-2xl text-base text-slate-600">
            Next.js App Router、React、TypeScript、Tailwind CSS 与 shadcn/ui 风格组件已就绪，供后续业务页面迁移使用。
          </p>
        </div>
        <Button asChild>
          <Link href="/research-tasks/new">开始配置任务</Link>
        </Button>
      </section>

      <Separator />

      <Card>
        <CardHeader>
          <CardTitle>共享 UI 基础</CardTitle>
          <CardDescription>当前页面只展示基础组件，不承载真实后端流程。</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-2">
          <Input placeholder="任务名称" />
          <Textarea placeholder="调研目标" />
        </CardContent>
      </Card>
    </main>
  );
}
