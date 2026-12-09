"use client";

import { useId, useState } from "react";

import type { ProjectionRead } from "@/services/dashboard-service";
import { DayDetail } from "./DayDetail";
import { euros, formatDay } from "./format";
import styles from "./ProjectionChart.module.css";

const integerEuro = new Intl.NumberFormat("it-IT", {
  style: "currency", currency: "EUR", maximumFractionDigits: 0, minimumFractionDigits: 0,
});

function buildScale(values: number[]) {
  const minimum = Math.round(Math.min(...values) * 100);
  const maximum = Math.round(Math.max(...values) * 100);
  const target = Math.max(1, (maximum - minimum) / 4);
  const power = 10 ** Math.floor(Math.log10(target));
  const step = ([1, 2, 5, 10].find((n) => n * power >= target) ?? 10) * power;
  let low = Math.floor(minimum / step) * step;
  let high = Math.ceil(maximum / step) * step;
  if (low === high) {
    low -= step;
    high += step;
  }
  const ticks: number[] = [];
  for (let cents = low; cents <= high; cents += step) ticks.push(cents / 100);
  return {
    ticks,
    label: (n: number) => step < 100 ? euros(n) : integerEuro.format(n),
    y: (n: number) => 8 + 80 * (high - Math.round(n * 100)) / (high - low),
  };
}

export function ProjectionChart({ projection, safetyBuffer }: {
  projection: ProjectionRead; safetyBuffer: string;
}) {
  const gradient = useId();
  const selectId = useId();
  const [date, setDate] = useState("");
  const [detailOpen, setDetailOpen] = useState(false);
  const days = projection.daily_balances;
  const first = days[0];
  const last = days[days.length - 1];
  if (!first || !last) return <p>Proiezione non disponibile.</p>;

  const selected = days.find((d) => d.date === date) ?? first;
  const buffer = Number(safetyBuffer);
  const scale = buildScale([buffer, ...days.map((d) => Number(d.balance))]);
  const x = (index: number) => days.length === 1 ? 50 : 100 * index / (days.length - 1);
  const points = days.map((d, i) => `${x(i)},${scale.y(Number(d.balance))}`).join(" ");
  const critical = days.findIndex((d) => d.date === projection.critical_date);
  const middle = days[Math.floor((days.length - 1) / 2)];
  function selectDay(value: string) {
    setDate(value);
    setDetailOpen(true);
  }

  return (
    <section className={styles.chart} aria-label="Proiezione del saldo">
      <header className={styles.header}>
        <div>
          <h2>Proiezione del saldo</h2>
          <p>Saldo minimo <strong>{euros(projection.minimum_balance)}</strong>
            {" · "}Data critica <strong>{formatDay(projection.critical_date)}</strong></p>
        </div>
        <div className={styles.legend}>
          <span><i className={styles.sample} />Saldo previsto</span>
          <span><i className={styles.dashed} />Safety Buffer · {euros(buffer)}</span>
        </div>
      </header>

      <div className={styles.plot}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img"
          aria-label={`Saldo previsto dal ${formatDay(first.date)} al ${formatDay(last.date)}. La linea tratteggiata indica il Safety Buffer di ${euros(buffer)}.`}>
          <defs>
            <linearGradient id={gradient} x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="var(--primary)" stopOpacity=".22" />
              <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
            </linearGradient>
          </defs>
          {scale.ticks.map((tick) => <line key={tick} x1="0" x2="100"
            y1={scale.y(tick)} y2={scale.y(tick)} stroke="var(--border)" strokeWidth="1" vectorEffect="non-scaling-stroke" />)}
          {days.length > 1 && <polygon points={`0,100 ${points} 100,100`} fill={`url(#${gradient})`} />}
          <line x1="0" x2="100" y1={scale.y(buffer)} y2={scale.y(buffer)}
            stroke="var(--text-2)" strokeDasharray="5 5" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
          <polyline points={points} fill="none" stroke="var(--primary)" strokeWidth="2.25"
            strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
          {days.map((d, i) => {
            const left = i === 0 ? 0 : (x(i - 1) + x(i)) / 2;
            const right = i === days.length - 1 ? 100 : (x(i) + x(i + 1)) / 2;
            return <rect key={d.date} x={left} y="0" width={right - left} height="100"
              fill="transparent" onClick={() => selectDay(d.date)} />;
          })}
        </svg>
        {scale.ticks.map((tick) => <span className={styles.tick} key={tick}
          style={{ top: `${scale.y(tick)}%` }} aria-hidden="true">{scale.label(tick)}</span>)}
        {critical >= 0 && <span className={styles.minimum} style={{
          left: `${x(critical)}%`, top: `${scale.y(Number(projection.minimum_balance))}%`,
        }} aria-hidden="true"><span className={x(critical) > 50 ? styles.left : styles.right}>
          {formatDay(projection.critical_date).slice(0, 5)} · {euros(projection.minimum_balance)}
        </span></span>}
        <span className={styles.dot} aria-hidden="true" style={{
          left: `${x(days.indexOf(selected))}%`, top: `${scale.y(Number(selected.balance))}%`,
        }} />
      </div>
      <div className={styles.axis}>
        <time>{formatDay(first.date)}</time>
        {days.length > 2 && <time>{formatDay(middle.date)}</time>}
        {days.length > 1 && <time>{formatDay(last.date)}</time>}
      </div>
      <div className={styles.controls}>
        <label htmlFor={selectId}>Giorno della proiezione</label>
        <select id={selectId} value={selected.date} onChange={(e) => selectDay(e.target.value)}>
          {days.map((d) => <option key={d.date} value={d.date}>{formatDay(d.date)}</option>)}
        </select>
        <span aria-live="polite">Saldo previsto <strong>{euros(selected.balance)}</strong></span>
        <button type="button" aria-expanded={detailOpen} onClick={() => setDetailOpen(!detailOpen)}>
          {detailOpen ? "Nascondi movimenti" : "Mostra movimenti"}
        </button>
      </div>
      {detailOpen && <DayDetail key={`${selected.date.slice(0, 7)}-${last.date}`} date={selected.date} balance={selected.balance} />}
    </section>
  );
}
