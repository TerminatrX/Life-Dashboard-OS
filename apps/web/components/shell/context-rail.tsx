// Right context rail (xl and up): the four things worth knowing without
// leaving the page you are on. Real data only — where a domain does not exist
// yet, the rail says so instead of inventing a number.
//
// Collapses out entirely below `xl` (see the dashboard layout); nothing here
// is unique to the rail — the reconnect banner and today's schedule are also
// on Today, so small screens lose no information.
import { CalendarClock, ShieldCheck, Timer } from "lucide-react";
import { upcomingCalendarEvents, type CalendarEventRow } from "@/lib/db";
import { calendarHealth, getApiStatus, getGoogleStatus } from "@/lib/status";
import { cn } from "@/lib/utils";
import {
  formatClock,
  formatDayLabel,
  formatDuration,
  formatTimeRange,
  minutesBetween,
} from "@/lib/time";

const TONE_DOT = {
  ok: "bg-success",
  warn: "bg-warning",
  idle: "bg-muted-foreground/50",
  down: "bg-destructive",
};

function Section({
  title,
  icon,
  children,
}: {
  title: string;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="border-b border-border px-4 py-3.5 last:border-b-0">
      <p className="flex items-center gap-1.5 text-[10px] font-semibold tracking-[0.12em] text-muted-foreground uppercase">
        {icon}
        {title}
      </p>
      <div className="mt-2">{children}</div>
    </section>
  );
}

function StatusRow({
  label,
  tone,
  detail,
}: {
  label: string;
  tone: keyof typeof TONE_DOT;
  detail: string;
}) {
  return (
    <div className="flex items-center gap-2 py-0.5 text-xs">
      <span aria-hidden className={cn("size-1.5 shrink-0 rounded-full", TONE_DOT[tone])} />
      <span className="min-w-0 flex-1 truncate text-foreground/85">{label}</span>
      <span className="shrink-0 text-[11px] text-muted-foreground">{detail}</span>
    </div>
  );
}

function splitNowNext(events: CalendarEventRow[], now: Date) {
  const current = events.find((event) => event.starts_at <= now && event.ends_at > now) ?? null;
  const next = events.find((event) => event.starts_at > now) ?? null;
  return { current, next };
}

export async function ContextRail() {
  const now = new Date();
  const [events, google, apiStatus] = await Promise.all([
    upcomingCalendarEvents(2, 20).catch(() => null),
    getGoogleStatus(),
    getApiStatus(),
  ]);
  const { current, next } = splitNowNext(events ?? [], now);
  const health = calendarHealth(google, now);
  const minutesToNext = next ? minutesBetween(now, next.starts_at) : null;

  return (
    <div className="flex flex-col">
      <Section title="Now / Next" icon={<CalendarClock aria-hidden className="size-3" />}>
        {events === null ? (
          <p className="text-xs text-destructive">database unreachable</p>
        ) : current ? (
          <>
            <p className="truncate text-sm">{current.title}</p>
            <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
              now · ends {formatClock(current.ends_at)}
            </p>
          </>
        ) : next ? (
          <>
            <p className="truncate text-sm">{next.title}</p>
            <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
              {formatDayLabel(next.starts_at, now)} · {formatTimeRange(next.starts_at, next.ends_at)}
            </p>
          </>
        ) : (
          <p className="text-xs text-muted-foreground">Nothing scheduled</p>
        )}
      </Section>

      <Section title="Focus window" icon={<Timer aria-hidden className="size-3" />}>
        {minutesToNext === null || minutesToNext > 8 * 60 ? (
          <p className="text-sm">Open — nothing booked ahead</p>
        ) : minutesToNext <= 0 ? (
          <p className="text-sm">In a meeting</p>
        ) : (
          <>
            <p className="text-sm">{formatDuration(minutesToNext)} free</p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">until “{next?.title}”</p>
          </>
        )}
      </Section>

      <Section title="Integrations" icon={<ShieldCheck aria-hidden className="size-3" />}>
        <StatusRow label="Google Calendar" tone={health.tone} detail={health.label} />
        <StatusRow
          label="API"
          tone={apiStatus === "ok" ? "ok" : "down"}
          detail={apiStatus === "ok" ? "healthy" : apiStatus}
        />
      </Section>

      <Section title="Pending approvals" icon={<ShieldCheck aria-hidden className="size-3" />}>
        <p className="text-sm">None</p>
        <p className="mt-0.5 text-[11px] text-muted-foreground">
          The system has no external write path — approvals appear here when one exists.
        </p>
      </Section>
    </div>
  );
}
