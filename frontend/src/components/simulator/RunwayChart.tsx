"use client";

import { useId, useState, type KeyboardEvent, type PointerEvent } from "react";

import { formatDate } from "@/components/transactions/format";
import { integer } from "@/components/ui/money";

import { shortDate } from "./scenarios";
import styles from "./simulator.module.css";

export interface ChartSeries {
  key: string;
  label: string;
  color: string;
  balances: number[];
  /** The series drawn with a soft area fill (the one that holds up best). */
  highlight?: boolean;
}

interface RunwayChartProps {
  dates: string[];
  series: ChartSeries[];
  buffer: number;
  euro: (amount: number) => string;
}

const W = 900;
const H = 320;
const PAD = { left: 68, right: 16, top: 16, bottom: 34 };

function niceStep(raw: number): number {
  const power = 10 ** Math.floor(Math.log10(raw));
  const fraction = raw / power;
  const nice = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
  return nice * power;
}

/** Projected daily balance of every scenario against the Safety Buffer threshold. */
export function RunwayChart({ dates, series, buffer, euro }: RunwayChartProps) {
    const gradientId = useId();
    const [hover, setHover] = useState<number | null>(null);
    const count = dates.length;
    if (count < 2 || series.length === 0) return null;

    const all = series.flatMap((s) => s.balances);
    const low = Math.min(buffer, ...all);
    const high = Math.max(buffer, ...all);
    const step = niceStep(Math.max(high - low, 1) / 4);
    const yMin = Math.floor(low / step) * step;
    const yMax = Math.ceil(high / step) * step;
    const ticks: number[] = [];
    for (let value = yMin; value <= yMax + step / 2; value += step) ticks.push(value);

    const innerW = W - PAD.left - PAD.right;
    const innerH = H - PAD.top - PAD.bottom;
    const x = (index: number) => PAD.left + (index / (count - 1)) * innerW;
    const y = (value: number) => PAD.top + (1 - (value - yMin) / (yMax - yMin || 1)) * innerH;
    const line = (balances: number[]) =>

        balances.map((value, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(value).toFixed(1)}`).join(" ");

    const xTickIndexes = Array.from(new Set([0, 1, 2, 3, 4, 5].map((n) => Math.round((n / 5) * (count - 1)))));

    function indexFromPointer(event: PointerEvent<HTMLDivElement>) {
        const box = event.currentTarget.getBoundingClientRect();
        const svgX = ((event.clientX - box.left) / box.width) * W;
        const ratio = (svgX - PAD.left) / innerW;
        setHover(Math.max(0, Math.min(count - 1, Math.round(ratio * (count - 1)))));
    }

    function handleKey(event: KeyboardEvent<HTMLDivElement>) {
        if (event.key === "ArrowRight") {
            event.preventDefault();
            setHover((h) => Math.min(count - 1, (h ?? -1) + 1));
        } else if (event.key === "ArrowLeft") {
            event.preventDefault();
            setHover((h) => Math.max(0, (h ?? 1) - 1));
        } else if (event.key === "Escape") {
            setHover(null);
        }
    }

    const summary = series
        .map((s) => `${s.label}: saldo minimo ${euro(Math.min(...s.balances))}`)
        .join(". ");

    return (
        <div className={styles.chartScroll}>
            <div
                className={styles.chart}
                role="group"
                tabIndex={0}
                aria-label={`Proiezione del saldo a ${count - 1} giorni. ${summary}. Usa le frecce per leggere i valori giorno per giorno.`}
                onPointerMove={indexFromPointer}
                onPointerLeave={() => setHover(null)}
                onKeyDown={handleKey}
                onBlur={() => setHover(null)}
            >
                <svg viewBox={`0 0 ${W} ${H}`} className={styles.chartSvg} aria-hidden="true">
                    <defs>
                        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor="#a78bfa" stopOpacity="0.28"/>
                            <stop offset="100%" stopColor="#a78bfa" stopOpacity="0"/>
                        </linearGradient>
                    </defs>

                    {ticks.map((tick) => (
                        <g key={tick}>
                            <line x1={PAD.left} x2={W - PAD.right} y1={y(tick)} y2={y(tick)} stroke="#1e1e23"/>
                            <text x={PAD.left - 10} y={y(tick) + 4} textAnchor="end" className={styles.axisText}>
                                € {integer.format(tick)}
                            </text>
                        </g>
                    ))}

                    {xTickIndexes.map((index) => (
                        <text
                            key={index}
                            x={x(index)}
                            y={H - 10}
                            textAnchor={index === 0 ? "start" : index === count - 1 ? "end" : "middle"}
                            className={styles.axisText}
                        >
                            {index === 0 ? "Oggi" : shortDate(dates[index])}
                        </text>
                    ))}

                    <line x1={x(0)} x2={x(0)} y1={PAD.top} y2={H - PAD.bottom} stroke="#3f3f46" strokeDasharray="2 4"/>

                    {series
                        .filter((s) => s.highlight)
                        .map((s) => (
                            <path
                                key={`area-${s.key}`}
                                d={`${line(s.balances)} L${x(count - 1)},${y(yMin)} L${x(0)},${y(yMin)} Z`}
                                fill={`url(#${gradientId})`}
                            />
                        ))}

                    <line
                        x1={PAD.left}
                        x2={W - PAD.right}
                        y1={y(buffer)}
                        y2={y(buffer)}
                        stroke="#ef4444"
                        strokeWidth="1.5"
                        strokeDasharray="6 4"
                    />
                    <text x={W - PAD.right - 8} y={y(buffer) - 6} textAnchor="end" className={styles.thresholdText}>
                        Soglia Safety Buffer: {euro(buffer)}
                    </text>

                    {series.map((s) => (
                        <path
                            key={s.key}
                            d={line(s.balances)}
                            fill="none"
                            stroke={s.color}
                            strokeWidth="2"
                            strokeLinejoin="round"
                        />
                    ))}

                    {series.map((s) => {
                        const lowest = s.balances.indexOf(Math.min(...s.balances));
                        return (
                            <circle
                                key={`min-${s.key}`}
                                cx={x(lowest)}
                                cy={y(s.balances[lowest])}
                                r="4.5"
                                fill={s.color}
                                stroke="#09090b"
                                strokeWidth="2"
                            />
                        );
                    })}

                    {hover !== null && (
                        <g>
                            <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={H - PAD.bottom} stroke="#52525b"/>
                            {series.map((s) => (
                                <circle
                                    key={`hover-${s.key}`}
                                    cx={x(hover)}
                                    cy={y(s.balances[hover])}
                                    r="3.5"
                                    fill={s.color}
                                    stroke="#09090b"
                                    strokeWidth="1.5"
                                />
                            ))}
                        </g>
                    )}
                </svg>

                {hover !== null && (
                    <div
                        className={styles.tooltip}
                        style={{
                            left: `${(x(hover) / W) * 100}%`,
                            transform: hover > count * 0.6 ? "translateX(calc(-100% - 12px))" : "translateX(12px)",
                        }}
                        aria-live="polite"
                    >
                        <p className={styles.tooltipDate}>
                            {hover === 0 ? "Oggi" : formatDate(dates[hover])}
                        </p>
                        {series.map((s) => (
                            <p key={s.key} className={styles.tooltipRow}>
                                <span className={styles.swatch} style={{background: s.color}} aria-hidden="true"/>
                                <span>{s.label.split(" (")[0]}</span>
                                <strong>{euro(s.balances[hover])}</strong>
                            </p>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}