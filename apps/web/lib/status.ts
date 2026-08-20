// System-health reads shared by the calendar widget, the context rail, and the
// Integrations page — one loader each, so "is Google connected?" cannot be
// answered three different ways.
//
// Both loaders fail soft: a down API or DB degrades a panel, never the page.
import { api } from "@/lib/api";
import type { components } from "@lifedash/contracts";

export type GoogleStatus = components["schemas"]["GoogleStatus"];

/** Minutes after which the 5-minute poll is considered behind. */
export const STALE_AFTER_MINUTES = 15;

export async function getApiStatus(): Promise<string> {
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

export async function getGoogleStatus(): Promise<GoogleStatus | null> {
  try {
    const { data } = await api.GET("/api/v1/google/status", {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    return data ?? null;
  } catch {
    return null; // API down: surfaces still render whatever the DB has
  }
}

export type CalendarHealth = {
  tone: "ok" | "warn" | "idle" | "down";
  label: string;
  detail: string;
};

/** Single interpretation of connector state, shared by every surface. */
export function calendarHealth(
  status: GoogleStatus | null,
  now: Date = new Date(),
): CalendarHealth {
  if (status === null) return { tone: "down", label: "Unknown", detail: "API unreachable" };
  if (!status.configured)
    return { tone: "idle", label: "Not configured", detail: "docs/setup-google.md" };
  if (!status.connected) return { tone: "idle", label: "Not connected", detail: "Connect to sync" };
  if (status.status === "reauth_required")
    return { tone: "warn", label: "Reconnect needed", detail: "Token expired" };

  const syncedAt = status.last_synced_at ? new Date(status.last_synced_at) : null;
  if (syncedAt === null) return { tone: "ok", label: "Connected", detail: "Awaiting first sync" };

  const minutes = Math.round((now.getTime() - syncedAt.getTime()) / 60_000);
  return minutes > STALE_AFTER_MINUTES
    ? { tone: "warn", label: "Behind", detail: `Synced ${minutes} min ago` }
    : { tone: "ok", label: "Connected", detail: `Synced ${minutes} min ago` };
}
