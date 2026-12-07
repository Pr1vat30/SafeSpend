/**
 * Client-side checks of the authentication forms, the same rules as the backend (RF_AUT_1), so
 * errors are shown next to the field while typing (RNF_USA_4). The backend validates again.
 */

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
