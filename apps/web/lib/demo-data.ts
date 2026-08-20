// Synthetic demo fixtures — independently invented, never derived from anyone's
// real calendar, tasks, or accounts (docs/privacy.md). The persona is
// deliberately, obviously fictional.
//
// Scope: recommendations only. Every other demo surface is fed by the API's
// synthetic seed through the normal read paths, so demo mode never forks the
// application architecture.
import type { Recommendation } from "@/components/recommendations/types";

export const DEMO_PERSONA = {
  name: "Alex Example",
  initials: "AE",
} as const;

export function demoRecommendations(): Recommendation[] {
  return [
    {
      id: "demo-rec-1",
      action: "Move the gym block — it collides with the product planning review",
      rationale:
        "Product planning was moved to 09:30 and now overlaps your gym block. The 16:00–17:00 window is free today.",
      priority: "high",
      estimatedMinutes: 5,
      relatedTo: { kind: "goal", label: "Train three times a week" },
      evidence: [
        { id: "demo-evt-1", kind: "conflict", label: "Product planning 09:30–10:30 overlaps Gym 09:00–10:00" },
        { id: "demo-evt-2", kind: "free_window", label: "Free window today 16:00–17:00" },
      ],
      status: "proposed",
    },
    {
      id: "demo-rec-2",
      action: "Draft the project proposal review before the 14:00 sync",
      rationale:
        "The review is the only task due today and the sync depends on it. You have a 90-minute open block beforehand.",
      priority: "high",
      estimatedMinutes: 45,
      relatedTo: { kind: "project", label: "Q3 platform proposal" },
      evidence: [
        { id: "demo-task-1", kind: "task", label: "Review project proposal — due today, high priority" },
        { id: "demo-evt-3", kind: "free_window", label: "Free window today 11:30–13:00" },
      ],
      status: "proposed",
    },
    {
      id: "demo-rec-3",
      action: "Renew the vehicle registration",
      rationale: "Due Friday, takes ten minutes, and it is the only item with a hard external deadline this week.",
      priority: "medium",
      estimatedMinutes: 10,
      evidence: [{ id: "demo-task-2", kind: "task", label: "Renew vehicle registration — due Friday" }],
      status: "proposed",
    },
  ];
}
