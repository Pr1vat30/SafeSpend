"use client";

import { useState, type FormEvent } from "react";

import type {
  Category,
  MovementType,
  PlannedTransaction,
  PlannedTransactionInput,
} from "@/services/planning-service";

import { categoryFitsType, parseAmount, todayIso, TYPE_LABELS } from "./format";
import { Field, Modal } from "./dialog";
import forms from "./forms.module.css";
import styles from "./planning.module.css";

type FieldName = "name" | "amount" | "category" | "date" | "description";
type FieldErrors = Partial<Record<FieldName, string>>;

interface PlannedTransactionFormProps {
  categories: Category[];
  /** When set, the form edits this planned transaction; otherwise it creates a new one. */
  planned?: PlannedTransaction | null;
  busy: boolean;
  serverError: string | null;
  onSubmit: (input: PlannedTransactionInput) => void;
  onCancel: () => void;
}

export function PlannedTransactionForm({
  categories,
  planned = null,
  busy,
  serverError,
  onSubmit,
  onCancel,
}: PlannedTransactionFormProps) {
  const [today] = useState(todayIso);
  const [name, setName] = useState(planned?.name ?? "");
  const [type, setType] = useState<MovementType>(planned?.type === "income" ? "income" : "expense");
  const [amount, setAmount] = useState(planned?.amount ?? "");
  const [categoryId, setCategoryId] = useState<number | "">(planned?.id_category ?? "");
  const [date, setDate] = useState(planned?.planned_date ?? today);
  const [description, setDescription] = useState(planned?.description ?? "");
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
    if (!date) found.date = "La data è obbligatoria";
    else if (date < today) found.date = "La data non può essere nel passato";
    if (description.length > 140) found.description = "Al massimo 140 caratteri";
    setErrors(found);
    if (Object.keys(found).length > 0 || parsed === null || categoryId === "") return;
    onSubmit({
      name: name.trim(),
      type,
      amount: parsed,
      id_category: categoryId,
      planned_date: date,
      description: description.trim() === "" ? null : description.trim(),
    });
  }

  return (
    <Modal title={planned ? "Modifica movimento pianificato" : "Nuovo movimento pianificato"} onClose={onCancel}>
      <form onSubmit={handleSubmit} noValidate>
        <div className={forms.fields}>
          <Field label="Nome" error={errors.name} full>
            <input type="text" value={name} maxLength={140} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="Tipo">
            <select value={type} onChange={(e) => changeType(e.target.value as MovementType)}>
              <option value="expense">{TYPE_LABELS.expense}</option>
              <option value="income">{TYPE_LABELS.income}</option>
            </select>
          </Field>
          <Field label="Importo (€)" error={errors.amount}>
            <input type="text" inputMode="decimal" value={amount} placeholder="0,00" onChange={(e) => setAmount(e.target.value)} />
          </Field>
          <Field label="Categoria" error={errors.category}>
            <select value={categoryId} onChange={(e) => setCategoryId(e.target.value === "" ? "" : Number(e.target.value))}>
              <option value="">Seleziona…</option>
              {available.map((category) => (
                <option key={category.id_category} value={category.id_category}>
                  {category.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Data prevista" error={errors.date}>
            <input type="date" value={date} min={today} onChange={(e) => setDate(e.target.value)} />
          </Field>
          <Field label="Descrizione (facoltativa)" error={errors.description} full>
            <input type="text" value={description} maxLength={140} onChange={(e) => setDescription(e.target.value)} />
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
            {planned ? "Salva modifiche" : "Aggiungi"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
