// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RecommendationCard } from "./recommendation-card";
import type { Recommendation } from "./types";

const recommendation: Recommendation = {
  id: "rec-1",
  action: "Move the gym block",
  rationale: "It collides with the product planning review.",
  priority: "high",
  estimatedMinutes: 5,
  relatedTo: { kind: "goal", label: "Train three times a week" },
  evidence: [
    { id: "evt-1", kind: "conflict", label: "Planning 09:30 overlaps Gym 09:00" },
    { id: "evt-2", kind: "free_window", label: "Free window 16:00–17:00" },
  ],
  status: "proposed",
};

describe("RecommendationCard", () => {
  it("shows the action, rationale, priority and estimate", () => {
    render(<RecommendationCard recommendation={recommendation} />);
    expect(screen.getByText("Move the gym block")).toBeTruthy();
    expect(screen.getByText(/collides with the product planning review/)).toBeTruthy();
    expect(screen.getByText("High")).toBeTruthy();
    expect(screen.getByText("5 min")).toBeTruthy();
    expect(screen.getByText(/Train three times a week/)).toBeTruthy();
  });

  it("keeps evidence behind 'Why am I seeing this?' and shows every item when opened", () => {
    render(<RecommendationCard recommendation={recommendation} />);
    expect(screen.queryByTestId("evidence-list")).toBeNull();

    const why = screen.getByRole("button", { name: /why am i seeing this/i });
    fireEvent.click(why);

    expect(why.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getAllByRole("listitem")).toHaveLength(recommendation.evidence.length);
    expect(screen.getByText("Planning 09:30 overlaps Gym 09:00")).toBeTruthy();
  });

  it("reports Accept / Done / Dismiss to the caller", () => {
    const onResolve = vi.fn();
    render(<RecommendationCard recommendation={recommendation} onResolve={onResolve} />);

    fireEvent.click(screen.getByRole("button", { name: "Accept" }));
    fireEvent.click(screen.getByRole("button", { name: /done/i }));
    fireEvent.click(screen.getByRole("button", { name: /dismiss/i }));

    expect(onResolve.mock.calls).toEqual([
      ["rec-1", "accepted"],
      ["rec-1", "done"],
      ["rec-1", "dismissed"],
    ]);
  });

  it("disables the controls when nothing can persist the decision", () => {
    render(<RecommendationCard recommendation={recommendation} />);
    expect(screen.getByRole("button", { name: "Accept" }).hasAttribute("disabled")).toBe(true);
  });

  it("locks an already-resolved recommendation", () => {
    const onResolve = vi.fn();
    render(
      <RecommendationCard
        recommendation={{ ...recommendation, status: "done" }}
        onResolve={onResolve}
      />,
    );
    expect(screen.getByRole("button", { name: /dismiss/i }).hasAttribute("disabled")).toBe(true);
  });
});
