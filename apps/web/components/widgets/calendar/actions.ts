"use server";

import { redirect } from "next/navigation";
import { api } from "@/lib/api";

// Fetch the Google authorize URL from the API (which owns the client id and
// signs the state), then send the browser there. Google redirects back to
// the API callback, which lands the user on the dashboard again.
export async function connectGoogle(): Promise<void> {
  const { data, response } = await api.GET("/api/v1/google/connect");
  if (!data) {
    throw new Error(
      response.status === 503
        ? "Google connector is not configured — see docs/setup-google.md"
        : `connect failed: ${response.status}`,
    );
  }
  redirect(data.authorize_url);
}
