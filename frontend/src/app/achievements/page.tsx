"use client";

import { useEffect, useState } from "react";
import { AchievementCard } from "@/components/achievements/AchievementCard";
import styles from "@/components/achievements/achievements.module.css";
import frame from "@/components/frame/frame.module.css";
import { errorMessage } from "@/components/transactions/format";
import { Icon } from "@/components/ui/Icon";
import ui from "@/components/ui/ui.module.css";
import {
  achievementService,
  type AchievementListData,
} from "@/services/achievement-service";

export default function AchievementsPage() {
  const [data, setData] = useState<AchievementListData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    achievementService
      .list()
      .then((result) => {
        if (active) setData(result);
      })
      .catch((e: unknown) => {
        if (active) setError(errorMessage(e));
      });
    return () => {
      active = false;
    };
  }, []);

  const unlocked = data?.achievements.filter((a) => a.unlocked) ?? [];
  const locked = data?.achievements.filter((a) => !a.unlocked) ?? [];

  return (
    <div className={frame.screen}>
      <div className={frame.page}>
        <header className={styles.header}>
          <h1>Achievements</h1>
          <p>
            Il sistema assegna achievement in base a regole fisse e oggettive,
            verificate automaticamente dallo Scheduler di sistema una volta al
            giorno alle 00:00. Nessun punteggio discrezionale: solo disciplina,
            coerenza di cassa e protezione continua del capitale.
          </p>
        </header>

        {error && (
          <p className={ui.errorBox} role="alert">
            {error}
          </p>
        )}
        {!data && !error && <p className={ui.muted}>Caricamento…</p>}

        {data && (
          <>
            <section
              aria-labelledby="unlocked-title"
              className={styles.section}
            >
              <div className={styles.sectionHead}>
                <h2 id="unlocked-title">
                  <span className={styles.liveDot} aria-hidden="true" />
                  Traguardi conquistati &amp; verificati
                </h2>
                <span className={`${ui.badge} ${ui.badgeSuccess}`}>
                  {unlocked.length} attivi
                </span>
              </div>
              {unlocked.length > 0 ? (
                <div className={styles.grid}>
                  {unlocked.map((a) => (
                    <AchievementCard key={a.id_achievement} achievement={a} />
                  ))}
                </div>
              ) : (
                <p className={`${ui.card} ${styles.empty}`}>
                  Nessun traguardo sbloccato per ora. Mantieni il saldo sopra il
                  Safety Buffer e riconcilia ogni settimana: lo Scheduler li
                  verifica a mezzanotte.
                </p>
              )}
            </section>

            {locked.length > 0 && (
              <>
                <div className={styles.divider} role="separator">
                  <span>
                    <Icon name="lock" size={12} />
                    Obiettivi in corso · da sbloccare
                  </span>
                </div>
                <section
                  aria-labelledby="locked-title"
                  className={styles.section}
                >
                  <div className={styles.sectionHead}>
                    <h2 id="locked-title">
                      <Icon name="trophy" size={18} />
                      Prossimi traguardi da sbloccare
                    </h2>
                    <span className={ui.badge}>
                      {locked.length}{" "}
                      {locked.length === 1 ? "obiettivo" : "obiettivi"} in
                      valutazione
                    </span>
                  </div>
                  <div className={styles.grid}>
                    {locked.map((a) => (
                      <AchievementCard key={a.id_achievement} achievement={a} />
                    ))}
                  </div>
                </section>
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
}
