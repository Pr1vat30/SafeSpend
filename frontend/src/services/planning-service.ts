/**
 * Planning service: wraps the backend endpoints of the recurring rules (RF_CF_2), the planned
 * transactions (RF_CF_6) and the alerts (RF_CG_3), so components never build URLs themselves.
 */

import { apiFetch } from "@/lib/api-client";

export type MovementType = "income" | "expense";
export type CategoryType = MovementType | "both";
export type Frequency = "weekly" | "monthly" | "yearly";
export type RuleStatus = "active" | "suspended" | "terminated";
export type PlannedStatus = "planned" | "pending_confirmation" | "recorded" | "cancelled";

/** Category of a movement; the backend allows `both` for categories usable by incomes and expenses. */
export interface Category {
  id_category: number;
  name: string;
  type: CategoryType;
  is_default: boolean;
}

/** Amounts are decimal strings (e.g. "12.50"), exactly as the backend sends them. */
export interface RecurringRule {
  id_recurring_rule: number;
  id_category: number;
  id_goal: number | null;
  name: string;
  type: string;
  amount: string;
  frequency: Frequency;
  first_occurrence_date: string;
  end_date: string | null;
  last_processed_occurrence_date: string | null;
  is_installment: boolean;
  status: RuleStatus;
  created_at: string;
}

export interface RecurringRuleInput {
  name: string;
  type: MovementType;
  amount: string;
  id_category: number;
  frequency: Frequency;
  first_occurrence_date: string;
  end_date: string | null;
}

/** STS and risk before/after a rule; `needs_confirmation` is true for Attenzione or Critico. */
export interface RulePreview {
  safe_to_spend_before: string;
  risk_level_before: string;
  safe_to_spend_after: string;
  risk_level_after: string;
  minimum_balance_after: string;
  critical_date_after: string;
  needs_confirmation: boolean;
}

export interface PlannedTransaction {
  id_planned_transaction: number;
  id_category: number;
  name: string;
  type: string;
  amount: string;
  planned_date: string;
  description: string | null;
  origin: string;
  status: PlannedStatus;
  created_at: string;
}

export interface PlannedTransactionInput {
  name: string;
  type: MovementType;
  amount: string;
  id_category: number;
  planned_date: string;
  description: string | null;
}

export interface Alert {
  id_alert: number;
  type: "risk_level" | "impending_expense" | "sts_drop";
  message: string;
  trigger_date: string;
  status: "active" | "read" | "resolved";
  created_at: string;
  resolved_at: string | null;
}

/** Same token as the transaction service: `safespend_token` or `NEXT_PUBLIC_DEV_TOKEN` in dev. */
function authHeaders(): Record<string, string> {
  const token =
    (typeof window !== "undefined" ? window.localStorage.getItem("safespend_token") : null) ??
    process.env.NEXT_PUBLIC_DEV_TOKEN;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

function send(method: string, body?: unknown): RequestInit {
  return { method, headers: authHeaders(), body: body === undefined ? undefined : JSON.stringify(body) };
}

export const categoryService = {
  list(): Promise<Category[]> {
    return apiFetch<Category[]>("/categories", { headers: authHeaders() });
  },
};

export const recurringRuleService = {
  list(): Promise<RecurringRule[]> {
    return apiFetch<RecurringRule[]>("/recurring-rules", { headers: authHeaders() });
  },
  create(input: RecurringRuleInput): Promise<RecurringRule> {
    return apiFetch<RecurringRule>("/recurring-rules", send("POST", input));
  },
  update(id: number, input: RecurringRuleInput): Promise<RecurringRule> {
    return apiFetch<RecurringRule>(`/recurring-rules/${id}`, send("PATCH", input));
  },
  previewNew(input: RecurringRuleInput): Promise<RulePreview> {
    return apiFetch<RulePreview>("/recurring-rules/preview", send("POST", input));
  },
  previewAmount(id: number, amount: string): Promise<RulePreview> {
    return apiFetch<RulePreview>(`/recurring-rules/${id}/preview`, send("POST", { amount }));
  },
  suspend(id: number): Promise<RecurringRule> {
    return apiFetch<RecurringRule>(`/recurring-rules/${id}/suspend`, send("POST"));
  },
  resume(id: number): Promise<RecurringRule> {
    return apiFetch<RecurringRule>(`/recurring-rules/${id}/resume`, send("POST"));
  },
  remove(id: number): Promise<null> {
    return apiFetch<null>(`/recurring-rules/${id}`, send("DELETE"));
  },
};

export const plannedTransactionService = {
  list(status?: PlannedStatus): Promise<PlannedTransaction[]> {
    const query = status ? `?status=${status}` : "";
    return apiFetch<PlannedTransaction[]>(`/planned-transactions${query}`, {
      headers: authHeaders(),
    });
  },
  listPendingIncomes(): Promise<PlannedTransaction[]> {
    return apiFetch<PlannedTransaction[]>("/planned-transactions/pending-incomes", {
      headers: authHeaders(),
    });
  },
  create(input: PlannedTransactionInput): Promise<PlannedTransaction> {
    return apiFetch<PlannedTransaction>("/planned-transactions", send("POST", input));
  },
  update(id: number, input: PlannedTransactionInput): Promise<PlannedTransaction> {
    return apiFetch<PlannedTransaction>(`/planned-transactions/${id}`, send("PATCH", input));
  },
  confirm(id: number, confirm: boolean): Promise<PlannedTransaction> {
    return apiFetch<PlannedTransaction>(`/planned-transactions/${id}/confirm`, send("POST", { confirm }));
  },
  postpone(id: number, newDate: string): Promise<PlannedTransaction> {
    return apiFetch<PlannedTransaction>(
      `/planned-transactions/${id}/postpone`,
      send("POST", { new_date: newDate }),
    );
  },
  cancel(id: number): Promise<PlannedTransaction> {
    return apiFetch<PlannedTransaction>(`/planned-transactions/${id}/cancel`, send("POST"));
  },
  remove(id: number): Promise<null> {
    return apiFetch<null>(`/planned-transactions/${id}`, send("DELETE"));
  },
};

export const alertService = {
  list(): Promise<Alert[]> {
    return apiFetch<Alert[]>("/alerts", { headers: authHeaders() });
  },
  markRead(id: number): Promise<Alert> {
    return apiFetch<Alert>(`/alerts/${id}/read`, send("POST"));
  },
};
