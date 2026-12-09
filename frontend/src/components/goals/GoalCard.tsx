"use client";

import { Icon } from "@/components/ui/Icon";
import { formatMoney } from "@/components/ui/money";
import ui from "@/components/ui/ui.module.css";
import type { Goal } from "@/services/goal-service";

import styles from "./goals.module.css";
import {
  daysAhead,
  formatLongDate,
  FREQUENCY_UNIT,
  periodsLeft,
  planBadge,
} from "./helpers";

interface GoalCardProps {
  goal: Goal;
  onEdit: (goal: Goal) => void;
  onToggle: (goal: Goal) => void;
  onExtend: (goal: Goal) => void;
  onDelete: (goal: Goal) => void;
}

const BADGE_CLASS = {
  success: ui.badgeSuccess,
  primary: ui.badgePrimary,
  danger: ui.badgeDanger,
  neutral: "",
} as const;

export function GoalCard({
  goal,
  onEdit,
  onToggle,
  onExtend,
  onDelete,
}: GoalCardProps) {
  const badge = planBadge(goal);
  const pct = Math.round(goal.progress_percentage);
  const left = periodsLeft(goal);
  const ahead = daysAhead(goal);
  const editable = goal.status === "active" || goal.status === "suspended";
  const expired = goal.status === "expired" || goal.is_overdue;

  return (
    <article className={`${ui.card} ${styles.goal}`}>
      <header className={styles.goalHead}>
        <span className={styles.goalIcon} aria-hidden="true">
          <Icon name="flag" size={18} />
        </span>
        <div className={styles.goalTitle}>
          <h3>{goal.name}</h3>
          <p>
            Quota{" "}
            {goal.installment_frequency === "monthly"
              ? "mensile"
              : "settimanale"}{" "}
            automatica · prelievo dal conto principale
          </p>
        </div>
        <span className={`${ui.badge} ${BADGE_CLASS[badge.tone]}`}>
          {badge.tone === "success" && (
            <span className={ui.dot} aria-hidden="true" />
          )}
          {badge.label}
        </span>
      </header>

      <div className={styles.amounts}>
        <p className={styles.eyebrow}>Progresso deterministico</p>
        <p className={styles.saved}>
          <span className={styles.num}>{formatMoney(goal.saved_amount)}</span>
          <span className={styles.of}>
            {" "}
            / {formatMoney(goal.target_amount)}
          </span>
        </p>
        <div
          className={ui.progress}
          role="progressbar"
          aria-label={`Avanzamento di ${goal.name}`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={pct}
        >
          <div
            className={`${ui.progressFill} ${goal.status === "completed" ? ui.progressSuccess : ""}`}
            style={{ width: `${Math.min(100, goal.progress_percentage)}%` }}
          />
        </div>
        <div className={styles.progressRow}>
          <span className={styles.pct}>{pct}% completato</span>
          {left && (
            <span className={styles.num}>
              Mancano {formatMoney(goal.remaining_amount)} ({left})
            </span>
          )}
        </div>
      </div>

      <dl className={styles.facts}>
        <div>
          <dt>
            <Icon name="sync" size={14} />
            Accantonamento
          </dt>
          <dd className={styles.num}>
            {formatMoney(goal.installment_amount)} /{" "}
            {FREQUENCY_UNIT[goal.installment_frequency]}
          </dd>
        </div>
        <div>
          <dt>
            <Icon name="calendar" size={14} />
            Stima raggiungimento
          </dt>
          <dd className={styles.num}>
            {goal.estimated_completion_date
              ? formatLongDate(goal.estimated_completion_date)
              : "Non stimabile"}
            {ahead !== null && ahead !== 0 && (
              <span className={ahead > 0 ? styles.early : styles.late}>
                {" "}
                (
                {ahead > 0
                  ? `+${ahead}gg anticipo`
                  : `${Math.abs(ahead)}gg di ritardo`}
                )
              </span>
            )}
          </dd>
        </div>
        <div>
          <dt>
            <Icon name="flag" size={14} />
            Scadenza
          </dt>
          <dd className={styles.num}>{formatLongDate(goal.deadline)}</dd>
        </div>
      </dl>

      <footer className={styles.actions}>
        {editable && (
          <button
            type="button"
            className={`${ui.button} ${ui.ghost}`}
            onClick={() => onEdit(goal)}
          >
            Modifica
          </button>
        )}
        {editable && (
          <button
            type="button"
            className={`${ui.button} ${ui.ghost}`}
            onClick={() => onToggle(goal)}
          >
            {goal.status === "active" ? "Sospendi" : "Riprendi"}
          </button>
        )}
        {expired && (
          <button
            type="button"
            className={`${ui.button} ${ui.ghost}`}
            onClick={() => onExtend(goal)}
          >
            Proroga scadenza
          </button>
        )}
        <button
          type="button"
          className={`${ui.button} ${ui.ghost} ${ui.ghostDanger}`}
          onClick={() => onDelete(goal)}
        >
          Elimina
        </button>
      </footer>
    </article>
  );
}
