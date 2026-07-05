import { redirect } from "next/navigation";
import { SignIn } from "@clerk/nextjs";
import { clerkEnabled } from "@/lib/auth-mode";

export default function SignInPage() {
  // Local mode has no login — there is nothing to sign in to.
  if (!clerkEnabled()) redirect("/");

  return (
    <main className="flex min-h-screen items-center justify-center p-8">
      <SignIn />
    </main>
  );
}
