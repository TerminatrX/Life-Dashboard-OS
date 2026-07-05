import { redirect } from "next/navigation";
import { SignOutButton } from "@clerk/nextjs";
import { clerkEnabled } from "@/lib/auth-mode";

// Rewrite target for authenticated non-owners (see middleware.ts).
// Only reachable in clerk mode; local mode has no accounts to deny.
export default function DeniedPage() {
  if (!clerkEnabled()) redirect("/");

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col items-center justify-center gap-4 p-8 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">Not your dashboard</h1>
      <p className="text-sm opacity-70">
        This is a single-user system and your account is not the owner. If it should be, set{" "}
        <code className="font-mono">OWNER_EMAIL</code> to your address.
      </p>
      <SignOutButton>
        <button className="rounded-md border px-4 py-2 text-sm hover:bg-black/5 dark:hover:bg-white/10">
          Sign out
        </button>
      </SignOutButton>
    </main>
  );
}
