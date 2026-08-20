"use client";

// The product's core UI primitive (CLAUDE.md: recommendations over
// dashboards). One card = one decision: what to do, why, what it is based on,
// and three ways to resolve it.
//
// E2.5 renders it from synthetic data; E5 renders the same component from
// `recommendations` rows. Nothing here knows where the data came from.
import { useState } from "react";
import { Check, ChevronRight, Clock, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { Recommendation, RecommendationStatus } from "./types";

const PRIORITY_BADGE = {
  high: { variant: "warning" as const, label: "High" },
  medium: { variant: "default" as const, label: "Medium" },
  low: { variant: "muted" as const, label: "Low" },
};

const EVIDENCE_LABEL: Record<Recommendation["evidence"][number]["kind"], string> = {
  calendar_event: "Calendar",
  task: "Task",
  goal: "Goal",
  conflict: "Conflict",
  free_window: "Free window",
};

type Props = {
  recommendation: Recommendation;
  /** Absent while no persistence layer exists — controls are then read-only. */
  onResolve?: (id: string, status: RecommendationStatus) => void;
};

export function RecommendationCard({ recommendation, onResolve }: Props) {
  const [showEvidence, setShowEvidence] = useState(false);
  const priority = PRIORITY_BADGE[recommendation.priority];
  const resolved = recommendation.status !== "proposed";

  return (
    <article
      data-testid="recommendation-card"
      className={cn(
        "rounded-lg border border-border bg-card p-4 transition-opacity",
        resolved && "opacity-55",
      )}
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className={cn(
            "mt-1.5 size-1.5 shrink-0 rounded-full",
            recommendation.priority === "high" ? "bg-warning" : "bg-muted-foreground/50",
          )}
        />
        <div className="min-w-0 flex-1">
          <h3
            className={cn(
              "text-[15px] leading-snug font-medium",
              resolved && "line-through decoration-muted-foreground/60",
            )}
          >
            {recommendation.action}
          </h3>
          <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
            {recommendation.rationale}
          </p>

          <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <Badge variant={priority.variant}>{priority.label}</Badge>
            {recommendation.estimatedMinutes !== undefined && (
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                <Clock aria-hidden className="size-3.5" />
                {recommendation.estimatedMinutes} min
              </span>
            )}
            {recommendation.relatedTo && (
              <span className="truncate text-xs text-muted-foreground">
                {recommendation.relatedTo.kind === "goal" ? "Goal" : "Project"} ·{" "}
                {recommendation.relatedTo.label}
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 pl-4.5">
        <Button
          variant="ghost"
          size="xs"
          aria-expanded={showEvidence}
          onClick={() => setShowEvidence((shown) => !shown)}
          className="text-muted-foreground hover:text-foreground"
        >
          <ChevronRight
            aria-hidden
            className={cn("transition-transform", showEvidence && "rotate-90")}
          />
          Why am I seeing this?
        </Button>

        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="xs"
            disabled={!onResolve || resolved}
            onClick={() => onResolve?.(recommendation.id, "accepted")}
          >
            Accept
          </Button>
          <Button
            variant="ghost"
            size="xs"
            disabled={!onResolve || resolved}
            onClick={() => onResolve?.(recommendation.id, "done")}
          >
            <Check aria-hidden />
            Done
          </Button>
          <Button
            variant="ghost"
            size="xs"
            disabled={!onResolve || resolved}
            onClick={() => onResolve?.(recommendation.id, "dismissed")}
            className="text-muted-foreground"
          >
            <X aria-hidden />
            Dismiss
          </Button>
        </div>
      </div>

      {showEvidence && (
        <div className="mt-2 ml-4.5 rounded-md border border-border bg-background/60 p-3">
          <p className="text-[11px] font-semibold tracking-[0.08em] text-muted-foreground uppercase">
            Evidence
          </p>
          <ul className="mt-2 space-y-1.5" data-testid="evidence-list">
            {recommendation.evidence.map((evidence) => (
              <li key={evidence.id} className="flex items-baseline gap-2 text-xs">
                <span className="w-24 shrink-0 font-mono text-[10px] tracking-wide text-muted-foreground uppercase">
                  {EVIDENCE_LABEL[evidence.kind]}
                </span>
                <span className="min-w-0 flex-1 text-foreground/85">{evidence.label}</span>
              </li>
            ))}
          </ul>
          <p className="mt-2.5 text-[11px] text-muted-foreground">
            Facts the recommendation was built from — not the model’s reasoning.
          </p>
        </div>
      )}
    </article>
  );
}
