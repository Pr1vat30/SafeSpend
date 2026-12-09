const currency = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" });
export function euros(amount: string | number) {
  return currency.format(Number(amount));
}
export function formatDay(iso: string) {
  const [year, month, day] = iso.split("-");
  return `${day}/${month}/${year}`;
}
