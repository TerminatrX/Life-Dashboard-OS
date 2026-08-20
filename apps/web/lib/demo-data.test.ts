import { describe, expect, it } from "vitest";
import { DEMO_PERSONA, demoRecommendations } from "./demo-data";
import { demoModeEnabled } from "./demo";

// These assertions are the automated half of the synthetic-data invariant in
// docs/privacy.md: committed demo content must be invented, never derived
// from the owner's real life. They fail loudly if someone ever pastes a real
// event, contact, or address in here.
const EMAIL = /[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}/i;
const PHONE = /\+?\d[\d\s().-]{7,}\d/;
// RFC 2606 reserved names — the only domains a fixture may legitimately use.
const RESERVED_DOMAIN = /@(example\.(com|org|net)|.*\.invalid|localhost)$/i;

function corpus(): string {
  return demoRecommendations()
    .flatMap((rec) => [
      rec.action,
      rec.rationale,
      rec.relatedTo?.label ?? "",
      ...rec.evidence.map((evidence) => evidence.label),
    ])
    .join("\n");
}

describe("demo mode", () => {
  it("is off unless explicitly switched on", () => {
    expect(demoModeEnabled()).toBe(false);
  });
});

describe("demo fixtures", () => {
  it("uses an obviously fictional persona", () => {
    expect(DEMO_PERSONA.name).toBe("Alex Example");
  });

  it("contains no email addresses outside reserved example domains", () => {
    for (const match of corpus().match(new RegExp(EMAIL, "gi")) ?? []) {
      expect(match, `${match} is not a reserved example address`).toMatch(RESERVED_DOMAIN);
    }
  });

  it("contains no phone-number-shaped strings", () => {
    expect(corpus()).not.toMatch(PHONE);
  });

  it("cites at least one piece of evidence per recommendation", () => {
    // The explainability invariant (CLAUDE.md) applies to demo data too —
    // otherwise the demo shows a UI the real agent is not allowed to produce.
    for (const rec of demoRecommendations()) {
      expect(rec.evidence.length, `${rec.id} has no evidence`).toBeGreaterThan(0);
      expect(rec.status).toBe("proposed");
      expect(rec.id.startsWith("demo-")).toBe(true);
    }
  });
});
