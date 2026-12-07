"use client";

import { useEffect, useMemo, useState } from "react";

import { errorMessage, formatEuro, loadErrorMessage } from "@/components/planning/format";
import { ImpactPreview } from "@/components/planning/ImpactPreview";
import { RecurringRuleForm } from "@/components/planning/RecurringRuleForm";
import { RecurringRuleList } from "@/components/planning/RecurringRuleList";
import { ConfirmDialog } from "@/components/planning/dialog";
import { Screen, StatCard } from "@/components/planning/ui";
import {
  categoryService,
  recurringRuleService,
  type Category,
  type RecurringRule,
  type RecurringRuleInput,
  type RulePreview,
} from "@/services/planning-service";
import styles from "@/components/planning/planning.module.css";

/** Monthly equivalent of a rule: weekly × 52 / 12, yearly / 12. */
function monthlyAmount(rule: RecurringRule): number {
  const amount = Number(rule.amount);
  if (rule.frequency === "weekly") return (amount * 52) / 12;
  if (rule.frequency === "yearly") return amount / 12;
  return amount;
}

/** Inserts or replaces a rule, keeping the order of the backend (first occurrence date). */
function withRule(list: RecurringRule[], rule: RecurringRule): RecurringRule[] {
  const others = list.filter((r) => r.id_recurring_rule !== rule.id_recurring_rule);
  return [...others, rule].sort(
    (a, b) =>
      a.first_occurrence_date.localeCompare(b.first_occurrence_date) || a.id_recurring_rule - b.id_recurring_rule,
  );
}

type Step =
  | { kind: "closed" }
  | { kind: "form"; rule: RecurringRule | null; draft: RecurringRuleInput | null }
  | { kind: "preview"; rule: RecurringRule | null; input: RecurringRuleInput; preview: RulePreview };

export default function RecurringRulesPage() {
  const [rules, setRules] = useState<RecurringRule[] | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [step, setStep] = useState<Step>({ kind: "closed" });
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [toDelete, setToDelete] = useState<RecurringRule | null>(null);
  const [toSuspend, setToSuspend] = useState<RecurringRule | null>(null);

  useEffect(() => {
    categoryService.list().then(setCategories).catch((e: unknown) => setLoadError(loadErrorMessage(e)));
  }, []);

  useEffect(() => {
    let active = true;
    recurringRuleService
      .list()
      .then((result) => {
        if (active) setRules(result);
      })
      .catch((e: unknown) => {
        if (active) setLoadError(loadErrorMessage(e));
      });
    return () => {
      active = false;
    };
  }, []);

  const categoryNames = useMemo(() => new Map(categories.map((c) => [c.id_category, c.name])), [categories]);

  const stats = useMemo(() => {
    const active = (rules ?? []).filter((r) => r.status === "active");
    const sum = (type: string) => active.filter((r) => r.type === type).reduce((t, r) => t + monthlyAmount(r), 0);
    return { count: active.length, expenses: sum("expense"), incomes: sum("income") };
  }, [rules]);

  function openForm(rule: RecurringRule | null) {
    setFormError(null);
    setNotice(null);
    setStep({ kind: "form", rule, draft: null });
  }

  async function save(rule: RecurringRule | null, input: RecurringRuleInput) {
    setBusy(true);
    setFormError(null);
    try {
      // The list is updated with the rule returned by the backend: asking for the whole list again
      // right after a save could still return the old data.
      const saved = rule
        ? await recurringRuleService.update(rule.id_recurring_rule, input)
        : await recurringRuleService.create(input);
      setRules((current) => withRule(current ?? [], saved));
      setStep({ kind: "closed" });
      setNotice("Voce ricorrente salvata.");
    } catch (e) {
      setFormError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  /**
   * Steps 4-6 of UC_RF_CF_2: the system simulates the rule in memory and shows STS and risk before
   * and after; the user confirms. A modified rule is simulated only when its amount changed.
   */
  async function handleSubmit(rule: RecurringRule | null, input: RecurringRuleInput) {
    setBusy(true);
    setFormError(null);
    try {
      const amountChanged = rule !== null && Number(rule.amount) !== Number(input.amount);
      if (rule !== null && !amountChanged) {
        await save(rule, input);
        return;
      }
      const preview = rule
        ? await recurringRuleService.previewAmount(rule.id_recurring_rule, input.amount)
        : await recurringRuleService.previewNew(input);
      setStep({ kind: "preview", rule, input, preview });
    } catch (e) {
      setFormError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function runAction(action: () => Promise<unknown>, done: string) {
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

  return (
    <Screen
      eyebrow="Pianificazione finanziaria"
      title="Voci ricorrenti"
      subtitle="Abbonamenti, affitto, stipendio: lo Scheduler li registra ogni volta alla data prevista."
      actions={
        <button type="button" className={styles.btn} onClick={() => openForm(null)}>
          Nuova voce ricorrente
        </button>
      }
    >
      <div className={styles.stats}>
        <StatCard label="Uscite ricorrenti / mese" value={formatEuro(stats.expenses)} hint="Stima sulle voci attive" />
        <StatCard label="Entrate ricorrenti / mese" value={formatEuro(stats.incomes)} hint="Stima sulle voci attive" tone="positive" />
        <StatCard label="Voci attive" value={String(stats.count)} hint={`${rules?.length ?? 0} in totale`} />
      </div>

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

      {rules ? (
        <RecurringRuleList
          items={rules}
          categoryNames={categoryNames}
          onEdit={openForm}
          onSuspend={setToSuspend}
          onResume={(rule) =>
            void runAction(async () => {
              const resumed = await recurringRuleService.resume(rule.id_recurring_rule);
              setRules((current) => withRule(current ?? [], resumed));
            }, `«${rule.name}» riattivata.`)
          }
          onDelete={setToDelete}
        />
      ) : (
        !loadError && <p className={styles.muted}>Caricamento…</p>
      )}

      {step.kind === "form" && (
        <RecurringRuleForm
          categories={categories}
          rule={step.rule}
          draft={step.draft}
          busy={busy}
          serverError={formError}
          onSubmit={(input) => void handleSubmit(step.rule, input)}
          onCancel={() => setStep({ kind: "closed" })}
        />
      )}

      {step.kind === "preview" && (
        <ImpactPreview
          preview={step.preview}
          busy={busy}
          error={formError}
          onConfirm={() => void save(step.rule, step.input)}
          onEdit={() => {
            setFormError(null);
            setStep({ kind: "form", rule: step.rule, draft: step.input });
          }}
        />
      )}

      {toSuspend && (
        <ConfirmDialog
          title="Sospendere la voce?"
          message={`«${toSuspend.name}» non verrà più registrata finché non la riattivi. Le occorrenze già registrate restano invariate.`}
          confirmLabel="Sospendi"
          busy={busy}
          onConfirm={() => {
            const rule = toSuspend;
            setToSuspend(null);
            void runAction(async () => {
              const suspended = await recurringRuleService.suspend(rule.id_recurring_rule);
              setRules((current) => withRule(current ?? [], suspended));
            }, `«${rule.name}» sospesa.`);
          }}
          onCancel={() => setToSuspend(null)}
        />
      )}

      {toDelete && (
        <ConfirmDialog
          title="Eliminare la voce ricorrente?"
          message={`«${toDelete.name}» (${formatEuro(toDelete.amount)}) non verrà più registrata. Le transazioni già registrate restano.`}
          confirmLabel="Elimina"
          busy={busy}
          onConfirm={() => {
            const rule = toDelete;
            setToDelete(null);
            void runAction(async () => {
              await recurringRuleService.remove(rule.id_recurring_rule);
              setRules((current) => (current ?? []).filter((r) => r.id_recurring_rule !== rule.id_recurring_rule));
            }, "Voce ricorrente eliminata.");
          }}
          onCancel={() => setToDelete(null)}
        />
      )}
    </Screen>
  );
}
