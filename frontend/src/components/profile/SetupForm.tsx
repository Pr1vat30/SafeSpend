"use client";

/**
 * Initial setup at the first access (RF_AUT_5): current balance (first reconciliation, RF_SAL_1),
 * Safety Buffer (RF_CF_3), optional monthly estimate of the variable expenses (RF_PRE_1) and the
 * projection horizon (RF_CF_5). Until it is done STS and simulations are not available.
 */

import { useState, type FormEvent } from "react";

import styles from "@/components/auth/auth.module.css";
import { useAuth } from "@/components/layout/AuthProvider";
import { useSetupCompleted } from "@/components/layout/AppShell";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { parseMoney } from "@/components/ui/money";
import { ApiError } from "@/lib/api-client";
import { amountError } from "@/lib/validation";
import { profileService } from "@/services/profile-service";
import type { HorizonDays } from "@/types/profile";

import { HorizonField } from "./HorizonField";
import own from "./profile.module.css";

type Field = "balance" | "buffer" | "estimate";

export function SetupForm() {
  const { user, logout } = useAuth();
  const setupCompleted = useSetupCompleted();
  const [form, setForm] = useState({ balance: "", buffer: "", estimate: "" });
  const [horizon, setHorizon] = useState<HorizonDays>(30);
  const [touched, setTouched] = useState<Partial<Record<Field, boolean>>>({});
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const errors: Record<Field, string | null> = {
    balance: amountError(form.balance, { signed: true }),
    buffer: amountError(form.buffer),
    estimate: amountError(form.estimate, { optional: true }),
  };
  const valid = Object.values(errors).every((e) => e === null);
  const shown = (field: Field) => (touched[field] ? errors[field] : null);
  const set = (field: Field) => (event: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [field]: event.target.value }));
  const touch = (field: Field) => () => setTouched((t) => ({ ...t, [field]: true }));

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!valid || sending) return;
    setSending(true);
    setError(null);
    try {
      await profileService.setup({
        current_balance: parseMoney(form.balance, { signed: true }) as string,
        safety_buffer: parseMoney(form.buffer) as string,
        estimated_variable_expenses: form.estimate.trim() ? parseMoney(form.estimate) : null,
      });
      // 30 days is the default of the profile: change it only if another one was chosen.
      if (horizon !== 30) await profileService.update({ horizon_days: horizon });
      setupCompleted();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Configurazione non riuscita");
      setSending(false);
    }
  };

  return (
    <div className={styles.page}>
      <div className={`${styles.panel} ${styles.wide}`}>
        <p className={styles.brand}>SafeSpend</p>
        <Card>
          <h1 className={styles.title}>
            {user ? `Benvenuto, ${user.name}` : "Configurazione iniziale"}
          </h1>
          <p className={styles.subtitle}>
            Tre dati per calcolare quanto puoi spendere senza rischi. Potrai cambiarli dal profilo.
          </p>

          <form className={styles.form} onSubmit={onSubmit} noValidate>
            {error && <Alert tone="error">{error}</Alert>}

            <TextField
              label="Saldo attuale del conto (€)"
              name="current_balance"
              inputMode="decimal"
              placeholder="0,00"
              value={form.balance}
              onChange={set("balance")}
              onBlur={touch("balance")}
              error={shown("balance")}
              hint="Quello che vedi oggi sul conto. Se sei in rosso, scrivilo con il segno meno."
              required
            />
            <TextField
              label="Safety Buffer (€)"
              name="safety_buffer"
              inputMode="decimal"
              placeholder="0,00"
              value={form.buffer}
              onChange={set("buffer")}
              onBlur={touch("buffer")}
              error={shown("buffer")}
              hint="La cifra che vuoi tenere sempre da parte: non viene mai contata come spendibile."
              required
            />
            <TextField
              label="Spese variabili al mese (€, facoltativo)"
              name="estimated_variable_expenses"
              inputMode="decimal"
              placeholder="Es. 400,00"
              value={form.estimate}
              onChange={set("estimate")}
              onBlur={touch("estimate")}
              error={shown("estimate")}
              hint="Spesa, svago, carburante… Se non la sai, la stimeremo dalle tue transazioni."
            />
            <HorizonField value={horizon} onChange={setHorizon} disabled={sending} />

            <div className={own.actions}>
              <Button type="submit" block disabled={!valid || sending}>
                {sending ? "Salvataggio…" : "Inizia a usare SafeSpend"}
              </Button>
            </div>
          </form>
        </Card>
        <p className={styles.footer}>
          Non è il tuo account?{" "}
          <button type="button" className={own.linkButton} onClick={() => void logout()}>
            Esci
          </button>
        </p>
      </div>
    </div>
  );
}
