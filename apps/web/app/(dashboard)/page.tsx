// Walking-skeleton page: proves web → api wiring (typed contracts client)
// and web → db wiring (RSC read path) end to end. Local-first: no login
// unless Clerk keys are configured (see lib/auth-mode.ts). The
// recommendations card replaces this as the page in E5.
import { UserButton } from "@clerk/nextjs";
import { currentUser } from "@clerk/nextjs/server";
import { CalendarWidget } from "@/components/widgets/calendar/calendar-widget";
import { TasksWidget } from "@/components/widgets/tasks/tasks-widget";
import { api } from "@/lib/api";
import { clerkEnabled } from "@/lib/auth-mode";
import { recentEvents, type EventRow } from "@/lib/db";

export const dynamic = "force-dynamic";

async function getApiStatus(): Promise<string> {
  try {
    const { data } = await api.GET("/healthz", {
      cache: "no-store",
      // A hung (not down) API must not block the render indefinitely.
      signal: AbortSignal.timeout(3000),
    });
    return data?.status ?? "unhealthy";
  } catch {
    return "unreachable";
  }
}

async function getRecentEvents(): Promise<EventRow[] | null> {
  try {
    return await recentEvents(5);
  } catch {
    return null; // database down ≠ page down
  }
}

export default async function DashboardPage() {
  const withClerk = clerkEnabled();
  const [apiStatus, events, user] = await Promise.all([
    getApiStatus(),
    getRecentEvents(),
    withClerk ? currentUser() : Promise.resolve(null),
  ]);

  return (
    <div className="mx-auto flex min-h-screen max-w-3xl flex-col p-8">
      <header className="flex items-center justify-between">
        <span className="text-sm opacity-70">
          {withClerk ? user?.primaryEmailAddress?.emailAddress : "local mode"}
        </span>
        {withClerk && <UserButton />}
      </header>
      <main className="flex flex-1 flex-col items-center justify-center gap-6">
        <h1 className="text-3xl font-semibold tracking-tight">Life Dashboard OS</h1>
        <p className="text-sm opacity-70">
          Walking skeleton — widgets arrive with E3/E4, recommendations with E5.
        </p>
        <p className="text-sm">
          API status:{" "}
          <span
            className={apiStatus === "ok" ? "font-mono text-green-600" : "font-mono text-red-600"}
          >
            {apiStatus}
          </span>
        </p>

        <CalendarWidget />

        <TasksWidget />

        <section className="w-full max-w-md">
          <h2 className="mb-2 text-sm font-medium opacity-70">Recent events</h2>
          {events === null ? (
            <p className="text-sm text-red-600">database unreachable</p>
          ) : events.length === 0 ? (
            <p className="text-sm opacity-70">
              none yet — run <code className="font-mono">pnpm seed</code>
            </p>
          ) : (
            <ul className="divide-y rounded-md border text-sm">
              {events.map((event) => (
                <li key={event.id} className="flex items-baseline justify-between gap-3 px-3 py-2">
                  <span className="truncate">{event.title}</span>
                  <span className="shrink-0 font-mono text-xs opacity-60">
                    {event.kind} · {event.occurred_at.toISOString().slice(0, 10)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </div>
  );
}
