import { apiFetch } from "@/lib/api-client";

export type RiskLevel = "Sostenibile" | "Attenzione" | "Critico";
export interface DailyBalanceRead {
  date: string;
  balance: string;
}
export interface ProjectionRead {
  daily_balances: DailyBalanceRead[];
  minimum_balance: string;
  critical_date: string;
  safe_to_spend: string;
  daily_safe_to_spend: string;
  risk_level: RiskLevel;
  variable_expense_estimate_missing: boolean;
}
export interface UpcomingExpenseRead {
  date: string;
  name: string;
  amount: string;
  source: "recurring" | "planned";
  source_id: number;
}
export interface DashboardAlertRead {
  id_alert: number;
  type: "risk_level" | "impending_expense" | "sts_drop";
  message: string;
  trigger_date: string;
  status: "active" | "read";
}
export interface DashboardRead {
  reconciled_balance: string;
  reconciliation_date: string;
  days_since_reconciliation: number;
  reconciliation_reminder: boolean;
  safety_buffer: string;
  projection: ProjectionRead;
  sts_from_planned_income: string;
  upcoming_expenses: UpcomingExpenseRead[];
  alerts: DashboardAlertRead[];
  pending_incomes: number;
}
export interface PendingIncome {
  id_planned_transaction: number;
  name: string;
  amount: string;
  planned_date: string;
}
export const dashboardService = {
  getPendingIncomes(signal: AbortSignal) {
    return apiFetch<PendingIncome[]>("/planned-transactions/pending-incomes", { signal, cache: "no-store" });
  },
  getDashboard(signal?: AbortSignal) {
    return apiFetch<DashboardRead>("/dashboard", { signal, cache: "no-store" });
  },
};
