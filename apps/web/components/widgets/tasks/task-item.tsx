"use client";

import { useTransition } from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

const PRIORITY_STYLES: Record<string, string> = {
  high: "text-warning",
  medium: "text-muted-foreground",
  low: "text-muted-foreground/60",
};

type Props = {
  task: {
    id: string;
    title: string;
    status: "open" | "done";
    dueLabel: string | null;
    priority: "low" | "medium" | "high";
  };
  onToggle: (taskId: string, done: boolean) => Promise<void>;
  onDelete: (taskId: string) => Promise<void>;
};

export function TaskItem({ task, onToggle, onDelete }: Props) {
  const [isPending, startTransition] = useTransition();
  const done = task.status === "done";

  return (
    <li
      className={cn("group flex items-center gap-3 px-1 py-2", isPending && "opacity-50")}
      data-testid="task-item"
    >
      <input
        type="checkbox"
        checked={done}
        aria-label={`Mark "${task.title}" ${done ? "open" : "done"}`}
        onChange={() => startTransition(() => onToggle(task.id, !done))}
        className="size-3.5 accent-[var(--accent)]"
      />
      <span
        className={cn(
          "min-w-0 flex-1 truncate text-sm",
          done && "text-muted-foreground line-through",
        )}
      >
        {task.title}
      </span>
      {task.dueLabel && (
        <span className="shrink-0 font-mono text-[11px] text-muted-foreground">
          {task.dueLabel}
        </span>
      )}
      <span className={cn("shrink-0 text-[11px]", PRIORITY_STYLES[task.priority])}>
        {task.priority}
      </span>
      <button
        type="button"
        aria-label={`Delete "${task.title}"`}
        onClick={() => startTransition(() => onDelete(task.id))}
        className="shrink-0 rounded p-0.5 text-muted-foreground/40 opacity-0 transition-opacity group-hover:opacity-100 hover:text-destructive focus-visible:opacity-100"
      >
        <X aria-hidden className="size-3.5" />
      </button>
    </li>
  );
}
