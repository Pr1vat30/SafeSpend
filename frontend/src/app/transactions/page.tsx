"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { ConfirmDialog } from "@/components/transactions/ConfirmDialog";
import { ReceiptUpload } from "@/components/transactions/ReceiptUpload";
import { TransactionFilters } from "@/components/transactions/TransactionFilters";
import { TransactionForm } from "@/components/transactions/TransactionForm";
import { TransactionList } from "@/components/transactions/TransactionList";
import { errorMessage, formatDate, formatEuro } from "@/components/transactions/format";
import styles from "@/components/transactions/transactions.module.css";
import {
  EMPTY_FILTERS,
  transactionService,
  type Category,
  type ReceiptData,
  type Reconciliation,
  type Transaction,
  type TransactionFilters as Filters,
  type TransactionInput,
  type TransactionList as TransactionListData,
} from "@/services/transaction-service";

type FormTarget =
  | { kind: "new" }
  | { kind: "edit"; transaction: Transaction }
  | { kind: "ocr"; receipt: ReceiptData; draftKey: number }
  | null;

function hasActiveFilters(filters: Filters): boolean {
  return Boolean(filters.dateFrom || filters.dateTo || filters.type || filters.idCategory !== "");
}

function matchesFilters(item: Transaction, filters: Filters): boolean {
  if (filters.dateFrom && item.transaction_date < filters.dateFrom) return false;
  if (filters.dateTo && item.transaction_date > filters.dateTo) return false;
  if (filters.type && item.type !== filters.type) return false;
  if (filters.idCategory !== "" && item.id_category !== filters.idCategory) return false;
  return true;
}

function buildTransactionList(items: Transaction[]): TransactionListData {
  const sorted = [...items].sort(
    (a, b) =>
      b.transaction_date.localeCompare(a.transaction_date) || b.id_transaction - a.id_transaction,
  );
  let incomeCents = 0;
  let expenseCents = 0;
  for (const item of sorted) {
    const cents = Math.round(Number(item.amount) * 100);
    if (item.type === "income") incomeCents += cents;
    else if (item.type === "expense") expenseCents += cents;
  }
  return {
    items: sorted,
    totals: {
      income: (incomeCents / 100).toFixed(2),
      expense: (expenseCents / 100).toFixed(2),
    },
    count: sorted.length,
  };
}

export default function TransactionsPage() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [categories, setCategories] = useState<Category[]>([]);
  const [data, setData] = useState<TransactionListData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  // Closed, manual insertion, OCR draft verification, or editing an existing transaction.
  const [formTarget, setFormTarget] = useState<FormTarget>(null);
  const [showOcrUpload, setShowOcrUpload] = useState(false);
  const [ocrDraftCounter, setOcrDraftCounter] = useState(0);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [toDelete, setToDelete] = useState<Transaction | null>(null);
  const [lastReconciliation, setLastReconciliation] = useState<Reconciliation | null>(null);
  const [reconciliationNotice, setReconciliationNotice] = useState<string | null>(null);
  const refreshTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
    };
  }, []);

  function scheduleSync() {
    if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
    refreshTimerRef.current = setTimeout(() => {
      setVersion((v) => v + 1);
    }, 250);
  }

  useEffect(() => {
    let active = true;
    Promise.all([transactionService.listCategories(), transactionService.previewReconciliation()])
      .then(([cats, preview]) => {
        if (active) {
          setCategories(cats);
          setLastReconciliation(preview.last_reconciliation);
        }
      })
      .catch((e: unknown) => {
        if (active) setError(errorMessage(e));
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    transactionService
      .list(filters)
      .then((result) => {
        if (active) {
          setData(result);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if (active) setError(errorMessage(e));
      });
    return () => {
      active = false;
    };
  }, [filters, version]);

  function checkReconciliationNotice(...dates: string[]) {
    if (
      lastReconciliation &&
      dates.some((d) => d <= lastReconciliation.reconciliation_date)
    ) {
      setReconciliationNotice(
        `Hai modificato un movimento con data uguale o anteriore all'ultima riconciliazione (${formatDate(lastReconciliation.reconciliation_date)}): il saldo di partenza non cambia.`,
      );
    } else {
      setReconciliationNotice(null);
    }
  }

  async function handleSubmit(input: TransactionInput) {
    setSubmitting(true);
    setFormError(null);
    try {
      const previousDate =
        formTarget?.kind === "edit" ? formTarget.transaction.transaction_date : null;
      if (formTarget?.kind === "edit") {
        const updated = await transactionService.update(formTarget.transaction.id_transaction, input);
        setData((prev) => {
          if (!prev) return prev;
          const rest = prev.items.filter((t) => t.id_transaction !== updated.id_transaction);
          return buildTransactionList(
            matchesFilters(updated, filters) ? [updated, ...rest] : rest,
          );
        });
      } else {
        const created = await transactionService.create(input);
        setData((prev) => {
          if (!prev) return prev;
          return buildTransactionList(
            matchesFilters(created, filters) ? [created, ...prev.items] : prev.items,
          );
        });
      }
      setFormTarget(null);
      if (previousDate) {
        checkReconciliationNotice(previousDate, input.transaction_date);
      } else {
        checkReconciliationNotice(input.transaction_date);
      }
      // CASH FLOW: refresh balance / STS / projections here when the Cash Flow screens exist.
      scheduleSync();
    } catch (e) {
      setFormError(errorMessage(e));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleConfirmDelete() {
    if (!toDelete) return;
    setSubmitting(true);
    try {
      const deletedId = toDelete.id_transaction;
      const deletedDate = toDelete.transaction_date;
      await transactionService.remove(deletedId);
      setToDelete(null);
      setData((prev) =>
        prev
          ? buildTransactionList(prev.items.filter((t) => t.id_transaction !== deletedId))
          : prev,
      );
      checkReconciliationNotice(deletedDate);
      // CASH FLOW: refresh balance / STS / projections here when the Cash Flow screens exist.
      scheduleSync();
    } catch (e) {
      setError(errorMessage(e));
      setToDelete(null);
    } finally {
      setSubmitting(false);
    }
  }

  const filtered = hasActiveFilters(filters);
  const balance = data ? Number(data.totals.income) - Number(data.totals.expense) : 0;

  return (
    <main className={styles.page}>
      <div className={styles.header}>
        <h1>Transazioni</h1>
        <div className={styles.inline}>
          <button
            type="button"
            className={`${styles.button} ${styles.secondary}`}
            onClick={() => {
              setFormTarget(null);
              setFormError(null);
              setShowOcrUpload(true);
            }}
          >
            Carica scontrino (OCR)
          </button>
          <button
            type="button"
            className={styles.button}
            onClick={() => {
              setShowOcrUpload(false);
              setFormError(null);
              setFormTarget({ kind: "new" });
            }}
          >
            Nuova transazione
          </button>
        </div>
      </div>
      <nav className={styles.nav}>
        <Link href="/categories">Gestisci categorie →</Link>
        <Link href="/reconciliation">Riconcilia saldo →</Link>
      </nav>

      {showOcrUpload && (
        <ReceiptUpload
          onExtract={(file) => transactionService.extractReceipt(file)}
          onSuccess={(receipt) => {
            const nextKey = ocrDraftCounter + 1;
            setOcrDraftCounter(nextKey);
            setShowOcrUpload(false);
            setFormError(null);
            setFormTarget({ kind: "ocr", receipt, draftKey: nextKey });
          }}
          onCancel={() => setShowOcrUpload(false)}
        />
      )}

      {formTarget && (
        <TransactionForm
          key={
            formTarget.kind === "new"
              ? "new"
              : formTarget.kind === "edit"
                ? `edit-${formTarget.transaction.id_transaction}`
                : `ocr-${formTarget.draftKey}`
          }
          categories={categories}
          transaction={formTarget.kind === "edit" ? formTarget.transaction : null}
          ocrDraft={formTarget.kind === "ocr" ? formTarget.receipt : null}
          submitting={submitting}
          serverError={formError}
          onSubmit={(input) => void handleSubmit(input)}
          onCancel={() => setFormTarget(null)}
        />
      )}

      <TransactionFilters
        filters={filters}
        categories={categories}
        onChange={setFilters}
        onReset={() => setFilters(EMPTY_FILTERS)}
      />

      {reconciliationNotice && (
        <p className={styles.panel} role="status">
          {reconciliationNotice}{" "}
          <Link href="/reconciliation">Esegui una nuova riconciliazione →</Link>
        </p>
      )}

      {error && <p className={styles.error}>{error}</p>}

      {data && (
        <>
          <div className={styles.totals} aria-label="Totali">
            <div className={styles.total}>
              <span>{filtered ? "Entrate (filtri applicati)" : "Entrate"}</span>
              <strong className={styles.income}>{formatEuro(data.totals.income)}</strong>
            </div>
            <div className={styles.total}>
              <span>{filtered ? "Uscite (filtri applicati)" : "Uscite"}</span>
              <strong className={styles.expense}>{formatEuro(data.totals.expense)}</strong>
            </div>
            <div className={styles.total}>
              <span>Differenza</span>
              <strong>{formatEuro(balance)}</strong>
            </div>
          </div>
          <TransactionList
            items={data.items}
            onEdit={(transaction) => {
              setShowOcrUpload(false);
              setFormError(null);
              setFormTarget({ kind: "edit", transaction });
            }}
            onDelete={setToDelete}
          />
        </>
      )}
      {!data && !error && <p className={styles.muted}>Caricamento…</p>}

      {toDelete && (
        <ConfirmDialog
          title="Eliminare la transazione?"
          message="L'operazione non si può annullare: la transazione sarà rimossa e i calcoli verranno aggiornati."
          confirmLabel="Elimina"
          busy={submitting}
          onConfirm={() => void handleConfirmDelete()}
          onCancel={() => setToDelete(null)}
        />
      )}
    </main>
  );
}
