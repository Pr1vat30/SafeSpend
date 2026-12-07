"use client";

import { useEffect, useMemo, useState } from "react";

import { errorMessage, loadErrorMessage } from "@/components/planning/format";
import { PendingIncomes } from "@/components/planning/PendingIncomes";
import { PlannedTransactionForm } from "@/components/planning/PlannedTransactionForm";
import { PlannedTransactionList } from "@/components/planning/PlannedTransactionList";
import { ConfirmDialog } from "@/components/planning/dialog";
import { Screen } from "@/components/planning/ui";
import {
  categoryService,
  plannedTransactionService,
  type Category,
  type PlannedTransaction,
  type PlannedTransactionInput,
} from "@/services/planning-service";
import lists from "@/components/planning/lists.module.css";
import styles from "@/components/planning/planning.module.css";

/** Inserts or replaces an item, keeping the order of the backend (planned date). */
function withItem(list: PlannedTransaction[], item: PlannedTransaction): PlannedTransaction[] {
  const others = list.filter((i) => i.id_planned_transaction !== item.id_planned_transaction);
  return [...others, item].sort(
    (a, b) => a.planned_date.localeCompare(b.planned_date) || a.id_planned_transaction - b.id_planned_transaction,
  );
}

export default function PlannedTransactionsPage() {
  const [items, setItems] = useState<PlannedTransaction[] | null>(null);
  const [pendingIncomes, setPendingIncomes] = useState<PlannedTransaction[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // "new" = creation form, a PlannedTransaction = edit form, null = form closed.
  const [formTarget, setFormTarget] = useState<"new" | PlannedTransaction | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [toDelete, setToDelete] = useState<PlannedTransaction | null>(null);

  useEffect(() => {
    categoryService.list().then(setCategories).catch((e: unknown) => setLoadError(loadErrorMessage(e)));
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([plannedTransactionService.list(), plannedTransactionService.listPendingIncomes()])
      .then(([all, pending]) => {
        if (active) {
          setItems(all);
          setPendingIncomes(pending);
        }
      })
      .catch((e: unknown) => {
        if (active) setLoadError(loadErrorMessage(e));
      });
    return () => {
      active = false;
    };
  }, []);

  /**
   * Updates both lists with the item returned by the backend: asking for the lists again right
   * after a change could still return the old data.
   */
  function applyItem(item: PlannedTransaction) {
    setItems((current) => withItem(current ?? [], item));
    setPendingIncomes((current) =>
      item.status === "pending_confirmation" ? withItem(current, item) : current.filter((i) => i.id_planned_transaction !== item.id_planned_transaction),
    );
  }

  function removeItem(id: number) {
    setItems((current) => (current ?? []).filter((i) => i.id_planned_transaction !== id));
    setPendingIncomes((current) => current.filter((i) => i.id_planned_transaction !== id));
  }

  const categoryNames = useMemo(() => new Map(categories.map((c) => [c.id_category, c.name])), [categories]);

  /** Runs one backend action, then reloads the lists. */
  async function run(action: () => Promise<unknown>, done: string) {
    setBusy(true);
    setActionError(null);
    setNotice(null);
    try {
      await action();
      setNotice(done);
    } catch (e) {
      setActionError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(input: PlannedTransactionInput) {
    setFormError(null);
    setBusy(true);
    try {
      const saved =
        formTarget && formTarget !== "new"
          ? await plannedTransactionService.update(formTarget.id_planned_transaction, input)
          : await plannedTransactionService.create(input);
      applyItem(saved);
      setFormTarget(null);
      setNotice("Movimento pianificato salvato.");
    } catch (e) {
      setFormError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen
      eyebrow="Pianificazione finanziaria"
      title="Movimenti pianificati"
      subtitle="Entrate e uscite future non ricorrenti: entrano nella proiezione e nel Safe-to-Spend."
      actions={
        <button
          type="button"
          className={styles.btn}
          onClick={() => {
            setFormError(null);
            setNotice(null);
            setFormTarget("new");
          }}
        >
          Nuovo movimento
        </button>
      }
    >
      <PendingIncomes
        items={pendingIncomes}
        busy={busy}
        onConfirm={(income, received) =>
          void run(
            async () => applyItem(await plannedTransactionService.confirm(income.id_planned_transaction, received)),
            received ? `Incasso «${income.name}» registrato.` : `Incasso «${income.name}» rifiutato.`,
          )
        }
        onPostpone={(income, newDate) =>
          void run(
            async () => applyItem(await plannedTransactionService.postpone(income.id_planned_transaction, newDate)),
            `Incasso «${income.name}» rinviato.`,
          )
        }
      />

      {notice && (
        <p className={styles.notice} role="status">
          {notice}
        </p>
      )}
      {(loadError ?? actionError) && (
        <p className={styles.errorBox} role="alert">
          {loadError ?? actionError}
        </p>
      )}

      {items ? (
        <PlannedTransactionList
          items={items}
          categoryNames={categoryNames}
          onEdit={(planned) => {
            setFormError(null);
            setFormTarget(planned);
          }}
          onCancel={(planned) =>
            void run(
              async () => applyItem(await plannedTransactionService.cancel(planned.id_planned_transaction)),
              `«${planned.name}» annullato.`,
            )
          }
          onDelete={setToDelete}
        />
      ) : (
        !loadError && <p className={styles.muted}>Caricamento…</p>
      )}

      {formTarget && (
        <PlannedTransactionForm
          key={formTarget === "new" ? "new" : formTarget.id_planned_transaction}
          categories={categories}
          planned={formTarget === "new" ? null : formTarget}
          busy={busy}
          serverError={formError}
          onSubmit={(input) => void handleSubmit(input)}
          onCancel={() => setFormTarget(null)}
        />
      )}

      {toDelete && (
        <ConfirmDialog
          title="Eliminare il movimento pianificato?"
          message={`«${toDelete.name}» sarà rimosso dalle previsioni.`}
          confirmLabel="Elimina"
          busy={busy}
          onConfirm={() => {
            const target = toDelete;
            setToDelete(null);
            void run(async () => {
              await plannedTransactionService.remove(target.id_planned_transaction);
              removeItem(target.id_planned_transaction);
            }, "Movimento eliminato.");
          }}
          onCancel={() => setToDelete(null)}
        />
      )}
    </Screen>
  );
}
