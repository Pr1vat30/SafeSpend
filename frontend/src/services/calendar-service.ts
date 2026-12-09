/**
 * Calendar service: wraps GET /calendar (RF_CG_1), so components never build URLs themselves.
 */

import { apiFetch } from "@/lib/api-client";

export type EntryType = "income" | "expense" | "saving";

/** Amounts are decimal strings (e.g. "12.50"), exactly as the backend sends them. */
export interface CalendarEntry {
  source: "recurring" | "planned";
  source_id: number;
  name: string;
  type: EntryType;
  amount: string;
  id_category: number;
  category_name: string | null;
  frequency: "weekly" | "monthly" | "yearly" | null;
  is_installment: boolean;
}

export interface CalendarDay {
  date: string;
  total_income: string;
  total_expense: string;
  total_saving: string;
  entries: CalendarEntry[];
}

export interface DailyBalance {
  date: string;
  balance: string;
}

/**
 * Month limited to the projection horizon: days outside `horizon_start`–`horizon_end` have no
 * entries and no balance. `days` lists only the days with entries; `daily_balances` has the
 * expected end-of-day balance of every day of the month in the horizon (empty, with
 * `forecast_unavailable_reason`, when the projection cannot be computed).
 */
export interface CalendarMonth {
  month: string;
  horizon_start: string;
  horizon_end: string;
  total_income: string;
  total_expense: string;
  total_saving: string;
  days: CalendarDay[];
  daily_balances: DailyBalance[];
  forecast_unavailable_reason: string | null;
}

/** Same token as the other services: `safespend_token` or `NEXT_PUBLIC_DEV_TOKEN` in dev. */
function authHeaders(): Record<string, string> {
  const token =
    (typeof window !== "undefined" ? window.localStorage.getItem("safespend_token") : null) ??
    process.env.NEXT_PUBLIC_DEV_TOKEN;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export const calendarService = {
  /** `month` as yyyy-mm. */
  getMonth(month: string): Promise<CalendarMonth> {
    return apiFetch<CalendarMonth>(`/calendar?month=${encodeURIComponent(month)}`, {
      headers: authHeaders(),
    });
  },
};
