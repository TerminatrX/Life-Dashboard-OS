// Calendar evidence widget (E3): today/upcoming list plus connection state —
// connect button, reconnect banner on token death (weekly in Google testing
// mode), and a stale-data warning when the poll has fallen behind.
import { api } from "@/lib/api";
import { upcomingCalendarEvents, type CalendarEventRow } from "@/lib/db";
import { connectGoogle } from "./actions";

const STALE_AFTER_MINUTES = 15;

type GoogleStatus = {
  configured: boolean;
  connected: boolean;
  status?: "active" | "reauth_required" | "disabled" | null;
  last_synced_at?: string | null;
};

async function getStatus(): Promise<GoogleStatus | null> {
  try {
    const { data } = await api.GET("/api/v1/google/status", {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    return data ?? null;
  } catch {
    return null; // API down: the widget still renders whatever the DB has
  }
}

function ConnectButton({ label }: { label: string }) {
  return (
    <form action={connectGoogle}>
      <button
        type="submit"
        className="rounded-md border px-3 py-1.5 text-sm font-medium hover:bg-black/5 dark:hover:bg-white/10"
      >
        {label}
      </button>
    </form>
  );
}

function eventLabel(event: CalendarEventRow): string {
  const day = event.starts_at.toISOString().slice(5, 10);
  if (event.all_day) return `${day} · all day`;
  const hhmm = (d: Date) =>
    `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  return `${day} · ${hhmm(event.starts_at)}–${hhmm(event.ends_at)}`;
}

export async function CalendarWidget() {
  const [status, events] = await Promise.all([
    getStatus(),
    upcomingCalendarEvents().catch(() => null),
  ]);

  const lastSynced = status?.last_synced_at ? new Date(status.last_synced_at) : null;
  const staleMinutes = lastSynced
    ? Math.round((Date.now() - lastSynced.getTime()) / 60_000)
    : null;

  return (
    <section className="w-full max-w-md">
      <h2 className="mb-2 text-sm font-medium opacity-70">Calendar</h2>

      {status?.status === "reauth_required" && (
        <div className="mb-3 flex items-center justify-between gap-3 rounded-md border border-amber-500/50 bg-amber-500/10 px-3 py-2 text-sm">
          <span>Calendar disconnected — data below may be stale.</span>
          <ConnectButton label="Reconnect" />
        </div>
      )}
      {status?.status === "active" &&
        staleMinutes !== null &&
        staleMinutes > STALE_AFTER_MINUTES && (
          <p className="mb-2 text-xs text-amber-600">
            last synced {staleMinutes} min ago — worker may be behind
          </p>
        )}

      {status !== null && !status.configured && (
        <p className="mb-3 text-sm opacity-70">
          Google Calendar isn&apos;t configured — follow{" "}
          <code className="font-mono">docs/setup-google.md</code> (~15 min, one time).
        </p>
      )}
      {status !== null && status.configured && !status.connected && (
        <div className="mb-3">
          <ConnectButton label="Connect Google Calendar" />
        </div>
      )}

      {events === null ? (
        <p className="text-sm text-red-600">database unreachable</p>
      ) : events.length === 0 ? (
        <p className="text-sm opacity-70">nothing scheduled in the next 7 days</p>
      ) : (
        <ul className="divide-y rounded-md border text-sm">
          {events.map((event) => (
            <li key={event.id} className="flex items-baseline justify-between gap-3 px-3 py-2">
              <span className="truncate">{event.title}</span>
              <span className="shrink-0 font-mono text-xs opacity-60">{eventLabel(event)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
