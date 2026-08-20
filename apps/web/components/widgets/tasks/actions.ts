"use server";

// Mutations go through the typed API client (architecture §4) — RSC reads the
// DB directly for display, but nothing in the web app writes to Postgres.
// Server actions keep every API call server-side: no CORS, no exposed URL.
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

type Priority = "low" | "medium" | "high";

// Tasks are visible on Today (shortlist) and on the Tasks page; quick capture
// can fire from either, so both are refreshed after every mutation.
function revalidateTaskViews(): void {
  revalidatePath("/");
  revalidatePath("/tasks");
}

export async function createTask(formData: FormData): Promise<void> {
  const title = String(formData.get("title") ?? "").trim();
  if (!title) return;

  const due = String(formData.get("due") ?? "");
  const priority = (formData.get("priority") ?? "medium") as Priority;
  // A bare date means "due by end of that day", server-local time.
  const due_at = due ? new Date(`${due}T23:59:00`).toISOString() : null;

  const { response } = await api.POST("/api/v1/tasks", {
    body: { title, due_at, priority },
  });
  if (!response.ok) throw new Error(`create task failed: ${response.status}`);
  revalidateTaskViews();
}

export async function toggleTask(taskId: string, done: boolean): Promise<void> {
  const { response } = await api.PATCH("/api/v1/tasks/{task_id}", {
    params: { path: { task_id: taskId } },
    body: { status: done ? "done" : "open" },
  });
  if (!response.ok) throw new Error(`toggle task failed: ${response.status}`);
  revalidateTaskViews();
}

export async function deleteTask(taskId: string): Promise<void> {
  const { response } = await api.DELETE("/api/v1/tasks/{task_id}", {
    params: { path: { task_id: taskId } },
  });
  if (!response.ok) throw new Error(`delete task failed: ${response.status}`);
  revalidateTaskViews();
}
