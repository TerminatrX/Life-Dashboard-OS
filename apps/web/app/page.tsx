// Walking-skeleton page: proves web → api wiring end to end.
// The recommendations card replaces this as the page in E5.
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
  const apiStatus = await getApiStatus();

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center gap-4 p-8">
      <h1 className="text-3xl font-semibold tracking-tight">Life Dashboard OS</h1>
      <p className="text-sm opacity-70">
        Walking skeleton — widgets arrive with E3/E4, recommendations with E5.
      </p>
      <p className="text-sm">
        API status:{" "}
        <span className={apiStatus === "ok" ? "font-mono text-green-600" : "font-mono text-red-600"}>
          {apiStatus}
        </span>
      </p>
    </main>
  );
}
