"use client";

// Today's ranked list. In E2.5 the only source is synthetic demo data, so
// resolution is local-only state — nothing is persisted and the banner above
// says as much. E5 swaps `onResolve` for the API call and deletes the note.
import { useState } from "react";
import type { Recommendation, RecommendationStatus } from "./types";
import { RecommendationCard } from "./recommendation-card";

export function RecommendationList({ initial }: { initial: Recommendation[] }) {
  const [recommendations, setRecommendations] = useState(initial);

  function resolve(id: string, status: RecommendationStatus) {
    setRecommendations((current) =>
      current.map((rec) => (rec.id === id ? { ...rec, status } : rec)),
    );
  }

  return (
    <div className="flex flex-col gap-2.5">
      {recommendations.map((recommendation) => (
        <RecommendationCard
          key={recommendation.id}
          recommendation={recommendation}
          onResolve={resolve}
        />
      ))}
    </div>
  );
}
