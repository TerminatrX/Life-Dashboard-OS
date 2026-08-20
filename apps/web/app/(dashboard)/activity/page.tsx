// Activity: the unified event stream, newest first — the raw material every
// future recommendation cites as evidence.
import { PageHeader } from "@/components/shell/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { recentEvents, type EventRow } from "@/lib/db";
import { formatClock, formatDayLabel } from "@/lib/time";

async function load(): Promise<EventRow[] | null> {
  try {
    return await recentEvents(30);
  } catch {
    return null; // database down ≠ page down
  }
}

export default async function ActivityPage() {
  const events = await load();
  const now = new Date();

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-5">
      <PageHeader
        title="Activity"
        description="Every ingested event, newest first — one stream across all sources."
      />
      <Card>
        <CardHeader>
          <CardTitle>Recent events</CardTitle>
          {events && (
            <span className="font-mono text-[11px] text-muted-foreground">{events.length}</span>
          )}
        </CardHeader>
        <CardContent>
          {events === null ? (
            <p className="text-sm text-destructive">database unreachable</p>
          ) : events.length === 0 ? (
            <EmptyState
              title="No events yet"
              hint="Connect Google Calendar, or run `pnpm seed` for synthetic demo data."
            />
          ) : (
            <ul className="-mx-1 divide-y divide-border">
              {events.map((event) => (
                <li key={event.id} className="flex items-baseline gap-3 px-1 py-2">
                  <span className="w-28 shrink-0 font-mono text-xs text-muted-foreground">
                    {formatDayLabel(event.occurred_at, now)} · {formatClock(event.occurred_at)}
                  </span>
                  <span className="min-w-0 flex-1 truncate text-sm">{event.title}</span>
                  <span className="shrink-0 font-mono text-[11px] text-muted-foreground">
                    {event.source}/{event.kind}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
