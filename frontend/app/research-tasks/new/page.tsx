import { ResearchTaskForm } from "../../../components/research-task-form";

export default function NewResearchTaskPage() {
  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-8 space-y-2">
        <p className="text-xs font-mono text-slate-400">任务管理 / 创建研究任务</p>
        <h1 className="text-3xl font-semibold tracking-tight text-slate-950">创建行业研究任务</h1>
        <p className="max-w-2xl text-sm text-slate-500">填写基本信息，系统将自动初始化工作区并生成研究计划供您确认。</p>
      </header>
      <ResearchTaskForm />
    </main>
  );
}
