"use client";

import { useEffect, useState } from "react";

import { ExtendDialog } from "@/components/goals/ExtendDialog";
import { GoalCard } from "@/components/goals/GoalCard";
import { GoalForm } from "@/components/goals/GoalForm";
import styles from "@/components/goals/goals.module.css";
import frame from "@/components/frame/frame.module.css";
import { errorMessage } from "@/components/transactions/format";
import { Icon } from "@/components/ui/Icon";
import { formatMoney } from "@/components/ui/money";
import { ConfirmModal } from "@/components/ui/Modal";
import ui from "@/components/ui/ui.module.css";
import { ApiError } from "@/lib/api-client";
import {
  goalService,
  type Goal,
  type GoalInput,
  type GoalListData,
} from "@/services/goal-service";

/** A 409 on save: the accrual worsens the risk level and needs the user's explicit confirmation. */
interface RiskPrompt {
  message: string;
  confirm: () => Promise<void>;
}

export default function GoalsPage() {
  const [data, setData] = useState<GoalListData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  const [editing, setEditing] = useState<Goal | null>(null);
  const [formKey, setFormKey] = useState(0);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const [riskPrompt, setRiskPrompt] = useState<RiskPrompt | null>(null);
  const [toDelete, setToDelete] = useState<Goal | null>(null);
  const [toExtend, setToExtend] = useState<Goal | null>(null);
  const [extendError, setExtendError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    goalService
      .list()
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
  }, [version]);

  function refresh() {
    setVersion((v) => v + 1);
  }

  async function save(input: GoalInput, confirmRisk: boolean) {
    setSaving(true);
    setFormError(null);
    try {
      if (editing) {
        await goalService.update(editing.id_goal, input, confirmRisk);
        setNotice("Obiettivo aggiornato.");
      } else {
        await goalService.create(input, confirmRisk);
        setNotice(
          "Obiettivo creato: l'accantonamento è già nel tuo piano di cassa.",
        );
      }
      setRiskPrompt(null);
      setEditing(null);
      setFormKey((k) => k + 1);
      refresh();
    } catch (e) {
      if (e instanceof ApiError && e.status === 409 && !confirmRisk) {
        setRiskPrompt({ message: e.message, confirm: () => save(input, true) });
      } else {
        setRiskPrompt(null);
        setFormError(errorMessage(e));
      }
    } finally {
      setSaving(false);
    }
  }

  async function toggle(goal: Goal, confirmRisk = false) {
    setNotice(null);
    setBusy(true);
    try {
      const next = goal.status === "active" ? "suspended" : "active";
      await goalService.update(goal.id_goal, { status: next }, confirmRisk);
      setRiskPrompt(null);
      refresh();
    } catch (e) {
      if (e instanceof ApiError && e.status === 409 && !confirmRisk) {
        setRiskPrompt({
          message: e.message,
          confirm: () => toggle(goal, true),
        });
      } else {
        setRiskPrompt(null);
        setError(errorMessage(e));
      }
    } finally {
      setBusy(false);
    }
  }

  async function confirmDelete() {
    if (!toDelete) return;
    setBusy(true);
    try {
      await goalService.remove(toDelete.id_goal);
      if (editing?.id_goal === toDelete.id_goal) {
        setEditing(null);
        setFormKey((k) => k + 1);
      }
      setNotice(
        "Obiettivo eliminato. Gli accantonamenti già registrati restano nel saldo.",
      );
      refresh();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setToDelete(null);
      setBusy(false);
    }
  }

  async function confirmExtend(newDeadline: string) {
    if (!toExtend) return;
    setBusy(true);
    setExtendError(null);
    try {
      await goalService.extend(toExtend.id_goal, newDeadline);
      setToExtend(null);
      setNotice("Scadenza prorogata: gli accantonamenti sono ripresi.");
      refresh();
    } catch (e) {
      setExtendError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  const activeCount =
    data?.goals.filter((g) => g.status === "active").length ?? 0;

  return (
    <div className={frame.screen}>
      <div className={frame.page}>
        <header className={styles.header}>
          <p className={styles.kicker}>
            Pianificazione finanziaria · Target &amp; accantonamenti
          </p>
          <h1>Gestione Obiettivi di Risparmio</h1>
          <p className={styles.lead}>
            Definisci traguardi di accumulo con accantonamento periodico
            vincolato, monitora l&apos;avanzamento matematico con date stimate e
            riconcilia il saldo reale di cassa.
          </p>
          {data && (
            <dl className={styles.stats}>
              <div>
                <dt>Obiettivi attivi</dt>
                <dd className={styles.num}>{activeCount}</dd>
              </div>
              <div>
                <dt>Totale accantonato</dt>
                <dd className={`${styles.num} ${styles.accent}`}>
                  {formatMoney(data.total_saved)}
                </dd>
              </div>
            </dl>
          )}
        </header>

        {error && (
          <p className={ui.errorBox} role="alert">
            {error}
          </p>
        )}
        {notice && (
          <p className={ui.notice} role="status">
            <Icon name="checkCircle" size={16} />
            {notice}
          </p>
        )}

        <div className={styles.layout}>
          <div className={styles.formCol}>
            <GoalForm
              key={editing ? `edit-${editing.id_goal}` : `new-${formKey}`}
              goal={editing}
              submitting={saving}
              serverError={formError}
              onSubmit={(input) => {
                setNotice(null);
                void save(input, false);
              }}
              onCancelEdit={() => {
                setEditing(null);
                setFormError(null);
              }}
            />
          </div>

          <section aria-labelledby="goals-title">
            <div className={styles.listHead}>
              <h2 id="goals-title">
                <Icon name="trend" size={18} />
                Obiettivi in corso &amp; avanzamento deterministico
              </h2>
              {data && (
                <span className={ui.badge}>
                  {activeCount}{" "}
                  {activeCount === 1 ? "piano attivo" : "piani attivi"}
                </span>
              )}
            </div>

            {!data && !error && <p className={ui.muted}>Caricamento…</p>}
            {data && data.goals.length === 0 && (
              <p className={`${ui.card} ${styles.empty}`}>
                Non hai ancora obiettivi. Scegli un importo e una scadenza:
                SafeSpend calcola la quota da accantonare e la toglie dal budget
                giornaliero.
              </p>
            )}
            <div className={styles.list}>
              {data?.goals.map((goal) => (
                <GoalCard
                  key={goal.id_goal}
                  goal={goal}
                  onEdit={(g) => {
                    setNotice(null);
                    setFormError(null);
                    setEditing(g);
                  }}
                  onToggle={(g) => void toggle(g)}
                  onExtend={(g) => {
                    setExtendError(null);
                    setToExtend(g);
                  }}
                  onDelete={setToDelete}
                />
              ))}
            </div>
          </section>
        </div>

        {riskPrompt && (
          <ConfirmModal
            title="Accantonamento a rischio"
            message={riskPrompt.message}
            confirmLabel="Salva comunque"
            busy={saving || busy}
            onConfirm={() => void riskPrompt.confirm()}
            onCancel={() => setRiskPrompt(null)}
          />
        )}
        {toDelete && (
          <ConfirmModal
            title="Eliminare l'obiettivo?"
            message={`«${toDelete.name}» e la sua voce di accantonamento verranno eliminati. Gli accantonamenti già registrati restano nel saldo.`}
            confirmLabel="Elimina"
            tone="danger"
            busy={busy}
            onConfirm={() => void confirmDelete()}
            onCancel={() => setToDelete(null)}
          />
        )}
        {toExtend && (
          <ExtendDialog
            goal={toExtend}
            busy={busy}
            error={extendError}
            onConfirm={(date) => void confirmExtend(date)}
            onCancel={() => setToExtend(null)}
          />
        )}
      </div>
    </div>
  );
}
