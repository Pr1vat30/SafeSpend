"use client";

/** Projection horizon: 30 (default), 60 or 90 days (RF_CF_5). */

import ui from "@/components/ui/ui.module.css";
import type { HorizonDays } from "@/types/profile";

import styles from "./profile.module.css";

const HORIZONS: HorizonDays[] = [30, 60, 90];

interface HorizonFieldProps {
  value: HorizonDays;
  onChange: (value: HorizonDays) => void;
  disabled?: boolean;
}

export function HorizonField({ value, onChange, disabled }: HorizonFieldProps) {
  return (
    <fieldset className={styles.fieldset} disabled={disabled}>
      <legend className={ui.label}>Orizzonte della proiezione</legend>
      <div className={ui.segmented}>
        {HORIZONS.map((days) => (
          <label key={days} className={ui.segment}>
            <input
              type="radio"
              name="horizon"
              value={days}
              checked={value === days}
              onChange={() => onChange(days)}
            />
            <span>{days} giorni</span>
          </label>
        ))}
      </div>
      <span className={ui.hint}>Fino a quando calcolare saldo previsto e Safe-to-Spend.</span>
    </fieldset>
  );
}
