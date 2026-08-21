import { Button } from "./ui/button";
import { Textarea } from "./ui/textarea";

export function PlanConfirmationActions() {
  return (
    <aside className="sticky top-6 overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="border-b border-slate-200 bg-slate-50 px-5 py-4">
        <p className="text-xs font-semibold uppercase tracking-widest text-slate-500">计划确认操作区</p>
      </div>
      <div className="space-y-5 px-5 py-5">
        <section className="space-y-2">
          <p className="text-xs font-medium text-slate-500">主操作</p>
          <Button type="button" className="w-full bg-indigo-600 hover:bg-indigo-700">确认研究计划</Button>
          <p className="text-center text-xs leading-5 text-slate-400">确认后任务状态更新为可进入资料接入</p>
        </section>

        <div className="border-t border-slate-100" />

        <section className="space-y-2">
          <p className="text-xs font-medium text-slate-500">次操作</p>
          <Textarea rows={5} placeholder="请描述希望调整的内容，例如：扩大竞争分析范围、增加消费者访谈章节、调整报告大纲结构…" />
          <Button type="button" variant="outline" className="w-full">提交修改意见</Button>
        </section>

        <div className="border-t border-slate-100" />

        <section className="space-y-2">
          <p className="text-xs font-medium text-slate-400">危险操作</p>
          <Button type="button" variant="outline" className="w-full border-red-200 text-red-600 hover:bg-red-50">终止任务</Button>
          <p className="text-center text-xs text-slate-400">终止后不可撤销，计划将归档</p>
        </section>
      </div>
    </aside>
  );
}
