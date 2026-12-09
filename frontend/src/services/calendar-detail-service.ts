import { apiFetch } from "@/lib/api-client";

// Fields consumed by the projection's daily detail.
interface CalendarEntry {
  source: "recurring" | "planned";
  source_id: number;
  category_name: string | null;
  name: string;
  type: "income" | "expense" | "saving";
  amount: string;
}
interface CalendarDay {
  date: string;
  entries: CalendarEntry[];
  total_income: string;
  total_expense: string;
  total_saving: string;
}
export interface CalendarDetailMonth {
  days: CalendarDay[];
  horizon_start: string;
  horizon_end: string;
  forecast_unavailable_reason: string | null;
}

export function getCalendarMonth(month: string, signal: AbortSignal) {
  return apiFetch<CalendarDetailMonth>(`/calendar?month=${encodeURIComponent(month)}`, { signal, cache: "no-store" });
}
