"use client";

import { formatDate } from "@/components/transactions/format";
import { Icon } from "@/components/ui/Icon";
import ui from "@/components/ui/ui.module.css";
import type { Achievement } from "@/services/achievement-service";

import styles from "./achievements.module.css";
import { formatCount, iconFor, percent, unitOf } from "./progress";

const MAX_WEEK_CHIPS = 12;

export function AchievementCard({ achievement }: { achievement: Achievement }) {
  const {
    unlocked,
    progress_current: current,
    progress_target: target,
  } = achievement;
  const unit = unitOf(achievement);
  const weekly = unit?.one === "settimana" && target <= MAX_WEEK_CHIPS;
  const pct = percent(achievement);
  const missing = target - current;

  return (
    <article
      className={`${ui.card} ${styles.card} ${unlocked ? styles.unlocked : ""}`}
    >
      <header className={styles.cardHead}>
        <span className={styles.icon} aria-hidden="true">
          <Icon name={iconFor(achievement)} size={20} />
        </span>
        <div className={styles.cardTitle}>
          <h3>{achievement.name}</h3>
          <p>{achievement.description}</p>
        </div>
        {unlocked ? (
          <span className={`${ui.badge} ${ui.badgeSuccess}`}>
            <Icon name="check" size={12} />
            Convalidato
          </span>
        ) : (
          <span className={ui.badge}>
            <Icon name="lock" size={12} />
            In corso
          </span>
        )}
      </header>

      {weekly ? (
        <div className={styles.progressBlock}>
          <div className={styles.progressRow}>
            <span>
              Cicli settimanali:{" "}
              <strong className={styles.num}>
                {current} / {target}
              </strong>{" "}
              completati
            </span>
            {unlocked && (
              <span className={styles.coherent}>Perfetta coerenza</span>
            )}
          </div>
          <ol className={styles.weeks} aria-label="Settimane completate">
            {Array.from({ length: target }, (_, index) => {
              const done = index < current;
              return (
                <li key={index} className={done ? styles.weekDone : undefined}>
                  <span>Sett {index + 1}</span>
                  <Icon name={done ? "check" : "lock"} size={12} />
                  <span className={ui.srOnly}>
                    {done ? "completata" : "da completare"}
                  </span>
                </li>
              );
            })}
          </ol>
        </div>
      ) : (
        <div className={styles.progressBlock}>
          <div className={styles.progressRow}>
            <span>
              Progresso: <strong className={styles.num}>{current}</strong> su{" "}
              <strong className={styles.num}>
                {formatCount(target, unit)}
              </strong>
            </span>
            <span
              className={`${styles.num} ${unlocked ? styles.coherent : styles.pct}`}
            >
              {pct}%
            </span>
          </div>
          <div
            className={ui.progress}
            role="progressbar"
            aria-label={`Avanzamento di ${achievement.name}`}
            aria-valuemin={0}
            aria-valuemax={target}
            aria-valuenow={current}
          >
            <div
              className={`${ui.progressFill} ${unlocked ? ui.progressSuccess : ""}`}
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      )}

      <footer className={styles.cardFoot}>
        {unlocked && achievement.unlocked_at ? (
          <span>
            <Icon name="checkCircle" size={14} />
            Sbloccato il {formatDate(achievement.unlocked_at.slice(0, 10))}
          </span>
        ) : (
          <span>
            Mancano {formatCount(missing, unit)} · verifica automatica ogni
            notte
          </span>
        )}
      </footer>
    </article>
  );
}
