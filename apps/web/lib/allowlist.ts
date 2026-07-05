/**
 * Single-user allowlist (architecture §8): only the owner's email may use
 * the app. Fail closed — a missing session email (Clerk claim customization
 * forgotten) or missing OWNER_EMAIL config denies access, never grants it.
 */
export function isOwnerEmail(
  email: string | null | undefined,
  ownerEmail: string | null | undefined,
): boolean {
  if (!email || !ownerEmail) return false;
  return email.trim().toLowerCase() === ownerEmail.trim().toLowerCase();
}
