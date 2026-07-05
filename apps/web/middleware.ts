import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";
import { isOwnerEmail } from "@/lib/allowlist";
import { clerkEnabled } from "@/lib/auth-mode";

const isPublicRoute = createRouteMatcher(["/sign-in(.*)"]);

const withClerk = clerkMiddleware(async (auth, req) => {
  if (isPublicRoute(req)) return;

  const { userId, sessionClaims, redirectToSignIn } = await auth();
  if (!userId) {
    return redirectToSignIn({ returnBackUrl: req.url });
  }

  // Single-user system: authenticated ≠ authorized. The email claim requires
  // the Clerk session-token customization (docs/setup-deploy.md); without it
  // this fails closed for everyone, including the owner.
  if (!isOwnerEmail(sessionClaims?.email, process.env.OWNER_EMAIL)) {
    if (req.nextUrl.pathname !== "/denied") {
      return NextResponse.rewrite(new URL("/denied", req.url), { status: 403 });
    }
  }
});

// Local-first: without Clerk keys the app is a single-user tool on the
// owner's machine — no sign-in wall, and the middleware stays out of the way.
// Setting both keys (a future web deployment) turns the full auth flow on.
function localPassthrough() {
  return NextResponse.next();
}

export default clerkEnabled() ? withClerk : localPassthrough;

export const config = {
  matcher: [
    // Skip Next.js internals and static assets, unless in search params.
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    // Always run for API routes.
    "/(api|trpc)(.*)",
  ],
};
