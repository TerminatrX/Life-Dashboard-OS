// Settings: what this runtime is doing right now. Read-only for E2.5 —
// everything here is configured by environment variables (docs/privacy.md).
//
// PRIVACY: this page reports *modes*, never values. No connection strings,
// no keys, no email addresses — a screenshot of Settings must stay safe to
// share.
import { PageHeader } from "@/components/shell/page-header";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { clerkEnabled } from "@/lib/auth-mode";
import { demoModeEnabled } from "@/lib/demo";

function Row({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-2 py-2">
      <div className="min-w-0">
        <p className="text-sm">{label}</p>
        {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
      </div>
      <div className="shrink-0">{value}</div>
    </div>
  );
}

export default function SettingsPage() {
  const demo = demoModeEnabled();
  const withClerk = clerkEnabled();

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-5">
      <PageHeader title="Settings" description="Runtime configuration, reported not edited." />

      <Card>
        <CardHeader>
          <CardTitle>Runtime</CardTitle>
        </CardHeader>
        <CardContent className="divide-y divide-border">
          <Row
            label="Authentication"
            hint={
              withClerk
                ? "Clerk session + owner allowlist"
                : "Single-user app on this machine; loopback-only ports are the perimeter"
            }
            value={<Badge variant={withClerk ? "success" : "muted"}>{withClerk ? "clerk" : "local"}</Badge>}
          />
          <Row
            label="Demo data"
            hint="Synthetic examples for screenshots and first-run review. Never derived from real data."
            value={<Badge variant={demo ? "accent" : "muted"}>{demo ? "on" : "off"}</Badge>}
          />
          <Row
            label="External writes"
            hint="No connector in this codebase can write to an external service."
            value={<Badge variant="success">none</Badge>}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Data boundary</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            This repository is public and contains only the application: source, schema,
            migrations, docs and synthetic demo data. Everything personal — credentials, OAuth
            tokens, calendar contents, tasks, logs — lives in your local runtime (Postgres volume
            and environment) and is never committed.
          </p>
          <p className="mt-2 text-sm text-muted-foreground">
            The rules are in <code className="font-mono text-xs">docs/privacy.md</code>; secrets go
            in <code className="font-mono text-xs">.env</code> files, which are ignored by git and
            checked by CI.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
