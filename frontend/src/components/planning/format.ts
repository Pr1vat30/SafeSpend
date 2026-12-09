/** Formatting and validation helpers of the planning module (recurring rules, planned items, alerts). */

import { ApiError } from "@/lib/api-client";
import type { CategoryType, MovementType } from "@/services/planning-service";

const euro = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" });

export function formatEuro(amount: string | number): string {
  return euro.format(Number(amount));
}

/** yyyy-mm-dd → dd/mm/yyyy. */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split("-");
  return `${day}/${month}/${year}`;
}

/** yyyy-mm-dd → dd/mm (used in the alert texts of the RAD, e.g. "il 15/12"). */
export function formatDayMonth(isoDate: string): string {
  const [, month, day] = isoDate.split("-");
  return `${day}/${month}`;
}

/** Today's date as yyyy-mm-dd in the user's time zone. */
export function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

/** Accepts "12", "12.5", "12,50": at most two decimals, strictly greater than zero. */
export function parseAmount(raw: string): string | null {
  const value = raw.trim().replace(",", ".");
  if (!/^\d{1,10}(\.\d{1,2})?$/.test(value)) return null;
  return Number(value) > 0 ? value : null;
}

export function categoryFitsType(categoryType: CategoryType, type: MovementType): boolean {
  return categoryType === type || categoryType === "both";
}

export const TYPE_LABELS: Record<MovementType, string> = {
  income: "Entrata",
  expense: "Uscita",
};

/**
 * Message for the user. Errors the backend explains (validation, conflicts, 4xx) are shown as they
 * are; everything else (network, 5xx) becomes the generic text of UC_RF_CF_2 step 7.a2.
 */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status < 500) return error.message;
  return "Impossibile salvare, riprova più tardi";
}

/** Same as `errorMessage`, but for reads, where nothing is being saved. */
export function loadErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status < 500) return error.message;
  return "Impossibile caricare i dati, riprova più tardi";
}
