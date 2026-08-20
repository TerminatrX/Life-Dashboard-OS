"use client";

// Primary navigation. Collapses to an icon rail below `lg` rather than hiding
// behind a hamburger: the rail keeps every destination one click away without
// a drawer's focus-trap machinery.
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { isActive, NAV, type NavItem } from "./nav";

function ItemRow({ item, active }: { item: NavItem; active: boolean }) {
  const shared =
    "flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm transition-colors lg:px-2.5";
  const Icon = item.icon;

  if (item.status === "planned") {
    return (
      <span
        className={cn(shared, "cursor-default text-muted-foreground/50")}
        title={item.note ?? "Planned"}
        aria-disabled="true"
        data-testid="nav-planned"
      >
        <Icon aria-hidden className="size-4 shrink-0" />
        <span className="hidden min-w-0 flex-1 truncate lg:inline">{item.label}</span>
        <span className="hidden text-[10px] tracking-wide text-muted-foreground/60 lg:inline">
          soon
        </span>
        <span className="sr-only lg:hidden">{item.label} — planned</span>
      </span>
    );
  }

  return (
    <Link
      href={item.href ?? "/"}
      aria-current={active ? "page" : undefined}
      className={cn(
        shared,
        active
          ? "bg-accent-muted text-accent"
          : "text-muted-foreground hover:bg-secondary/60 hover:text-foreground",
      )}
    >
      <Icon aria-hidden className="size-4 shrink-0" />
      <span className="hidden min-w-0 flex-1 truncate lg:inline">{item.label}</span>
      <span className="sr-only lg:hidden">{item.label}</span>
    </Link>
  );
}

export function Sidebar() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Primary"
      className="sticky top-0 flex h-svh w-14 shrink-0 flex-col gap-5 overflow-y-auto border-r border-border bg-background px-2 py-4 lg:w-56 lg:px-3"
    >
      <Link href="/" className="flex items-center gap-2 px-1 lg:px-1.5">
        <span
          aria-hidden
          className="grid size-6 shrink-0 place-items-center rounded-[7px] bg-accent-muted font-mono text-[11px] font-semibold text-accent"
        >
          LD
        </span>
        <span className="hidden text-sm font-semibold tracking-tight lg:inline">
          Life Dashboard
        </span>
      </Link>

      {NAV.map((section) => (
        <div key={section.label} className="flex flex-col gap-0.5">
          <p className="hidden px-2.5 pb-1 text-[10px] font-semibold tracking-[0.12em] text-muted-foreground/60 uppercase lg:block">
            {section.label}
          </p>
          {section.items.map((item) => (
            <ItemRow
              key={item.label}
              item={item}
              active={Boolean(item.href) && isActive(pathname, item.href!)}
            />
          ))}
        </div>
      ))}
    </nav>
  );
}
