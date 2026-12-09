"use client";

import { useEffect, useState } from "react";

import frame from "@/components/frame/frame.module.css";
import {
  formatDate,
  formatEuro,
  formatLongDate,
  formatMonth,
  loadErrorMessage,
  shiftMonth,
  todayIso,
} from "@/components/frame/format";
import {
  calendarService,
  type CalendarDay,
  type CalendarEntry,
  type CalendarMonth,
  type EntryType,
} from "@/services/calendar-service";

import styles from "./calendar.module.css";

const WEEK = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"];
const MAX_CHIPS = 2;

const TYPE_LABELS: Record<EntryType, string> = {
  income: "Entrata",
  expense: "Uscita",
  saving: "Accantonamento",
};

const FREQUENCY_LABELS = { weekly: "settimanale", monthly: "mensile", yearly: "annuale" };

const TYPE_CLASS: Record<EntryType, string> = {
  income: styles.chipIncome,
  expense: styles.chipExpense,
  saving: styles.chipSaving,
};

/** Days of the month as yyyy-mm-dd, with the blank cells before day 1 (weeks start on Monday). */
function monthGrid(month: string): (string | null)[] {
  const [year, number] = month.split("-").map(Number);
  const blanks = (new Date(year, number - 1, 1).getDay() + 6) % 7;
  const length = new Date(year, number, 0).getDate();
  const days = Array.from(
    { length },
    (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`,
  );
  return [...Array<null>(blanks).fill(null), ...days];
}

function signed(entry: CalendarEntry): string {
  return `${entry.type === "income" ? "+" : "−"}${formatEuro(entry.amount)}`;
}

function origin(entry: CalendarEntry): string {
  if (entry.source === "planned") return "Movimento pianificato";
  const frequency = entry.frequency ? ` ${FREQUENCY_LABELS[entry.frequency]}` : "";
  return `${entry.is_installment ? "Rata" : "Voce ricorrente"}${frequency}`;
}

/** Monthly calendar of incomes, expenses and goal allocations in the horizon (RF_CG_1). */
export function CalendarView() {
  const today = todayIso();
  const currentMonth = today.slice(0, 7);
  const [month, setMonth] = useState(currentMonth);
  // Result of the last request: `loading` until it refers to the month shown.
  const [loaded, setLoaded] = useState<{
    month: string;
    data: CalendarMonth | null;
    error: string | null;
  } | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    calendarService
      .getMonth(month)
      .then((result) => {
        if (!active) return;
        setLoaded({ month, data: result, error: null });
        setSelected(month === currentMonth ? today : (result.days[0]?.date ?? null));
      })
      .catch((reason: unknown) => {
        if (active) setLoaded({ month, data: null, error: loadErrorMessage(reason) });
      });
    return () => {
      active = false;
    };
  }, [month, currentMonth, today]);

  const loading = loaded?.month !== month;
  const data = loading ? null : (loaded?.data ?? null);
  const error = loading ? null : (loaded?.error ?? null);

  const days = new Map<string, CalendarDay>((data?.days ?? []).map((d) => [d.date, d]));
  const balances = new Map((data?.daily_balances ?? []).map((b) => [b.date, b.balance]));
  const inHorizon = (date: string) =>
    data !== null && date >= data.horizon_start && date <= data.horizon_end;
  const lastMonth = data ? data.horizon_end.slice(0, 7) : currentMonth;
  const selectedDay = selected ? days.get(selected) : undefined;
  const selectedBalance = selected ? balances.get(selected) : undefined;

  return (
    <>
      <div className={styles.toolbar}>
        <button
          type="button"
          className={`${frame.btn} ${frame.btnSecondary}`}
          onClick={() => setMonth(shiftMonth(month, -1))}
          disabled={month <= currentMonth || loading}
          aria-label="Mese precedente"
        >
          ‹
        </button>
        <h2 className={styles.month} aria-live="polite">
          {formatMonth(month)}
        </h2>
        <button
          type="button"
          className={`${frame.btn} ${frame.btnSecondary}`}
          onClick={() => setMonth(shiftMonth(month, 1))}
          disabled={month >= lastMonth || loading}
          aria-label="Mese successivo"
        >
          ›
        </button>
        {data && (
          <span className={`${frame.muted} ${frame.mono} ${styles.horizon}`}>
            Orizzonte {formatDate(data.horizon_start)} – {formatDate(data.horizon_end)}
          </span>
        )}
      </div>

      {error && (
        <p className={frame.errorBox} role="alert">
          {error}
        </p>
      )}
      {data?.forecast_unavailable_reason && (
        <p className={frame.notice} role="status">
          Saldo previsto non disponibile: {data.forecast_unavailable_reason}
        </p>
      )}

      {data && (
        <div className={frame.stats}>
          <div className={frame.card}>
            <div className={`${frame.statLabel} ${frame.mono}`}>Entrate del mese</div>
            <div className={`${frame.statValue} ${frame.income}`}>
              {formatEuro(data.total_income)}
            </div>
          </div>
          <div className={frame.card}>
            <div className={`${frame.statLabel} ${frame.mono}`}>Uscite del mese</div>
            <div className={`${frame.statValue} ${frame.expense}`}>
              {formatEuro(data.total_expense)}
            </div>
          </div>
          <div className={frame.card}>
            <div className={`${frame.statLabel} ${frame.mono}`}>Accantonamenti</div>
            <div className={`${frame.statValue} ${frame.saving}`}>
              {formatEuro(data.total_saving)}
            </div>
            <div className={frame.statHint}>Quote verso gli obiettivi di risparmio</div>
          </div>
        </div>
      )}

      <div className={styles.layout}>
        <section className={`${frame.card} ${styles.calendar}`} aria-busy={loading}>
          <div className={styles.grid} aria-label={`Calendario di ${formatMonth(month)}`}>
            {WEEK.map((name) => (
              <div key={name} className={`${styles.weekday} ${frame.mono}`}>
                {name}
              </div>
            ))}
            {monthGrid(month).map((date, index) => {
              if (date === null) return <div key={`blank-${index}`} className={styles.blank} />;
              const day = days.get(date);
              const balance = balances.get(date);
              const entries = day?.entries ?? [];
              const outside = !inHorizon(date);
              const label = `${formatLongDate(date)}: ${
                outside ? "fuori dall'orizzonte" : `${entries.length} voci`
              }${balance ? `, saldo previsto ${formatEuro(balance)}` : ""}`;
              return (
                <button
                  key={date}
                  type="button"
                  aria-label={label}
                  aria-pressed={selected === date}
                  className={[
                    styles.day,
                    outside ? styles.outside : "",
                    selected === date ? styles.selected : "",
                    date === today ? styles.today : "",
                  ].join(" ")}
                  onClick={() => setSelected(date)}
                >
                  <span className={`${styles.dayNumber} ${frame.mono}`}>{Number(date.slice(8))}</span>
                  {entries.slice(0, MAX_CHIPS).map((entry) => (
                    <span
                      key={`${entry.source}-${entry.source_id}`}
                      className={`${styles.chip} ${TYPE_CLASS[entry.type]}`}
                    >
                      {entry.name}
                    </span>
                  ))}
                  {entries.length > 0 && <span className={styles.dot} aria-hidden="true" />}
                  {entries.length > MAX_CHIPS && (
                    <span className={styles.more}>+{entries.length - MAX_CHIPS} altre</span>
                  )}
                  {balance && (
                    <span className={`${styles.balance} ${frame.mono}`}>{formatEuro(balance)}</span>
                  )}
                </button>
              );
            })}
          </div>
          <div className={styles.legend}>
            <span className={frame.income}>● Entrate</span>
            <span className={frame.expense}>● Uscite</span>
            <span className={frame.saving}>● Accantonamenti</span>
            <span className={`${frame.muted} ${styles.balanceHint}`}>
              In basso: saldo previsto a fine giornata
            </span>
          </div>
        </section>

        <aside className={`${frame.card} ${styles.detail}`} aria-live="polite">
          {selected === null ? (
            <p className={frame.muted}>Nessuna voce in questo mese. Seleziona un giorno.</p>
          ) : (
            <>
              <p className={`${frame.eyebrow} ${frame.mono}`}>Giorno selezionato</p>
              <h3 className={styles.detailTitle}>{formatLongDate(selected)}</h3>
              {!inHorizon(selected) ? (
                <p className={frame.muted}>
                  Il giorno è fuori dall&apos;orizzonte di proiezione
                  {data && ` (${formatDate(data.horizon_start)} – ${formatDate(data.horizon_end)})`}
                  : non ci sono voci né saldo previsto.
                </p>
              ) : (
                <>
                  {selectedDay ? (
                    <ul className={styles.entries}>
                      {selectedDay.entries.map((entry) => (
                        <li key={`${entry.source}-${entry.source_id}`} className={styles.entry}>
                          <div>
                            <div className={styles.entryName}>{entry.name}</div>
                            <div className={styles.entryMeta}>
                              {TYPE_LABELS[entry.type]} · {entry.category_name ?? "Senza categoria"} ·{" "}
                              {origin(entry)}
                            </div>
                          </div>
                          <span
                            className={`${frame.mono} ${
                              entry.type === "income"
                                ? frame.income
                                : entry.type === "saving"
                                  ? frame.saving
                                  : frame.expense
                            }`}
                          >
                            {signed(entry)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className={frame.muted}>Nessuna entrata, uscita o accantonamento previsto.</p>
                  )}
                  <div className={styles.endOfDay}>
                    <span className={`${frame.statLabel} ${frame.mono}`}>
                      Saldo previsto a fine giornata
                    </span>
                    <span className={`${styles.endBalance} ${frame.mono}`}>
                      {selectedBalance ? formatEuro(selectedBalance) : "Non disponibile"}
                    </span>
                  </div>
                </>
              )}
            </>
          )}
        </aside>
      </div>
    </>
  );
}
