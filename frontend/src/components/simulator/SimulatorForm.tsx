"use client";

import { useState, type FormEvent } from "react";

import { parseAmount } from "@/components/transactions/format";
import ui from "@/components/ui/ui.module.css";
import type { Category } from "@/services/transaction-service";
import { toInput } from "@/components/ui/money";
import type {
  AlternativesInput,
  SimulationContext,
  WhatIfInput,
} from "@/services/simulation-service";

import styles from "./simulator.module.css";

interface SimulatorFormProps {
  categories: Category[];
  context: SimulationContext;
  /** The expense of the What-if simulation just made (UC_RF_PRE_3, step 2). */
  initial?: WhatIfInput;
  submitting: boolean;
  serverError: string | null;
  onSubmit: (input: AlternativesInput) => void;
}

type PostponeMode = "none" | "income" | "date";

function addDays(iso: string, days: number): string {
    const date = new Date(`${iso}T12:00:00`);
    date.setDate(date.getDate() + days);
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${date.getFullYear()}-${month}-${day}`;
    }

    function parseTaeg(raw: string): string | null {
        const value = raw.trim().replace(",", ".");
        return /^\d{1,3}(\.\d{1,2})?$/.test(value) ? value : null;
    }

    /** Expense and parameters of the modes to compare (UC_RF_PRE_3, step 3). */
    export function SimulatorForm({
                                      categories,
                                      context,
                                      initial,
                                      submitting,
                                      serverError,
                                      onSubmit,
                                  }: SimulatorFormProps) {
        const [amount, setAmount] = useState(toInput(initial?.amount));
        const [date, setDate] = useState(initial?.expense_date ?? context.horizon_start);
        const [categoryId, setCategoryId] = useState<number | "">(initial?.id_category ?? "");
        const [postponeMode, setPostponeMode] = useState<PostponeMode>("income");
        const [postponeDate, setPostponeDate] = useState("");
        const [useInstallments, setUseInstallments] = useState(true);
        const [installments, setInstallments] = useState("3");
        const [taeg, setTaeg] = useState("0");
        const [error, setError] = useState<string | null>(null);

        const expenseCategories = categories.filter((c) => c.type === "expense" || c.type === "both");

        function handleSubmit(event: FormEvent) {
            event.preventDefault();
            const parsedAmount = parseAmount(amount);
            if (parsedAmount === null) {
                setError("Inserisci un importo maggiore di zero, con al massimo due decimali");
                return;
            }
            if (!date || date < context.horizon_start || date > context.horizon_end) {
                setError("La data deve essere compresa tra oggi e la fine dell'orizzonte");
                return;
            }
            if (categoryId === "") {
                setError("Seleziona una categoria di uscita");
                return;
            }
            if (postponeMode === "date" && (!postponeDate || postponeDate <= date)) {
                setError("La data di posticipo deve essere successiva alla data della spesa");
                return;
            }
            let parsedInstallments: number | null = null;
            let parsedTaeg: string | null = null;
            if (useInstallments) {
                parsedInstallments = Number(installments);
                parsedTaeg = parseTaeg(taeg);
                if (!Number.isInteger(parsedInstallments) || parsedInstallments < 2 || parsedInstallments > 24) {
                    setError("Il numero di rate deve essere compreso tra 2 e 24");
                    return;
                }
                if (parsedTaeg === null) {
                    setError("Il TAEG deve essere un numero maggiore o uguale a zero");
                    return;
                }
            }
            setError(null);
            onSubmit({
                amount: parsedAmount,
                expense_date: date,
                id_category: categoryId,
                postponed_date: postponeMode === "date" ? postponeDate : null,
                postpone_to_next_income: postponeMode === "income",
                installments: parsedInstallments,
                taeg: parsedTaeg,
            });
        }

        const shownError = error ?? serverError;

        return (
            <form className={`${ui.card} ${styles.form}`} onSubmit={handleSubmit} noValidate>
                <div className={styles.formHead}>
                    <h2>Confronta alternative</h2>
                    <p className={ui.muted}>
                        La stessa spesa pagata subito, più avanti o a rate. Nessun dato viene salvato finché
                        non applichi uno scenario.
                    </p>
                </div>

                <div className={styles.formGrid}>
                    <label className={ui.field}>
                        <span className={ui.label}>Importo (€)</span>
                        <input
                            className={ui.input}
                            type="text"
                            inputMode="decimal"
                            placeholder="0,00"
                            value={amount}
                            onChange={(e) => setAmount(e.target.value)}
                        />
                    </label>
                    <label className={ui.field}>
                        <span className={ui.label}>Data della spesa</span>
                        <input
                            className={ui.input}
                            type="date"
                            min={context.horizon_start}
                            max={context.horizon_end}
                            value={date}
                            onChange={(e) => setDate(e.target.value)}
                        />
                    </label>
                    <label className={ui.field}>
                        <span className={ui.label}>Categoria</span>
                        <select
                            className={ui.select}
                            value={categoryId}
                            onChange={(e) => setCategoryId(e.target.value === "" ? "" : Number(e.target.value))}
                        >
                            <option value="">Seleziona…</option>
                            {expenseCategories.map((category) => (
                                <option key={category.id_category} value={category.id_category}>
                                    {category.name}
                                </option>
                            ))}
                        </select>
                    </label>
                </div>

                <div className={styles.formGrid}>
                    <fieldset className={styles.fieldset}>
                        <legend className={ui.label}>Posticipo</legend>
                        <div className={ui.segmented}>
                            {(
                                [
                                    ["none", "Nessuno"],
                                    ["income", "Prossimo incasso"],
                                    ["date", "A una data"],
                                ] as const
                            ).map(([value, label]) => (
                                <label key={value} className={ui.segment}>
                                    <input
                                        type="radio"
                                        name="postpone"
                                        value={value}
                                        checked={postponeMode === value}
                                        onChange={() => setPostponeMode(value)}
                                    />
                                    <span>{label}</span>
                                </label>
                            ))}
                        </div>
                        {postponeMode === "date" && (
                            <input
                                className={ui.input}
                                type="date"
                                aria-label="Data di posticipo"
                                min={addDays(date || context.horizon_start, 1)}
                                value={postponeDate}
                                onChange={(e) => setPostponeDate(e.target.value)}
                            />
                        )}
                    </fieldset>

                    <fieldset className={`${styles.fieldset} ${styles.span2}`}>
                        <legend className={ui.label}>Pagamento a rate</legend>
                        <div className={styles.installmentRow}>
                            <div className={ui.segmented}>
                                {(
                                    [
                                        [false, "Nessuna"],
                                        [true, "A rate"],
                                    ] as const
                                ).map(([value, label]) => (
                                    <label key={label} className={ui.segment}>
                                        <input
                                            type="radio"
                                            name="installments"
                                            checked={useInstallments === value}
                                            onChange={() => setUseInstallments(value)}
                                        />
                                        <span>{label}</span>
                                    </label>
                                ))}
                            </div>
                            {useInstallments && (
                                <>
                                    <label className={ui.field}>
                                        <span className={ui.hint}>Numero di rate (2–24)</span>
                                        <input
                                            className={ui.input}
                                            type="number"
                                            min={2}
                                            max={24}
                                            inputMode="numeric"
                                            value={installments}
                                            onChange={(e) => setInstallments(e.target.value)}
                                        />
                                    </label>
                                    <label className={ui.field}>
                                        <span className={ui.hint}>TAEG annuo (%)</span>
                                        <input
                                            className={ui.input}
                                            type="text"
                                            inputMode="decimal"
                                            value={taeg}
                                            onChange={(e) => setTaeg(e.target.value)}
                                        />
                                    </label>
                                </>
                            )}
                        </div>
                    </fieldset>
                </div>

                {shownError && (
                    <p className={ui.errorBox} role="alert">
                        {shownError}
                    </p>
                )}

                <div className={styles.formActions}>
                    <button type="submit" className={`${ui.button} ${ui.primary}`} disabled={submitting}>
                        {submitting ? "Calcolo in corso…" : "Confronta scenari"}
                    </button>
                    <p className={styles.disclaimer}>{context.disclaimer}</p>
                </div>
            </form>
        );

}