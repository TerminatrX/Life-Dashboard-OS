/**
 * Local-first switch, mirrored by the API's AUTH_MODE setting: the app runs
 * without any login on the owner's machine until Clerk keys are configured
 * (a future web deployment). Server-side only — middleware, layouts, pages.
 */
export function clerkEnabled(): boolean {
  return Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY && process.env.CLERK_SECRET_KEY);
}
