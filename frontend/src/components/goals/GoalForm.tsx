"use client";
import { useState, type FormEvent } from "react";

import { parseAmount, todayIso } from "@/components/transactions/format";
import { Icon } from "@/components/ui/Icon";
import { formatMoney } from "@/components/ui/money";
import ui from "@/components/ui/ui.module.css";
import type { Goal, GoalFrequency, GoalInput } from "@/services/goal-service";

import styles from "./goals.module.css";
import { dailyImpact, FREQUENCY_LABELS, FREQUENCY_UNIT } from "./helpers";

const NAME_MAX = 100;

interface GoalFormProps {
  /** When set, the form edits this goal; otherwise it creates a new one. */
  goal?: Goal | null;
  submitting: boolean;
  serverError: string | null;
  onSubmit: (input: GoalInput) => void;
  onCancelEdit?: () => void;
}

function tomorrowIso(today: string): string {
  const date = new Date(`${today}T12:00:00`);
  date.setDate(date.getDate() + 1);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export function GoalForm({
  goal = null,
  submitting,
  serverError,
  onSubmit,
  onCancelEdit,
}: GoalFormProps) {
  const [today] = useState(todayIso);
  const [name, setName] = useState(goal?.name ?? "");
  const [target, setTarget] = useState(goal?.target_amount ?? "");
  const [deadline, setDeadline] = useState(goal?.deadline ?? "");
  const [frequency, setFrequency] = useState<GoalFrequency>(
    goal?.installment_frequency ?? "monthly",
  );
  const [installment, setInstallment] = useState(
    goal?.installment_amount ?? "",
  );
  const [error, setError] = useState<string | null>(null);

  const parsedInstallment = parseAmount(installment);
  const impact = parsedInstallment
    ? dailyImpact(Number(parsedInstallment), frequency)
    : null;

  function reset() {
    setName(goal?.name ?? "");
    setTarget(goal?.target_amount ?? "");
    setDeadline(goal?.deadline ?? "");
    setFrequency(goal?.installment_frequency ?? "monthly");
    setInstallment(goal?.installment_amount ?? "");
    setError(null);
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = name.trim();
    const parsedTarget = parseAmount(target);
    if (!trimmed) {
      setError("Il nome dell'obiettivo non può essere vuoto");
      return;
    }
    if (parsedTarget === null) {
      setError(
        "Inserisci un importo da raggiungere maggiore di zero, con al massimo due decimali",
      );
      return;
    }
    if (!deadline || deadline <= today) {
      setError("La scadenza dell'obiettivo deve essere successiva a oggi");
      return;
    }
    if (parsedInstallment === null) {
      setError(
        "Inserisci un accantonamento maggiore di zero, con al massimo due decimali",
      );
      return;
    }
    if (Number(parsedInstallment) > Number(parsedTarget)) {
      setError("L'accantonamento non può superare l'importo da raggiungere");
      return;
    }
    setError(null);
    onSubmit({
      name: trimmed,
      target_amount: parsedTarget,
      installment_frequency: frequency,
      installment_amount: parsedInstallment,
      deadline,
    });
  }

  const shownError = error ?? serverError;

  return (
    <form
      className={`${ui.card} ${styles.form}`}
      onSubmit={handleSubmit}
      noValidate
    >
      <div className={styles.formHead}>
        <span className={styles.formIcon} aria-hidden="true">
          <Icon name={goal ? "target" : "plus"} size={18} />
        </span>
        <div>
          <h2>
            {goal ? "Modifica obiettivo" : "Nuovo Obiettivo di Risparmio"}
          </h2>
          <p>Allocazione vincolata su base ricorrente</p>
        </div>
      </div>

      <label className={ui.field}>
        <span className={styles.labelRow}>
          <span className={ui.label}>Titolo traguardo</span>
          <span className={styles.counter}>Max {NAME_MAX} caratteri</span>
        </span>
        <input
          className={ui.input}
          type="text"
          maxLength={NAME_MAX}
          placeholder="Es. Fondo emergenza 6 mesi"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </label>

      <div className={styles.row}>
        <label className={ui.field}>
          <span className={ui.label}>Importo target</span>
          <span className={styles.affix}>
            <span aria-hidden="true">€</span>
            <input
              className={ui.input}
              type="text"
              inputMode="decimal"
              placeholder="0,00"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            />
          </span>
        </label>
        <label className={ui.field}>
          <span className={ui.label}>Data desiderata</span>
          <input
            className={ui.input}
            type="date"
            min={tomorrowIso(today)}
            value={deadline}
            onChange={(e) => setDeadline(e.target.value)}
          />
        </label>
      </div>

      <fieldset className={styles.fieldset}>
        <legend className={ui.label}>Frequenza accantonamento</legend>
        <div className={ui.segmented}>
          {(Object.keys(FREQUENCY_LABELS) as GoalFrequency[]).map((value) => (
            <label key={value} className={ui.segment}>
              <input
                type="radio"
                name="frequency"
                value={value}
                checked={frequency === value}
                onChange={() => setFrequency(value)}
              />
              <span>{FREQUENCY_LABELS[value]}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <label className={ui.field}>
        <span className={styles.labelRow}>
          <span className={ui.label}>Quota singola</span>
          <span className={styles.impact} aria-live="polite">
            {impact !== null &&
              `Impatto Safe-to-Spend: −${formatMoney(impact)}/giorno`}
          </span>
        </span>
        <span className={styles.affix}>
          <span aria-hidden="true">€</span>
          <input
            className={ui.input}
            type="text"
            inputMode="decimal"
            placeholder="0,00"
            value={installment}
            onChange={(e) => setInstallment(e.target.value)}
          />
          <span className={styles.suffix}>/ {FREQUENCY_UNIT[frequency]}</span>
        </span>
      </label>

      <div className={styles.protect}>
        <Icon name="lock" size={16} />
        <div>
          <p className={styles.protectTitle}>Protezione Safe-to-Spend</p>
          <p className={styles.protectText}>
            Sempre attiva: la quota viene esclusa dal budget giornaliero
            spendibile, nel rispetto del Safety Buffer.
          </p>
        </div>
        <span className={styles.switch} role="img" aria-label="Attiva">
          <span />
        </span>
      </div>

      {shownError && (
        <p className={ui.errorBox} role="alert">
          {shownError}
        </p>
      )}

      <div className={styles.formActions}>
        <button
          type="submit"
          className={`${ui.button} ${ui.primary}`}
          disabled={submitting}
        >
          <Icon name="flag" size={16} />
          {submitting
            ? "Salvataggio…"
            : goal
              ? "Salva modifiche"
              : "Crea Obiettivo"}
        </button>
        <button
          type="button"
          className={`${ui.button} ${ui.secondary}`}
          onClick={goal && onCancelEdit ? onCancelEdit : reset}
          disabled={submitting}
        >
          {goal ? "Annulla" : "Reset"}
        </button>
      </div>
    </form>
  );
}
