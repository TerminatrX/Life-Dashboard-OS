// The recommendation contract the UI renders against. Deliberately shaped
// like the `recommendations` table (architecture §5: action_md, rationale_md,
// priority_score, evidence jsonb, status) so E5 replaces the demo loader with
// a typed DB/API read — and no component changes.
//
// Evidence is required by the type, not optional: "every recommendation must
// trace back to supporting evidence" (CLAUDE.md) is enforced at the boundary.

export type EvidenceKind = "calendar_event" | "task" | "goal" | "conflict" | "free_window";

export type Evidence = {
  /** Row id in the source table once E5 is live; a demo id until then. */
  id: string;
  kind: EvidenceKind;
  /** Human-readable fact — never a model's reasoning, only what was observed. */
  label: string;
};

export type RecommendationPriority = "high" | "medium" | "low";

export type RecommendationStatus = "proposed" | "accepted" | "done" | "dismissed";

export type Recommendation = {
  id: string;
  /** One-line imperative: what to actually do. */
  action: string;
  /** Short "because…" — the explanation, not the chain of thought. */
  rationale: string;
  priority: RecommendationPriority;
  estimatedMinutes?: number;
  relatedTo?: { kind: "goal" | "project"; label: string };
  evidence: Evidence[];
  status: RecommendationStatus;
};
