// Walking-skeleton page: proves web → api wiring end to end. Local-first:
// no login unless Clerk keys are configured (see lib/auth-mode.ts). The
// recommendations card replaces this as the page in E5.
import { UserButton } from "@clerk/nextjs";
import { currentUser } from "@clerk/nextjs/server";
import { clerkEnabled } from "@/lib/auth-mode";

export const dynamic = "force-dynamic";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

async function getApiStatus(): Promise<string> {
  try {
    const res = await fetch(`${API_URL}/healthz`, {
      cache: "no-store",
      // A hung (not down) API must not block the render indefinitely.
      signal: AbortSignal.timeout(3000),
    });
    if (!res.ok) return "unhealthy";
    const body = (await res.json()) as { status: string };
    return body.status;
  } catch {
    return "unreachable";
  }
}

export default async function DashboardPage() {
  const withClerk = clerkEnabled();
  const [apiStatus, user] = await Promise.all([
    getApiStatus(),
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
      <main className="flex flex-1 flex-col items-center justify-center gap-4">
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
      </main>
    </div>
  );
}
