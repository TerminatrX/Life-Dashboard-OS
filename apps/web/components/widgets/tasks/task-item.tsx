"use client";

import { useTransition } from "react";

const PRIORITY_STYLES: Record<string, string> = {
  high: "text-red-600",
  medium: "text-amber-600",
  low: "opacity-50",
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
      className={`flex items-center gap-3 px-3 py-2 ${isPending ? "opacity-50" : ""}`}
      data-testid="task-item"
    >
      <input
        type="checkbox"
        checked={done}
        aria-label={`Mark "${task.title}" ${done ? "open" : "done"}`}
        onChange={() => startTransition(() => onToggle(task.id, !done))}
      />
      <span className={`min-w-0 flex-1 truncate text-sm ${done ? "line-through opacity-50" : ""}`}>
        {task.title}
      </span>
      {task.dueLabel && (
        <span className="shrink-0 font-mono text-xs opacity-60">{task.dueLabel}</span>
      )}
      <span className={`shrink-0 text-xs ${PRIORITY_STYLES[task.priority]}`}>{task.priority}</span>
      <button
        type="button"
        aria-label={`Delete "${task.title}"`}
        onClick={() => startTransition(() => onDelete(task.id))}
        className="shrink-0 rounded px-1 text-sm opacity-40 hover:opacity-100"
      >
        ×
      </button>
    </li>
  );
}
