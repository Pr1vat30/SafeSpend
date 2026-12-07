import { apiFetch } from "@/lib/api-client";

export type Horizon = 30 | 60 | 90;

export function saveHorizon(days: Horizon) {
  return apiFetch<unknown>("/profile", {
    method: "PATCH",
    body: JSON.stringify({ horizon_days: days }),
  });
}
