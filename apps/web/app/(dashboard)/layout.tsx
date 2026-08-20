// The permanent application shell (E2.5): sidebar → top bar → content → rail.
// Every dashboard route renders inside it, so pages only own their content.
import { Suspense } from "react";
import { ContextRail } from "@/components/shell/context-rail";
import { Sidebar } from "@/components/shell/sidebar";
import { TopBar } from "@/components/shell/top-bar";

// Everything here reads live DB/API state; nothing is safe to cache.
export const dynamic = "force-dynamic";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-svh">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar />
        <div className="flex min-w-0 flex-1">
          <main className="min-w-0 flex-1 px-4 py-6 lg:px-6">{children}</main>
          <aside
            aria-label="Context"
            className="hidden w-72 shrink-0 border-l border-border xl:block"
          >
            <div className="sticky top-14">
              {/* A slow API must not delay the page the user asked for. */}
              <Suspense
                fallback={<p className="px-4 py-4 text-xs text-muted-foreground">Loading context…</p>}
              >
                <ContextRail />
              </Suspense>
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
}
