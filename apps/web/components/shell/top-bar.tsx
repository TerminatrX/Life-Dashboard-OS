// Top bar: the two things that must be reachable from every page — ask Jarvis
// (⌘K) and capture something before it is forgotten.
import { createTask } from "@/components/widgets/tasks/actions";
import { QuickAdd } from "@/components/widgets/tasks/quick-add";
import { AccountChip } from "./account-chip";
import { CommandBar } from "./command-bar";

export function TopBar() {
  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-border bg-background/85 px-4 backdrop-blur-sm lg:px-6">
      <div className="flex-1">
        <CommandBar />
      </div>
      {/* Quick capture posts through E4's real task action — no throwaway path. */}
      <div className="hidden w-64 md:block">
        <QuickAdd action={createTask} compact />
      </div>
      <AccountChip />
    </header>
  );
}
