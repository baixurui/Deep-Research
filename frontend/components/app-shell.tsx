import type { ReactNode } from "react";
import Link from "next/link";

export function AppShell({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <Link href="/" className="text-sm font-semibold text-slate-950">
            行业信息助手
          </Link>
          <nav className="flex items-center gap-4 text-sm font-medium text-slate-600">
            <Link href="/" className="transition-colors hover:text-slate-950">
              任务工作台
            </Link>
            <Link href="/research-tasks/new" className="transition-colors hover:text-slate-950">
              新建任务
            </Link>
            <Link href="/ingestion" className="transition-colors hover:text-slate-950">
              资料接入
            </Link>
          </nav>
        </div>
      </header>
      {children}
    </div>
  );
}
