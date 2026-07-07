// Read-only Postgres client for Server Components (architecture §4: display
// pages read the DB directly; every mutation goes through the API). Keep this
// module SELECT-only — the API owns all writes.
import postgres from "postgres";

const DATABASE_URL =
  process.env.DATABASE_URL ?? "postgres://postgres:postgres@localhost:5432/lifedash";

// Reuse one pool across dev hot reloads; module scope alone would leak
// connections on every recompile.
declare global {
  var __lifedashSql: ReturnType<typeof postgres> | undefined;
}

const sql =
  globalThis.__lifedashSql ??
  postgres(DATABASE_URL, { max: 4, connect_timeout: 3, idle_timeout: 30 });
if (process.env.NODE_ENV !== "production") globalThis.__lifedashSql = sql;

export type EventRow = {
  id: string;
  source: string;
  kind: string;
  occurred_at: Date;
  title: string;
};

export async function recentEvents(limit = 5): Promise<EventRow[]> {
  return await sql<EventRow[]>`
    SELECT id, source, kind, occurred_at, title
    FROM events
    ORDER BY occurred_at DESC
    LIMIT ${limit}
  `;
}

export type TaskRow = {
  id: string;
  title: string;
  status: "open" | "done";
  due_at: Date | null;
  priority: "low" | "medium" | "high";
};

// Same ordering as the API's list_tasks: open first, soonest due, newest.
export async function listTasks(): Promise<TaskRow[]> {
  return await sql<TaskRow[]>`
    SELECT id, title, status, due_at, priority
    FROM tasks
    ORDER BY status DESC, due_at ASC NULLS LAST, created_at DESC
  `;
}
