// The application's permanent navigation model (E2.5). One typed source of
// truth so the sidebar, the ⌘K palette, and future breadcrumbs cannot drift.
//
// Honesty rule, enforced by nav.test.ts: an item is either `live` (a route
// that exists and does something real) or `planned` (no href, rendered as a
// disabled entry). There is no third state where the UI pretends.
import {
  Activity,
  CalendarDays,
  FolderKanban,
  HeartPulse,
  House,
  ListTodo,
  Mail,
  Plug,
  Settings,
  Sparkles,
  Target,
  Wallet,
  Zap,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  label: string;
  icon: LucideIcon;
  /** Present iff status is "live". */
  href?: string;
  status: "live" | "planned";
  /** Shown on hover/aria for planned items: what has to happen first. */
  note?: string;
};

export type NavSection = {
  label: string;
  items: NavItem[];
};

export const NAV: NavSection[] = [
  {
    label: "Primary",
    items: [{ label: "Today", icon: Sparkles, href: "/", status: "live" }],
  },
  {
    label: "Plan",
    items: [
      { label: "Calendar", icon: CalendarDays, href: "/calendar", status: "live" },
      { label: "Tasks", icon: ListTodo, href: "/tasks", status: "live" },
      { label: "Goals", icon: Target, status: "planned", note: "Planned — no connector yet" },
      {
        label: "Projects",
        icon: FolderKanban,
        status: "planned",
        note: "Planned — no connector yet",
      },
    ],
  },
  {
    label: "Life",
    items: [
      { label: "Email", icon: Mail, status: "planned", note: "Planned — Gmail is post-MVP" },
      { label: "Finance", icon: Wallet, status: "planned", note: "Planned — no connector yet" },
      { label: "Health", icon: HeartPulse, status: "planned", note: "Planned — no connector yet" },
      { label: "Home", icon: House, status: "planned", note: "Planned — no connector yet" },
    ],
  },
  {
    label: "System",
    items: [
      { label: "Activity", icon: Activity, href: "/activity", status: "live" },
      {
        label: "Automations",
        icon: Zap,
        status: "planned",
        note: "Planned — arrives with the agent",
      },
      { label: "Integrations", icon: Plug, href: "/integrations", status: "live" },
      { label: "Settings", icon: Settings, href: "/settings", status: "live" },
    ],
  },
];

/** Flat view of everything that actually routes — what ⌘K can navigate to. */
export function liveItems(): (NavItem & { href: string })[] {
  return NAV.flatMap((section) => section.items).filter(
    (item): item is NavItem & { href: string } => item.status === "live" && Boolean(item.href),
  );
}

/** Active-state rule: exact match, except nested routes under a section. */
export function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}
