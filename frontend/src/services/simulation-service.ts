/**
 * Simulation service (SS6): context of the simulator, What-if Simulator (`/simulation/what-if`,
 * RF_PRE_2, RF_PRE_4) and Alternative Simulator (`/simulation/alternatives`,
 * `/simulation/alternatives/apply`, RF_PRE_3). Amounts are decimal strings, exactly as the backend
 * sends them. The JWT is added by apiFetch.
 */

import { apiFetch } from "@/lib/api-client";

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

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

/** Hypothetical expense of the What-if Simulator (UC_RF_PRE_2, step 3). */
export interface WhatIfInput {
  amount: string;
  expense_date: string;
  id_category: number;
}

/** UC_RF_PRE_2, step 7: values WITH the expense, the situation before and the two projections. */
export interface WhatIfResult {
  expense: WhatIfInput;
  minimum_balance: string;
  critical_date: string;
  residual_safe_to_spend: string;
  risk_level: RiskLevel;
  safe_to_spend_before: string;
  risk_level_before: RiskLevel;
  projection_with_expense: Projection;
  projection_without_expense: Projection;
  /** 7.a2: highlight "Confronta alternative" when the outcome is Attenzione or Critico. */
  suggest_alternatives: boolean;
  disclaimer: string;
}

/** Hypothetical expense and the parameters of the modes to compare (RF_PRE_3). */
export interface AlternativesInput extends WhatIfInput {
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
    return apiFetch<SimulationContext>("/simulation");
  },

  /** RF_PRE_2: projection with and without the expense, computed in memory (nothing saved). */
  simulateExpense(input: WhatIfInput): Promise<WhatIfResult> {
    return apiFetch<WhatIfResult>("/simulation/what-if", post(input));
  },

  compareAlternatives(input: AlternativesInput): Promise<Alternatives> {
    return apiFetch<Alternatives>("/simulation/alternatives", post(input));
  },

  applyAlternative(input: ApplyOptionInput): Promise<AppliedOption> {
    return apiFetch<AppliedOption>("/simulation/alternatives/apply", post(input));
  },
};