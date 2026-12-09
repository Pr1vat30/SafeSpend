/**
 * Client-side checks of the forms, the same rules as the backend, so errors are shown next to
 * the field while typing (RNF_USA_4). The backend validates again.
 */

import { parseMoney } from "@/components/ui/money";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const LETTER = /\p{L}/u;
const DIGIT = /\d/;

export const MESSAGES = {
  required: "Campo obbligatorio",
  email: "Inserisci un indirizzo email valido",
  password: "Almeno 8 caratteri, con almeno una lettera e una cifra",
  passwordMismatch: "Le due password non coincidono",
  privacy: "È necessario accettare l'informativa sulla privacy",
  disclaimer: "È necessario accettare l'avviso di non consulenza finanziaria",
  adult: "SafeSpend è riservato agli utenti maggiorenni",
} as const;

export function requiredError(value: string): string | null {
  return value.trim() ? null : MESSAGES.required;
}

export function emailError(value: string): string | null {
  if (!value.trim()) return MESSAGES.required;
  return EMAIL.test(value.trim()) ? null : MESSAGES.email;
}

export function passwordError(value: string): string | null {
  if (!value) return MESSAGES.required;
  return value.length >= 8 && LETTER.test(value) && DIGIT.test(value) ? null : MESSAGES.password;
}

// ---- Amounts and dates (RF_AUT_5, RF_CF_3, RF_PRE_2) ------------------------------------------

export const AMOUNT_MESSAGES = {
  invalid: "Inserisci un importo valido, con al massimo due decimali",
  notNegative: "L'importo deve essere maggiore o uguale a zero",
  // UC_RF_PRE_2, 4.a2 and 4.b2: the texts of the RAD
  positive: "Inserire un importo maggiore di zero",
  dateRange: "La data deve essere compresa tra oggi e la fine dell'orizzonte",
} as const;

interface AmountRules {
  /** Empty is allowed (optional field). */
  optional?: boolean;
  /** Negative values allowed (the current balance may be in overdraft). */
  signed?: boolean;
  /** Strictly greater than zero (the simulated expense). */
  positive?: boolean;
}

/** Error of an amount typed as "1.234,56", or null when it is valid for the given rules. */
export function amountError(raw: string, rules: AmountRules = {}): string | null {
  const value = raw.trim();
  if (!value) return rules.optional ? null : MESSAGES.required;
  if (!rules.signed && value.startsWith("-")) {
    return rules.positive ? AMOUNT_MESSAGES.positive : AMOUNT_MESSAGES.notNegative;
  }
  const parsed = parseMoney(value, { signed: rules.signed });
  if (parsed === null) return rules.positive ? AMOUNT_MESSAGES.positive : AMOUNT_MESSAGES.invalid;
  if (rules.positive && Number(parsed) <= 0) return AMOUNT_MESSAGES.positive;
  return null;
}

/** Date (yyyy-mm-dd) between `from` and `to`, both included. */
export function dateRangeError(value: string, from: string, to: string): string | null {
  if (!value) return MESSAGES.required;
  return value < from || value > to ? AMOUNT_MESSAGES.dateRange : null;
}
