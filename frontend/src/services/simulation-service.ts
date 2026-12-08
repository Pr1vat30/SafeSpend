/**
+ * Simulation service (SS6): context of the simulator and Alternative Simulator
+ * (`/simulation`, `/simulation/alternatives`, `/simulation/alternatives/apply`).
+ * Amounts are decimal strings, exactly as the backend sends them.
 */

import { apiFetch } from "@/lib/api-client";

import { authed, jsonRequest } from "./http";

export type RiskLevel = "Sostenibile" | "Attenzione" | "Critico";
export type PaymentMode = "immediate" | "postponed" | "installments";

export interface SimulationContext {
  reconciled_balance: string;
  reconciliation_date: string;
  safety_buffer: string;
  safe_to_spend: string;
  risk_level: RiskLevel;
  horizon_start: string;
  horizon_end: string;
  disclaimer: string;
}

export interface DailyBalance {
  date: string;
  balance: string;
}

export interface Projection {
  daily_balances: DailyBalance[];
  minimum_balance: string;
  critical_date: string;
  safe_to_spend: string;
  daily_safe_to_spend: string;
  risk_level: RiskLevel;
  variable_expense_estimate_missing: boolean;
}

/** Hypothetical expense and the parameters of the modes to compare (RF_PRE_3). */
export interface AlternativesInput {
  amount: string;
  expense_date: string;
  id_category: number;
  postponed_date: string | null;
  postpone_to_next_income: boolean;
  installments: number | null;
  taeg: string | null;
}

export interface PaymentOption {
  mode: PaymentMode;
  payment_date: string;
  installments: number | null;
  installment_amount: string | null;
  taeg: string | null;
  total_cost: string;
  minimum_balance: string;
  critical_date: string;
  risk_level: RiskLevel;
  active_installments_in_month: string;
  projection: Projection;
}

export interface Alternatives {
  expense: AlternativesInput;
  options: PaymentOption[];
  best_mode: PaymentMode;
  disclaimer: string;
}

export interface ApplyOptionInput extends AlternativesInput {
  mode: PaymentMode;
  name: string;
}

export interface AppliedOption {
  mode: PaymentMode;
  id_planned_transaction: number | null;
  id_recurring_rule: number | null;
  payment_date: string;
  amount: string;
}

export const simulationService = {
  getContext(): Promise<SimulationContext> {
    return apiFetch<SimulationContext>("/simulation", authed());
  },

  compareAlternatives(input: AlternativesInput): Promise<Alternatives> {
    return apiFetch<Alternatives>("/simulation/alternatives", jsonRequest("POST", input));
  },

  applyAlternative(input: ApplyOptionInput): Promise<AppliedOption> {
    return apiFetch<AppliedOption>("/simulation/alternatives/apply", jsonRequest("POST", input));
  },
};