"use client";

import { useId, useState, type FormEvent } from "react";

import type {
  Category,
  OcrField,
  ReceiptData,
  Transaction,
  TransactionInput,
  TransactionType,
} from "@/services/transaction-service";

import {
  categoryFitsType,
  formatDecimal,
  parseAmount,
  toAmountInput,
  todayIso,
  TYPE_LABELS,
} from "./format";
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

function describedBy(...ids: (string | false | null | undefined)[]): string | undefined {
  const value = ids.filter(Boolean).join(" ");
  return value === "" ? undefined : value;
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
  const baseId = useId();
  const isOcrDraft = !transaction && Boolean(ocrDraft);
  const fieldsToCheck = new Set<OcrField>(isOcrDraft && ocrDraft ? ocrDraft.fields_to_check : []);

  const [today] = useState(todayIso);
  const [type, setType] = useState<TransactionType>(
    transaction ? (transaction.type === "income" ? "income" : "expense") : "expense",
  );
  const [amount, setAmount] = useState(
    toAmountInput(transaction?.amount ?? ocrDraft?.amount ?? ""),
  );
  const [date, setDate] = useState(
    transaction
      ? transaction.transaction_date
      : ocrDraft
        ? (ocrDraft.transaction_date ?? "")
        : today,
  );
  const [categoryId, setCategoryId] = useState<number | "">(
    transaction?.id_category ??
      (ocrDraft ? resolveOcrCategoryId(categories, ocrDraft.suggested_category_name) : ""),
  );
  const [description, setDescription] = useState(
    transaction?.description ?? ocrDraft?.description ?? "",
  );
  const [touched, setTouched] = useState({
    amount: false,
    date: false,
    category: false,
    description: false,
  });
  const [submitted, setSubmitted] = useState(false);

  const available = categories.filter((c) => categoryFitsType(c.type, type));

  const parsedAmount = parseAmount(amount);
  const rawAmountError =
    parsedAmount === null
      ? "Inserisci un importo maggiore di zero, con al massimo due decimali"
      : null;
  const rawDateError = !date
    ? "La data è obbligatoria"
    : date > todayIso()
      ? "La data non può essere futura"
      : null;
  const rawCategoryError = categoryId === "" ? "Seleziona una categoria" : null;
  const rawDescriptionError =
    description.length > 140 ? "La descrizione può contenere al massimo 140 caratteri" : null;

  const isFormValid =
    rawAmountError === null &&
    rawDateError === null &&
    rawCategoryError === null &&
    rawDescriptionError === null;

  const amountError = touched.amount || submitted ? rawAmountError : null;
  const dateError = touched.date || submitted ? rawDateError : null;
  const categoryError = touched.category || submitted ? rawCategoryError : null;
  const descriptionError = touched.description || submitted ? rawDescriptionError : null;

  function changeType(next: TransactionType) {
    setType(next);
    const current = categories.find((c) => c.id_category === categoryId);
    if (current && !categoryFitsType(current.type, next)) {
      setCategoryId("");
      setTouched((prev) => ({ ...prev, category: true }));
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitted(true);
    if (!isFormValid || parsedAmount === null || categoryId === "") return;
    onSubmit({
      type,
      amount: parsedAmount,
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
            <strong>{formatDecimal(ocrDraft.confidence)}%</strong>, categoria suggerita:{" "}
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
            aria-invalid={amountError !== null}
            aria-describedby={describedBy(
              fieldsToCheck.has("amount") && `${baseId}-amount-hint`,
              amountError && `${baseId}-amount-error`,
            )}
            onChange={(e) => {
              setAmount(e.target.value);
              if (!touched.amount) setTouched((prev) => ({ ...prev, amount: true }));
            }}
            onBlur={() => setTouched((prev) => ({ ...prev, amount: true }))}
            placeholder="0,00"
          />
          {fieldsToCheck.has("amount") && (
            <span id={`${baseId}-amount-hint`} className={styles.hint}>
              Controlla o inserisci l&apos;importo
            </span>
          )}
          {amountError && (
            <span id={`${baseId}-amount-error`} className={styles.error} role="alert">
              {amountError}
            </span>
          )}
        </label>
        <label
          className={`${styles.field} ${fieldsToCheck.has("transaction_date") ? styles.fieldCheck : ""}`}
        >
          Data
          <input
            type="date"
            value={date}
            max={today}
            aria-invalid={dateError !== null}
            aria-describedby={describedBy(
              fieldsToCheck.has("transaction_date") && `${baseId}-date-hint`,
              dateError && `${baseId}-date-error`,
            )}
            onChange={(e) => {
              setDate(e.target.value);
              if (!touched.date) setTouched((prev) => ({ ...prev, date: true }));
            }}
            onBlur={() => setTouched((prev) => ({ ...prev, date: true }))}
          />
          {fieldsToCheck.has("transaction_date") && (
            <span id={`${baseId}-date-hint`} className={styles.hint}>
              Controlla o inserisci la data
            </span>
          )}
          {dateError && (
            <span id={`${baseId}-date-error`} className={styles.error} role="alert">
              {dateError}
            </span>
          )}
        </label>
        <label className={styles.field}>
          Categoria
          <select
            value={categoryId}
            aria-invalid={categoryError !== null}
            aria-describedby={categoryError ? `${baseId}-category-error` : undefined}
            onChange={(e) => {
              setCategoryId(e.target.value === "" ? "" : Number(e.target.value));
              if (!touched.category) setTouched((prev) => ({ ...prev, category: true }));
            }}
            onBlur={() => setTouched((prev) => ({ ...prev, category: true }))}
          >
            <option value="">Seleziona…</option>
            {available.map((category) => (
              <option key={category.id_category} value={category.id_category}>
                {category.name}
              </option>
            ))}
          </select>
          {categoryError && (
            <span id={`${baseId}-category-error`} className={styles.error} role="alert">
              {categoryError}
            </span>
          )}
        </label>
        <label
          className={`${styles.field} ${fieldsToCheck.has("description") ? styles.fieldCheck : ""}`}
        >
          Descrizione (facoltativa)
          <input
            type="text"
            value={description}
            maxLength={140}
            aria-invalid={descriptionError !== null}
            aria-describedby={describedBy(
              fieldsToCheck.has("description") && `${baseId}-description-hint`,
              descriptionError && `${baseId}-description-error`,
            )}
            onChange={(e) => {
              setDescription(e.target.value);
              if (!touched.description) setTouched((prev) => ({ ...prev, description: true }));
            }}
            onBlur={() => setTouched((prev) => ({ ...prev, description: true }))}
          />
          {fieldsToCheck.has("description") && (
            <span id={`${baseId}-description-hint`} className={styles.hint}>
              Controlla l&apos;esercente
            </span>
          )}
          {descriptionError && (
            <span id={`${baseId}-description-error`} className={styles.error} role="alert">
              {descriptionError}
            </span>
          )}
        </label>
      </div>
      {serverError && (
        <p className={styles.error} role="alert">
          {serverError}
        </p>
      )}
      <div className={styles.actions}>
        <button type="submit" className={styles.button} disabled={submitting || !isFormValid}>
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
