/**
 * Synthetic demo mode (docs/privacy.md).
 *
 * `DEMO_MODE=1` switches surfaces that have no data source yet (today's
 * recommendations) from an honest empty state to clearly-labelled synthetic
 * examples, and swaps the account chip to the fictional demo persona. It
 * changes presentation only — every real read path (calendar, tasks,
 * activity, integrations) stays exactly the same, populated by the synthetic
 * seed (`pnpm seed`) rather than by anyone's personal accounts.
 *
 * Off by default: a personal runtime must never show invented data.
 * Server-side only.
 */
export function demoModeEnabled(): boolean {
  return process.env.DEMO_MODE === "1";
}
