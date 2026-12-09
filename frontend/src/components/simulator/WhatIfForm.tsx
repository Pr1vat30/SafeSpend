"use client";

/**
 * What-if Simulator, input (UC_RF_PRE_2, step 3): amount, date between today and the end of the
 * horizon, category. Errors are shown next to the field with the texts of the RAD (4.a2, 4.b2).
 */

import { useState, type FormEvent, type ReactNode } from "react";

import { parseMoney } from "@/components/ui/money";
import ui from "@/components/ui/ui.module.css";
import { MESSAGES, amountError, dateRangeError } from "@/lib/validation";
import type { SimulationContext, WhatIfInput } from "@/services/simulation-service";
import type { Category } from "@/services/transaction-service";

import styles from "./simulator.module.css";

interface WhatIfFormProps {
  categories: Category[];
  context: SimulationContext;
  submitting: boolean;
  onSubmit: (input: WhatIfInput) => void;
}

type Field = "amount" | "date" | "category";

export function WhatIfForm({ categories, context, submitting, onSubmit }: WhatIfFormProps) {
  const [amount, setAmount] = useState("");
  const [date, setDate] = useState(context.horizon_start);
  const [categoryId, setCategoryId] = useState("");
  const [touched, setTouched] = useState<Partial<Record<Field, boolean>>>({});

  const expenseCategories = categories.filter((c) => c.type === "expense" || c.type === "both");
  const errors: Record<Field, string | null> = {
    amount: amountError(amount, { positive: true }),
    date: dateRangeError(date, context.horizon_start, context.horizon_end),
    category: categoryId ? null : MESSAGES.required,
  };
  const valid = Object.values(errors).every((e) => e === null);
  const shown = (field: Field) => (touched[field] ? errors[field] : null);
  const touch = (field: Field) => () => setTouched((t) => ({ ...t, [field]: true }));

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setTouched({ amount: true, date: true, category: true });
    if (!valid || submitting) return;
    onSubmit({
      amount: parseMoney(amount) as string,
      expense_date: date,
      id_category: Number(categoryId),
    });
  }

  return (
    <form className={`${ui.card} ${styles.form}`} onSubmit={handleSubmit} noValidate>
      <div className={styles.formHead}>
        <h2>Simula una spesa</h2>
        <p className={ui.muted}>
          Scopri come cambierebbe il tuo saldo nei prossimi giorni. La simulazione non salva
          nessun dato.
        </p>
      </div>

      <div className={styles.formGrid}>
        <Field label="Importo (€)" error={shown("amount")} id="whatif-amount">
          <input
            id="whatif-amount"
            className={`${ui.input} ${shown("amount") ? ui.inputInvalid : ""}`}
            type="text"
            inputMode="decimal"
            placeholder="0,00"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            onBlur={touch("amount")}
            aria-invalid={shown("amount") ? true : undefined}
            aria-describedby={shown("amount") ? "whatif-amount-error" : undefined}
          />
        </Field>
        <Field label="Data della spesa" error={shown("date")} id="whatif-date">
          <input
            id="whatif-date"
            className={`${ui.input} ${shown("date") ? ui.inputInvalid : ""}`}
            type="date"
            min={context.horizon_start}
            max={context.horizon_end}
            value={date}
            onChange={(e) => setDate(e.target.value)}
            onBlur={touch("date")}
            aria-invalid={shown("date") ? true : undefined}
            aria-describedby={shown("date") ? "whatif-date-error" : undefined}
          />
        </Field>
        <Field label="Categoria" error={shown("category")} id="whatif-category">
          <select
            id="whatif-category"
            className={`${ui.select} ${shown("category") ? ui.inputInvalid : ""}`}
            value={categoryId}
            onChange={(e) => {
              setCategoryId(e.target.value);
              touch("category")();
            }}
            onBlur={touch("category")}
            aria-invalid={shown("category") ? true : undefined}
            aria-describedby={shown("category") ? "whatif-category-error" : undefined}
          >
            <option value="">Seleziona…</option>
            {expenseCategories.map((category) => (
              <option key={category.id_category} value={category.id_category}>
                {category.name}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <div className={styles.formActions}>
        <button
          type="submit"
          className={`${ui.button} ${ui.primary}`}
          disabled={!valid || submitting}
        >
          {submitting ? "Calcolo in corso…" : "Simula"}
        </button>
        <p className={styles.disclaimer}>{context.disclaimer}</p>
      </div>
    </form>
  );
}

function Field({
  label,
  error,
  id,
  children,
}: {
  label: string;
  error: string | null;
  id: string;
  children: ReactNode;
}) {
  return (
    <div className={ui.field}>
      <label htmlFor={id} className={ui.label}>
        {label}
      </label>
      {children}
      {error && (
        <p id={`${id}-error`} className={ui.error}>
          {error}
        </p>
      )}
    </div>
  );
}
