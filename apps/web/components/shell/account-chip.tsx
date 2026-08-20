// Account/status chip.
//
// PRIVACY: this never renders the signed-in user's email address. The shell is
// what appears in screenshots, demos, screen recordings and bug reports, and
// an email is the one identifier that turns all of those into a disclosure
// (docs/privacy.md). Clerk's own UserButton still exposes the account details
// on click — user-initiated, not ambient.
import { UserButton } from "@clerk/nextjs";
import { Badge } from "@/components/ui/badge";
import { clerkEnabled } from "@/lib/auth-mode";
import { demoModeEnabled } from "@/lib/demo";
import { DEMO_PERSONA } from "@/lib/demo-data";

export function AccountChip() {
  const demo = demoModeEnabled();
  const withClerk = clerkEnabled();

  return (
    <div className="flex items-center gap-2">
      {demo ? (
        <>
          <span
            aria-hidden
            className="grid size-7 place-items-center rounded-full bg-secondary font-mono text-[10px] font-semibold text-muted-foreground"
          >
            {DEMO_PERSONA.initials}
          </span>
          <span className="hidden text-sm text-muted-foreground sm:inline">
            {DEMO_PERSONA.name}
          </span>
          <Badge variant="accent">Demo data</Badge>
        </>
      ) : (
        <>
          <span className="hidden text-sm text-muted-foreground sm:inline">Owner</span>
          {withClerk ? <UserButton /> : <Badge variant="muted">Local</Badge>}
        </>
      )}
    </div>
  );
}
