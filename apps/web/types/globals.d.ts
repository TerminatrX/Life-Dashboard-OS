export {};

declare global {
  /**
   * Custom claims on the Clerk session token. `email` is added via the
   * dashboard session-token customization (docs/setup-deploy.md) and is
   * optional here precisely so callers must handle its absence (fail closed).
   */
  interface CustomJwtSessionClaims {
    email?: string;
  }
}
