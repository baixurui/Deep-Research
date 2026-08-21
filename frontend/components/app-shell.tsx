import type { ReactNode } from "react";

export function AppShell({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <span className="text-sm font-semibold text-slate-950">行业信息助手</span>
          <span className="text-xs text-slate-500">Frontend Foundation</span>
        </div>
      </header>
      {children}
    </div>
  );
}
