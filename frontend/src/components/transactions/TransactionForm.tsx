"use client";

import { useState, type FormEvent } from "react";

import type {
  Category,
  OcrField,
  ReceiptData,
  Transaction,
  TransactionInput,
  TransactionType,
} from "@/services/transaction-service";

import { categoryFitsType, parseAmount, todayIso, TYPE_LABELS } from "./format";
import styles from "./transactions.module.css";

interface TransactionFormProps {
  categories: Category[];
  /** When set, the form edits this transaction; otherwise it creates a new one. */
  transaction?: Transaction | null;
  /** Optional OCR draft used to prefill a new transaction (`origin: "ocr"`). */
  ocrDraft?: ReceiptData | null;
  submitting: boolean;
  serverError: string | null;
  onSubmit: (input: TransactionInput) => void;
  onCancel: () => void;
}

const OCR_FIELD_LABELS: Record<OcrField, string> = {
  amount: "Importo",
  transaction_date: "Data",
  description: "Descrizione",
};

function resolveOcrCategoryId(categories: Category[], suggestedName: string): number | "" {
  const expenseCategories = categories.filter((c) => categoryFitsType(c.type, "expense"));
  const target = suggestedName.trim().toLowerCase();
  const matched = expenseCategories.find((c) => c.name.trim().toLowerCase() === target);
  if (matched) return matched.id_category;
  const fallback = expenseCategories.find((c) => c.name.trim().toLowerCase() === "altro");
  return fallback ? fallback.id_category : "";
}

export function TransactionForm({
  categories,
  transaction = null,
  ocrDraft = null,
  submitting,
  serverError,
  onSubmit,
  onCancel,
}: TransactionFormProps) {
  const isOcrDraft = !transaction && Boolean(ocrDraft);
  const fieldsToCheck = new Set<OcrField>(isOcrDraft && ocrDraft ? ocrDraft.fields_to_check : []);

  const [today] = useState(todayIso);
  const [type, setType] = useState<TransactionType>(
    transaction ? (transaction.type === "income" ? "income" : "expense") : "expense",
  );
  const [amount, setAmount] = useState(transaction?.amount ?? ocrDraft?.amount ?? "");
  const [date, setDate] = useState(
    transaction?.transaction_date ?? ocrDraft?.transaction_date ?? today,
  );
  const [categoryId, setCategoryId] = useState<number | "">(
    transaction?.id_category ??
      (ocrDraft ? resolveOcrCategoryId(categories, ocrDraft.suggested_category_name) : ""),
  );
  const [description, setDescription] = useState(
    transaction?.description ?? ocrDraft?.description ?? "",
  );
  const [error, setError] = useState<string | null>(null);

  const available = categories.filter((c) => categoryFitsType(c.type, type));

  function changeType(next: TransactionType) {
    setType(next);
    const current = categories.find((c) => c.id_category === categoryId);
    if (current && !categoryFitsType(current.type, next)) setCategoryId("");
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const parsed = parseAmount(amount);
    if (parsed === null) {
      setError("Inserisci un importo maggiore di zero, con al massimo due decimali");
      return;
    }
    if (!date) {
      setError("La data è obbligatoria");
      return;
    }
    if (date > todayIso()) {
      setError("La data non può essere futura");
      return;
    }
    if (categoryId === "") {
      setError("Seleziona una categoria");
      return;
    }
    if (description.length > 140) {
      setError("La descrizione può contenere al massimo 140 caratteri");
      return;
    }
    setError(null);
    onSubmit({
      type,
      amount: parsed,
      transaction_date: date,
      id_category: categoryId,
      description: description.trim() === "" ? null : description.trim(),
      origin: isOcrDraft ? "ocr" : "manual",
    });
  }

  return (
    <form className={styles.panel} onSubmit={handleSubmit} noValidate>
      <h2>
        {transaction
          ? "Modifica transazione"
          : isOcrDraft
            ? "Verifica bozza da scontrino (OCR)"
            : "Nuova transazione"}
      </h2>
      {isOcrDraft && ocrDraft && (
        <div className={styles.notice} role="status">
          <p>
            Dati estratti dallo scontrino (confidenza media:{" "}
            <strong>{ocrDraft.confidence.toFixed(1)}%</strong>, categoria suggerita:{" "}
            <strong>{ocrDraft.suggested_category_name}</strong>). La transazione verrà salvata
            solo alla conferma.
          </p>
          {ocrDraft.fields_to_check.length > 0 && (
            <p>
              Controlla o completa manualmente:{" "}
              <strong>{ocrDraft.fields_to_check.map((f) => OCR_FIELD_LABELS[f]).join(", ")}</strong>.
            </p>
          )}
        </div>
      )}
      <div className={styles.fields}>
        <label className={styles.field}>
          Tipologia
          <select value={type} onChange={(e) => changeType(e.target.value as TransactionType)}>
            <option value="expense">{TYPE_LABELS.expense}</option>
            <option value="income">{TYPE_LABELS.income}</option>
          </select>
        </label>
        <label
          className={`${styles.field} ${fieldsToCheck.has("amount") ? styles.fieldCheck : ""}`}
        >
          Importo (€)
          <input
            type="text"
            inputMode="decimal"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="0,00"
          />
          {fieldsToCheck.has("amount") && (
            <span className={styles.hint}>Controlla o inserisci l&apos;importo</span>
          )}
        </label>
        <label
          className={`${styles.field} ${fieldsToCheck.has("transaction_date") ? styles.fieldCheck : ""}`}
        >
          Data
          <input type="date" value={date} max={today} onChange={(e) => setDate(e.target.value)} />
          {fieldsToCheck.has("transaction_date") && (
            <span className={styles.hint}>Controlla o inserisci la data</span>
          )}
        </label>
        <label className={styles.field}>
          Categoria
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
        </label>
        <label
          className={`${styles.field} ${fieldsToCheck.has("description") ? styles.fieldCheck : ""}`}
        >
          Descrizione (facoltativa)
          <input
            type="text"
            value={description}
            maxLength={140}
            onChange={(e) => setDescription(e.target.value)}
          />
          {fieldsToCheck.has("description") && (
            <span className={styles.hint}>Controlla l&apos;esercente</span>
          )}
        </label>
      </div>
      {(error ?? serverError) && <p className={styles.error}>{error ?? serverError}</p>}
      <div className={styles.actions}>
        <button type="submit" className={styles.button} disabled={submitting}>
          {transaction ? "Salva modifiche" : "Aggiungi"}
        </button>
        <button
          type="button"
          className={`${styles.button} ${styles.secondary}`}
          onClick={onCancel}
          disabled={submitting}
        >
          Annulla
        </button>
      </div>
    </form>
  );
}
