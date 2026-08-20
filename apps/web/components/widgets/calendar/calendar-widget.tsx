// Calendar evidence widget (E3): schedule list plus connection state —
// connect button, reconnect banner on token death (weekly in Google testing
// mode), and a stale-data warning when the poll has fallen behind.
//
// One component, two placements: Today renders a single-day window, the
// Calendar page renders the week.
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { upcomingCalendarEvents, type CalendarEventRow } from "@/lib/db";
import { calendarHealth, getGoogleStatus } from "@/lib/status";
import { formatDayLabel, formatTimeRange, isSameDay } from "@/lib/time";
import { ConnectGoogleButton } from "./connect-button";

type Props = {
  /** Window in days from today. 1 = today only. */
  days?: number;
  title?: string;
  limit?: number;
};

function timeLabel(event: CalendarEventRow, now: Date, days: number): string {
  if (event.all_day) return days > 1 ? `${formatDayLabel(event.starts_at, now)} · all day` : "all day";
  const range = formatTimeRange(event.starts_at, event.ends_at);
  return days > 1 && !isSameDay(event.starts_at, now)
    ? `${formatDayLabel(event.starts_at, now)} · ${range}`
    : range;
}

export async function CalendarWidget({ days = 7, title = "Calendar", limit = 12 }: Props) {
  const now = new Date();
  const [status, events] = await Promise.all([
    getGoogleStatus(),
    upcomingCalendarEvents(days, limit).catch(() => null),
  ]);
  const health = calendarHealth(status, now);

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {status?.connected && (
          <Badge variant={health.tone === "ok" ? "muted" : "warning"}>{health.detail}</Badge>
        )}
      </CardHeader>
      <CardContent>
        {status?.status === "reauth_required" && (
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-md border border-warning/30 bg-warning/10 px-3 py-2 text-sm">
            <span>Calendar disconnected — data below may be stale.</span>
            <ConnectGoogleButton label="Reconnect" />
          </div>
        )}

        {status !== null && !status.configured && (
          <p className="mb-3 text-sm text-muted-foreground">
            Google Calendar isn&apos;t configured — follow{" "}
            <code className="font-mono text-xs">docs/setup-google.md</code> (~15 min, one time).
          </p>
        )}
        {status !== null && status.configured && !status.connected && (
          <div className="mb-3">
            <ConnectGoogleButton label="Connect Google Calendar" />
          </div>
        )}

        {events === null ? (
          <p className="text-sm text-destructive">database unreachable</p>
        ) : events.length === 0 ? (
          <EmptyState
            title={days > 1 ? "Nothing scheduled in the next 7 days" : "Nothing scheduled today"}
            hint={
              status?.connected
                ? undefined
                : "Connect Google Calendar, or run `pnpm seed` for synthetic demo data."
            }
          />
        ) : (
          <ul className="-mx-1 divide-y divide-border">
            {events.map((event) => (
              <li key={event.id} className="flex items-baseline gap-3 px-1 py-2">
                <span className="w-28 shrink-0 font-mono text-xs text-muted-foreground">
                  {timeLabel(event, now, days)}
                </span>
                <span className="min-w-0 flex-1 truncate text-sm">{event.title}</span>
                {event.location && (
                  <span className="hidden max-w-40 shrink-0 truncate text-xs text-muted-foreground sm:inline">
                    {event.location}
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
