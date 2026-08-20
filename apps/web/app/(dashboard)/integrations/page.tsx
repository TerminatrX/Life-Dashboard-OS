// Integrations: what is connected, how healthy it is, and what is not built.
// Planned connectors are listed as planned — never as buttons that do nothing.
import { PageHeader } from "@/components/shell/page-header";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConnectGoogleButton } from "@/components/widgets/calendar/connect-button";
import { calendarHealth, getApiStatus, getGoogleStatus } from "@/lib/status";
import { formatClock, formatDayLabel } from "@/lib/time";

const HEALTH_BADGE = {
  ok: "success",
  warn: "warning",
  idle: "muted",
  down: "destructive",
} as const;

const PLANNED = [
  { name: "Gmail", note: "Post-MVP — restricted scope, largest injection surface" },
  { name: "Finance", note: "No connector yet" },
  { name: "Health", note: "No connector yet" },
  { name: "Home / Homelab", note: "No connector yet" },
];

export default async function IntegrationsPage() {
  const now = new Date();
  const [status, apiStatus] = await Promise.all([getGoogleStatus(), getApiStatus()]);
  const health = calendarHealth(status, now);
  const syncedAt = status?.last_synced_at ? new Date(status.last_synced_at) : null;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-5">
      <PageHeader
        title="Integrations"
        description="Read-only connectors. No code path in this system writes to an external service."
      />

      <Card>
        <CardHeader>
          <CardTitle>Google Calendar</CardTitle>
          <Badge variant={HEALTH_BADGE[health.tone]}>{health.label}</Badge>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <dl className="grid grid-cols-[8rem_1fr] gap-y-1.5 text-sm">
            <dt className="text-muted-foreground">Scope</dt>
            <dd className="font-mono text-xs">calendar.readonly</dd>
            <dt className="text-muted-foreground">Last sync</dt>
            <dd className="font-mono text-xs">
              {syncedAt ? `${formatDayLabel(syncedAt, now)} · ${formatClock(syncedAt)}` : "—"}
            </dd>
            <dt className="text-muted-foreground">Tokens</dt>
            <dd className="text-xs text-muted-foreground">
              AES-GCM encrypted at rest; the key exists only in the API/worker environment
            </dd>
          </dl>

          {status?.configured ? (
            <div>
              <ConnectGoogleButton
                label={status.connected ? "Reconnect Google Calendar" : "Connect Google Calendar"}
              />
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              Not configured yet — follow <code className="font-mono text-xs">docs/setup-google.md</code>{" "}
              (~15 min, one time). Credentials live in your local environment, never in the
              repository.
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Platform</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between text-sm">
            <span>API</span>
            <Badge variant={apiStatus === "ok" ? "success" : "destructive"}>{apiStatus}</Badge>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Planned</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="-mx-1 divide-y divide-border">
            {PLANNED.map((item) => (
              <li key={item.name} className="flex items-baseline gap-3 px-1 py-2">
                <span className="min-w-0 flex-1 truncate text-sm text-muted-foreground">
                  {item.name}
                </span>
                <span className="shrink-0 text-xs text-muted-foreground/70">{item.note}</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
