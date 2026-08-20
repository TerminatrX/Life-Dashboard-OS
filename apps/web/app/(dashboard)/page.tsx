// Today — the product surface (CLAUDE.md: recommendations over dashboards).
// The layout is built for what E5 will put here: ranked priorities with
// rationale and evidence on top, the raw signal (schedule, tasks) below as
// the evidence panels that answer "why?".
//
// Until the agent exists this page does NOT invent recommendations. Personal
// runtimes see an honest empty state; `DEMO_MODE=1` shows clearly-labelled
// synthetic cards so the layout can be reviewed without anyone's real data.
import Link from "next/link";
import { Sparkles } from "lucide-react";
import { RecommendationList } from "@/components/recommendations/recommendation-list";
import { PageHeader } from "@/components/shell/page-header";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { CalendarWidget } from "@/components/widgets/calendar/calendar-widget";
import { TasksWidget } from "@/components/widgets/tasks/tasks-widget";
import { demoModeEnabled } from "@/lib/demo";
import { demoRecommendations } from "@/lib/demo-data";
import { formatLongDate } from "@/lib/time";

export default function TodayPage() {
  const demo = demoModeEnabled();
  const now = new Date();

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6">
      <PageHeader
        eyebrow={formatLongDate(now)}
        title="Today"
        description="What deserves your attention, and the evidence behind it."
      />

      <section aria-labelledby="priorities-heading" className="flex flex-col gap-3">
        <div className="flex items-center justify-between gap-3">
          <h2
            id="priorities-heading"
            className="flex items-center gap-2 text-[11px] font-semibold tracking-[0.1em] text-muted-foreground uppercase"
          >
            <Sparkles aria-hidden className="size-3.5 text-accent" />
            Priorities
          </h2>
          {demo && <Badge variant="accent">Synthetic demo data</Badge>}
        </div>

        {demo ? (
          <>
            <RecommendationList initial={demoRecommendations()} />
            <p className="text-xs text-muted-foreground">
              Demo mode: these examples are invented and resolve locally — nothing is stored.
            </p>
          </>
        ) : (
          <EmptyState
            title="No recommendations yet"
            hint={
              <>
                The recommendation agent lands in E5. Until then this page shows the raw signal it
                will reason over. Want to see the layout with data?{" "}
                <code className="font-mono">pnpm seed</code> then run the web app with{" "}
                <code className="font-mono">DEMO_MODE=1</code>.
              </>
            }
          />
        )}
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <CalendarWidget days={1} title="Today’s schedule" limit={8} />
        <TasksWidget title="Tasks" limit={6} openOnly />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Jarvis</CardTitle>
          <Badge variant="muted">E5</Badge>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            Ask-anything lands with the agent. The command bar (
            <kbd className="font-mono text-xs">⌘K</kbd>) already navigates the app; when the agent
            ships it answers here, with evidence attached to every claim.
          </p>
          <p className="mt-2 text-xs text-muted-foreground">
            Read-only by design: nothing in this system writes to an external service without an
            explicit approval step.{" "}
            <Link href="/integrations" className="text-accent underline-offset-2 hover:underline">
              Integrations
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
