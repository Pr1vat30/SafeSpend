import { useEffect, useState } from "react";

import { getCalendarMonth, type CalendarDetailMonth } from "@/services/calendar-detail-service";
import { euros, formatDay } from "./format";
import styles from "./ProjectionChart.module.css";

type Result = { data: CalendarDetailMonth } | { error: string };
const entryTypes = { income: "Entrata", expense: "Uscita", saving: "Accantonamento" };

export function DayDetail({ date, balance }: { date: string; balance: string }) {
  const month = date.slice(0, 7);
  const [result, setResult] = useState<Result | null>(null);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getCalendarMonth(month, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setResult({ data });
      },
      () => {
        if (!controller.signal.aborted) setResult({ error: "Impossibile caricare i movimenti del giorno." });
      },
    );
    return () => controller.abort();
  }, [month, retry]);

  if (!result) return <p role="status">Caricamento dei movimenti…</p>;
  if ("error" in result) {
    return <p role="alert">{result.error} <button type="button" onClick={() => {
      setResult(null);
      setRetry((value) => value + 1);
    }}>Riprova</button></p>;
  }
  const calendar = result.data;
  if (calendar.forecast_unavailable_reason || date < calendar.horizon_start || date > calendar.horizon_end) {
    return <p role="status">{calendar.forecast_unavailable_reason ?? "Il giorno è fuori dall’orizzonte corrente. Ricarica la dashboard."}</p>;
  }
  const day = calendar.days.find((item) => item.date === date);
  return (
    <section className={styles.detail} aria-label="Dettaglio giornaliero">
      <h3>Movimenti del {formatDay(date)}</h3>
      {day?.entries.length ? (
        <ul>{day.entries.map((entry) => (
          <li key={`${entry.source}-${entry.source_id}`}>
            <span>{entry.name} · {entryTypes[entry.type]}{entry.category_name && ` · ${entry.category_name}`}</span>
            <strong>{euros(entry.amount)}</strong>
          </li>
        ))}</ul>
      ) : <p>Nessun movimento pianificato o ricorrente.</p>}
      <p>Saldo previsto a fine giornata <strong>{euros(balance)}</strong></p>
    </section>
  );
}
