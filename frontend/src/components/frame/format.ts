/** Formatting helpers of the calendar and the assistant. */

import { ApiError } from "@/lib/api-client";

const euro = new Intl.NumberFormat("it-IT", {
  style: "currency",
  currency: "EUR",
  useGrouping: "always",
});

const MONTHS = [
  "Gennaio",
  "Febbraio",
  "Marzo",
  "Aprile",
  "Maggio",
  "Giugno",
  "Luglio",
  "Agosto",
  "Settembre",
  "Ottobre",
  "Novembre",
  "Dicembre",
];

const WEEKDAYS = ["Domenica", "Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato"];

export function formatEuro(amount: string | number): string {
  return euro.format(Number(amount));
}

/** yyyy-mm-dd → dd/mm/yyyy. */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split("-");
  return `${day}/${month}/${year}`;
}

/** yyyy-mm-dd → "Lunedì 16 Novembre 2026". */
export function formatLongDate(isoDate: string): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  const weekday = WEEKDAYS[new Date(year, month - 1, day).getDay()];
  return `${weekday} ${day} ${MONTHS[month - 1]} ${year}`;
}

/** yyyy-mm → "Novembre 2026". */
export function formatMonth(month: string): string {
  const [year, number] = month.split("-").map(Number);
  return `${MONTHS[number - 1]} ${year}`;
}

/** Today's date as yyyy-mm-dd in the user's time zone. */
export function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

/** yyyy-mm shifted by `delta` months. */
export function shiftMonth(month: string, delta: number): string {
  const [year, number] = month.split("-").map(Number);
  const index = year * 12 + (number - 1) + delta;
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, "0")}`;
}

/**
 * Message for the user when a read fails. Errors the backend explains (4xx) are shown as they
 * are; everything else (network, 5xx) becomes a generic text.
 */
export function loadErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status < 500) return error.message;
  return "Impossibile caricare i dati, riprova più tardi";
}
