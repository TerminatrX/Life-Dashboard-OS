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

export type CalendarEventRow = {
  id: string;
  title: string;
  starts_at: Date;
  ends_at: Date;
  location: string | null;
  all_day: boolean;
};

// Today's remaining + upcoming week, soonest first.
export async function upcomingCalendarEvents(days = 7, limit = 12): Promise<CalendarEventRow[]> {
  return await sql<CalendarEventRow[]>`
    SELECT e.id, e.title, ce.starts_at, ce.ends_at, ce.location,
           COALESCE((e.metadata ->> 'all_day')::boolean, false) AS all_day
    FROM calendar_events ce
    JOIN events e ON e.id = ce.event_id
    WHERE ce.ends_at >= date_trunc('day', now())
      AND ce.starts_at < now() + make_interval(days => ${days})
    ORDER BY ce.starts_at ASC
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
