import type { HTMLAttributes } from "react";

import { cn } from "../../lib/utils";

export interface BadgeProps extends HTMLAttributes<HTMLDivElement> {}

export function Badge({ className, ...props }: BadgeProps) {
  return (
    <div
      className={cn(
        "inline-flex items-center rounded-full border border-transparent bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700",
        className
      )}
      {...props}
    />
  );
}
