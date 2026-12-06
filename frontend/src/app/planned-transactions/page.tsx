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

export default function PlannedTransactionsPage() {
  const [items, setItems] = useState<PlannedTransaction[] | null>(null);
  const [pendingIncomes, setPendingIncomes] = useState<PlannedTransaction[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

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
          setLoadError(null);
        }
      })
      .catch((e: unknown) => {
        if (active) setLoadError(loadErrorMessage(e));
      });
    return () => {
      active = false;
    };
  }, [version]);

  const categoryNames = useMemo(() => new Map(categories.map((c) => [c.id_category, c.name])), [categories]);

  /** Runs one backend action, then reloads the lists. */
  async function run(action: () => Promise<unknown>, done: string) {
    setBusy(true);
    setActionError(null);
    setNotice(null);
    try {
      await action();
      setNotice(done);
      setVersion((v) => v + 1);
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
      if (formTarget && formTarget !== "new") {
        await plannedTransactionService.update(formTarget.id_planned_transaction, input);
      } else {
        await plannedTransactionService.create(input);
      }
      setFormTarget(null);
      setNotice("Movimento pianificato salvato.");
      setVersion((v) => v + 1);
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
            () => plannedTransactionService.confirm(income.id_planned_transaction, received),
            received ? `Incasso «${income.name}» registrato.` : `Incasso «${income.name}» rifiutato.`,
          )
        }
        onPostpone={(income, newDate) =>
          void run(
            () => plannedTransactionService.postpone(income.id_planned_transaction, newDate),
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
            void run(() => plannedTransactionService.cancel(planned.id_planned_transaction), `«${planned.name}» annullato.`)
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
            void run(() => plannedTransactionService.remove(target.id_planned_transaction), "Movimento eliminato.");
          }}
          onCancel={() => setToDelete(null)}
        />
      )}
    </Screen>
  );
}
