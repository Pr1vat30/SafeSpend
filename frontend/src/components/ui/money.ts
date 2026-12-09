/**
 * Amounts and dates as the RAD asks them (RNF_IN_2): "1.234,56 €" and "gg/mm/aaaa".
 * The backend sends amounts as decimal strings: they are converted only to be shown.
 */

const euro = new Intl.NumberFormat("it-IT", {
  style: "currency",
  currency: "EUR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/** Whole numbers with the thousands separator, for the chart axes: 1.200 */
export const integer = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 0 });

/** "1234.5" -> "1.234,50 €" */
export function formatMoney(amount: string | number): string {
  return euro.format(Number(amount));
}

/** "2026-12-08" -> "08/12/2026" */
export function formatDay(iso: string): string {
  const [year, month, day] = iso.split("-");
  return `${day}/${month}/${year}`;
}

/**
 * Amount typed by the user ("1.234,56", "1234,5", "-20") -> "1234.56", or null if it is not a
 * number with at most two decimals. The sign is accepted only when `signed` is true.
 */
export function parseMoney(raw: string, { signed = false } = {}): string | null {
  let value = raw.trim().replace(/\s|€/g, "");
  if (value.includes(",")) value = value.replace(/\./g, "").replace(",", ".");
  const pattern = signed ? /^-?\d{1,10}(\.\d{1,2})?$/ : /^\d{1,10}(\.\d{1,2})?$/;
  return pattern.test(value) ? value : null;
}

/** "1234.5" -> "1234,50": the value to put back in an input field. */
export function toInput(amount: string | number | null | undefined): string {
  if (amount === null || amount === undefined || amount === "") return "";
  return Number(amount).toFixed(2).replace(".", ",");
}
