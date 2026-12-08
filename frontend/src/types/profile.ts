/** Types of the financial profile (SS1), as returned by `/profile`. Amounts are decimal strings. */

import type { User } from "@/types/auth";

export type HorizonDays = 30 | 60 | 90;

export interface FinancialProfile {
  safety_buffer: string;
  horizon_days: HorizonDays;
  estimated_variable_expenses: string | null;
  ai_consent: boolean;
  updated_at: string;
}

export interface Profile {
  user: User;
  financial_profile: FinancialProfile;
  /** False until the first balance is entered (RF_AUT_5). */
  setup_completed: boolean;
}

/** RF_AUT_5: the balance may be negative (overdraft); the estimate is optional. */
export interface InitialSetupInput {
  current_balance: string;
  safety_buffer: string;
  estimated_variable_expenses: string | null;
}

/** Only the fields sent are changed; `estimated_variable_expenses: null` removes the estimate. */
export interface ProfileUpdateInput {
  safety_buffer?: string;
  estimated_variable_expenses?: string | null;
  horizon_days?: HorizonDays;
  ai_consent?: boolean;
  /** RF_CF_3: true after the user confirmed a Safety Buffer that brings STS to zero. */
  confirm_zero_sts?: boolean;
}
