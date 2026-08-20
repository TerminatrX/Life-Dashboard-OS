// Tasks evidence widget (E4) — the architecture's widget model: a
// self-contained folder with a server data loader (RSC reads the DB) and
// client components whose mutations go through server actions → typed API.
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { listTasks, type TaskRow } from "@/lib/db";
import { formatDayLabel } from "@/lib/time";
import { createTask, deleteTask, toggleTask } from "./actions";
import { QuickAdd } from "./quick-add";
import { TaskItem } from "./task-item";

type Props = {
  title?: string;
  /** Today shows a shortlist; the Tasks page shows everything. */
  limit?: number;
  openOnly?: boolean;
  showQuickAdd?: boolean;
};

export async function TasksWidget({
  title = "Tasks",
  limit,
  openOnly = false,
  showQuickAdd = true,
}: Props) {
  let tasks: TaskRow[] | null;
  try {
    tasks = await listTasks();
  } catch {
    tasks = null; // database down ≠ page down
  }

  const visible = tasks
    ? tasks.filter((task) => !openOnly || task.status === "open").slice(0, limit ?? tasks.length)
    : null;
  const hidden = tasks && visible ? tasks.length - visible.length : 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {tasks && (
          <span className="font-mono text-[11px] text-muted-foreground">
            {tasks.filter((task) => task.status === "open").length} open
          </span>
        )}
      </CardHeader>
      <CardContent>
        {showQuickAdd && <QuickAdd action={createTask} />}
        {visible === null ? (
          <p className="mt-3 text-sm text-destructive">database unreachable</p>
        ) : visible.length === 0 ? (
          <EmptyState
            className={showQuickAdd ? "mt-3" : ""}
            title="Nothing captured yet"
            hint="Anything you type above becomes a signal for tomorrow's recommendations."
          />
        ) : (
          <>
            <ul className={`${showQuickAdd ? "mt-3" : ""} -mx-1 divide-y divide-border`}>
              {visible.map((task) => (
                <TaskItem
                  key={task.id}
                  task={{
                    id: task.id,
                    title: task.title,
                    status: task.status,
                    dueLabel: task.due_at ? formatDayLabel(task.due_at) : null,
                    priority: task.priority,
                  }}
                  onToggle={toggleTask}
                  onDelete={deleteTask}
                />
              ))}
            </ul>
            {hidden > 0 && (
              <p className="mt-2 text-xs text-muted-foreground">+{hidden} more on the Tasks page</p>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
