/** Labels shown to the user for the values of the planning module. */

import type { Alert, Frequency, PlannedStatus, RuleStatus } from "@/services/planning-service";

export const FREQUENCY_LABELS: Record<Frequency, string> = {
  weekly: "Settimanale",
  monthly: "Mensile",
  yearly: "Annuale",
};

export const RULE_STATUS_LABELS: Record<RuleStatus, string> = {
  active: "Attiva",
  suspended: "Sospesa",
  terminated: "Terminata",
};

export const PLANNED_STATUS_LABELS: Record<PlannedStatus, string> = {
  planned: "Prevista",
  pending_confirmation: "Da confermare",
  recorded: "Registrata",
  cancelled: "Annullata",
};

export const ALERT_TITLES: Record<Alert["type"], string> = {
  risk_level: "Livello di rischio",
  impending_expense: "Uscita in scadenza",
  sts_drop: "Calo del Safe-to-Spend",
};

/** Risk level labels come from the backend in Italian (Sostenibile, Attenzione, Critico). */
export type RiskTone = "ok" | "warn" | "critical";

export function riskTone(level: string): RiskTone {
  if (level === "Critico") return "critical";
  if (level === "Attenzione") return "warn";
  return "ok";
}
