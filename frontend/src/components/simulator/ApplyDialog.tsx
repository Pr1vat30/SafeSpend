"use client";

import { useState } from "react";

import { formatDate } from "@/components/transactions/format";
import { formatMoney } from "@/components/ui/money";
import { Modal } from "@/components/ui/Modal";
import ui from "@/components/ui/ui.module.css";

import type { Scenario } from "./scenarios";
import styles from "./simulator.module.css";

interface ApplyDialogProps {
  scenario: Scenario;
  busy: boolean;
  error: string | null;
  onConfirm: (name: string) => void;
  onCancel: () => void;
}

/** Confirmation of the chosen mode (UC_RF_PRE_3, steps 8-9): the expense needs a name. */
export function ApplyDialog({ scenario, busy, error, onConfirm, onCancel }: ApplyDialogProps) {
    const [name, setName] = useState("");
    const [nameError, setNameError] = useState<string | null>(null);
    const {option} = scenario;
    const perInstallment = option.mode === "installments";
    const amount = Number(perInstallment ? option.installment_amount : scenario.option.total_cost);

    function confirm() {
        const trimmed = name.trim();
        if (!trimmed) {
            setNameError("Dai un nome alla spesa");
            return;
        }
        setNameError(null);
        onConfirm(trimmed);
    }

    return (
        <Modal title={`Applica lo scenario ${scenario.letter}`} onClose={busy ? () => undefined : onCancel}>
            <dl className={styles.summary}>
                <div>
                    <dt>Modalità</dt>
                    <dd>{scenario.title}</dd>
                </div>
                <div>
                    <dt>{perInstallment ? "Prima rata" : "Data di pagamento"}</dt>
                    <dd className={styles.num}>{formatDate(option.payment_date)}</dd>
                </div>
                <div>
                    <dt>{perInstallment ? "Importo di ogni rata" : "Importo"}</dt>
                    <dd className={styles.num}>{formatMoney(amount)}</dd>
                </div>
                <div>
                    <dt>Costo totale</dt>
                    <dd className={styles.num}>{formatMoney(scenario.totalCost)}</dd>
                </div>
            </dl>

            <label className={ui.field}>
                <span className={ui.label}>Nome della spesa</span>
                <input
                    className={ui.input}
                    type="text"
                    maxLength={80}
                    placeholder="Es. Lavatrice nuova"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                />
            </label>

            {(nameError ?? error) && (
                <p className={ui.errorBox} role="alert">
                    {nameError ?? error}
                </p>
            )}

            <div className={ui.modalActions}>
                <button type="button" className={`${ui.button} ${ui.primary}`} onClick={confirm} disabled={busy}>
                    {busy ? "Salvataggio…" : "Conferma e applica"}
                </button>
                <button type="button" className={`${ui.button} ${ui.secondary}`} onClick={onCancel} disabled={busy}>
                    Annulla
                </button>
            </div>
        </Modal>
    );
}
