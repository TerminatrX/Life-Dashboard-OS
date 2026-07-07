// Tasks evidence widget (E4) — the architecture's widget model: a
// self-contained folder with a server data loader (RSC reads the DB) and
// client components whose mutations go through server actions → typed API.
import { listTasks, type TaskRow } from "@/lib/db";
import { createTask, deleteTask, toggleTask } from "./actions";
import { QuickAdd } from "./quick-add";
import { TaskItem } from "./task-item";

function dueLabel(due: Date | null): string | null {
  return due ? due.toISOString().slice(0, 10) : null;
}

export async function TasksWidget() {
  let tasks: TaskRow[] | null;
  try {
    tasks = await listTasks();
  } catch {
    tasks = null; // database down ≠ page down
  }

  return (
    <section className="w-full max-w-md">
      <h2 className="mb-2 text-sm font-medium opacity-70">Tasks</h2>
      <QuickAdd action={createTask} />
      {tasks === null ? (
        <p className="mt-3 text-sm text-red-600">database unreachable</p>
      ) : tasks.length === 0 ? (
        <p className="mt-3 text-sm opacity-70">nothing captured yet</p>
      ) : (
        <ul className="mt-3 divide-y rounded-md border">
          {tasks.map((task) => (
            <TaskItem
              key={task.id}
              task={{
                id: task.id,
                title: task.title,
                status: task.status,
                dueLabel: dueLabel(task.due_at),
                priority: task.priority,
              }}
              onToggle={toggleTask}
              onDelete={deleteTask}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
