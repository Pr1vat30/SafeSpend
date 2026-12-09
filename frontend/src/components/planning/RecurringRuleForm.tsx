"use client";

import { useState, type FormEvent } from "react";

import type {
  Category,
  Frequency,
  MovementType,
  RecurringRule,
  RecurringRuleInput,
} from "@/services/planning-service";

import { categoryFitsType, parseAmount, todayIso, TYPE_LABELS } from "./format";
import { FREQUENCY_LABELS } from "./labels";
import { Field, Modal } from "./dialog";
import forms from "./forms.module.css";
import styles from "./planning.module.css";

type FieldName = "name" | "amount" | "category" | "firstDate" | "endDate";
type FieldErrors = Partial<Record<FieldName, string>>;

interface RecurringRuleFormProps {
  categories: Category[];
  /** Rule being edited; null creates a new one. */
  rule: RecurringRule | null;
  /** Values typed before the preview, restored when the user goes back to change them. */
  draft: RecurringRuleInput | null;
  busy: boolean;
  serverError: string | null;
  onSubmit: (input: RecurringRuleInput) => void;
  onCancel: () => void;
}

/** Form of UC_RF_CF_2 (steps 2-4): validation errors are shown next to each field. */
export function RecurringRuleForm({ categories, rule, draft, busy, serverError, onSubmit, onCancel }: RecurringRuleFormProps) {
  const [today] = useState(todayIso);
  const [name, setName] = useState(draft?.name ?? rule?.name ?? "");
  const [type, setType] = useState<MovementType>(draft?.type ?? (rule?.type === "income" ? "income" : "expense"));
  const [amount, setAmount] = useState(draft?.amount ?? rule?.amount ?? "");
  const [categoryId, setCategoryId] = useState<number | "">(draft?.id_category ?? rule?.id_category ?? "");
  const [frequency, setFrequency] = useState<Frequency>(draft?.frequency ?? rule?.frequency ?? "monthly");
  const [firstDate, setFirstDate] = useState(draft?.first_occurrence_date ?? rule?.first_occurrence_date ?? today);
  const [endDate, setEndDate] = useState(draft?.end_date ?? rule?.end_date ?? "");
  const [errors, setErrors] = useState<FieldErrors>({});

  const available = categories.filter((c) => categoryFitsType(c.type, type));

  function changeType(next: MovementType) {
    setType(next);
    const current = categories.find((c) => c.id_category === categoryId);
    if (current && !categoryFitsType(current.type, next)) setCategoryId("");
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const found: FieldErrors = {};
    const parsed = parseAmount(amount);
    if (name.trim() === "") found.name = "Il nome è obbligatorio";
    if (parsed === null) found.amount = "Inserisci un importo maggiore di zero, con al massimo due decimali";
    if (categoryId === "") found.category = "Seleziona una categoria";
    if (!firstDate) found.firstDate = "La data della prima occorrenza è obbligatoria";
    else if (!rule && firstDate < today) found.firstDate = "La prima occorrenza non può essere nel passato";
    if (endDate && firstDate && endDate <= firstDate) {
      found.endDate = "La data di fine deve essere successiva alla prima occorrenza";
    }
    setErrors(found);
    if (Object.keys(found).length > 0 || parsed === null || categoryId === "") return;
    onSubmit({
      name: name.trim(),
      type,
      amount: parsed,
      id_category: categoryId,
      frequency,
      first_occurrence_date: firstDate,
      end_date: endDate === "" ? null : endDate,
    });
  }

  return (
    <Modal title={rule ? "Modifica voce ricorrente" : "Nuova voce ricorrente"} onClose={onCancel}>
      <form onSubmit={handleSubmit} noValidate>
        <div className={forms.fields}>
          <Field label="Nome" error={errors.name} full>
            <input type="text" value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="Tipo">
            <select value={type} onChange={(e) => changeType(e.target.value as MovementType)}>
              <option value="expense">{TYPE_LABELS.expense}</option>
              <option value="income">{TYPE_LABELS.income}</option>
            </select>
          </Field>
          <Field label="Importo (€)" error={errors.amount}>
            <input
              type="text"
              inputMode="decimal"
              value={amount}
              placeholder="0,00"
              onChange={(e) => setAmount(e.target.value)}
            />
          </Field>
          <Field label="Categoria" error={errors.category}>
            <select
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value === "" ? "" : Number(e.target.value))}
            >
              <option value="">Seleziona…</option>
              {available.map((category) => (
                <option key={category.id_category} value={category.id_category}>
                  {category.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Frequenza">
            <select value={frequency} onChange={(e) => setFrequency(e.target.value as Frequency)}>
              {(Object.keys(FREQUENCY_LABELS) as Frequency[]).map((value) => (
                <option key={value} value={value}>
                  {FREQUENCY_LABELS[value]}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Prima occorrenza" error={errors.firstDate}>
            <input type="date" value={firstDate} onChange={(e) => setFirstDate(e.target.value)} />
          </Field>
          <Field label="Data di fine (facoltativa)" error={errors.endDate}>
            <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </Field>
        </div>
        {serverError && (
          <p className={styles.errorBox} role="alert">
            {serverError}
          </p>
        )}
        <div className={forms.dialogActions} style={{ marginTop: 16 }}>
          <button type="button" className={`${styles.btn} ${styles.btnSecondary}`} onClick={onCancel} disabled={busy}>
            Annulla
          </button>
          <button type="submit" className={styles.btn} disabled={busy}>
            {busy ? "Calcolo in corso…" : "Continua"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
