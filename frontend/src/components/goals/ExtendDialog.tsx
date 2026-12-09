"use client";

import { useState } from "react";

import { todayIso } from "@/components/transactions/format";
import { Modal } from "@/components/ui/Modal";
import ui from "@/components/ui/ui.module.css";
import type { Goal } from "@/services/goal-service";

interface ExtendDialogProps {
  goal: Goal;
  busy: boolean;
  error: string | null;
  onConfirm: (newDeadline: string) => void;
  onCancel: () => void;
}

function nextDay(iso: string): string {
  const date = new Date(`${iso}T12:00:00`);
  date.setDate(date.getDate() + 1);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

/** RF_OBI_2: new deadline of an expired goal; the accruals resume once it is saved. */
export function ExtendDialog({
  goal,
  busy,
  error,
  onConfirm,
  onCancel,
}: ExtendDialogProps) {
  const [today] = useState(todayIso);
  const earliest = nextDay(goal.deadline > today ? goal.deadline : today);
  const [value, setValue] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  function confirm() {
    if (!value || value < earliest) {
      setLocalError(
        "La nuova scadenza deve essere successiva alla scadenza attuale e a oggi",
      );
      return;
    }
    setLocalError(null);
    onConfirm(value);
  }

  return (
    <Modal
      title="Proroga la scadenza"
      onClose={busy ? () => undefined : onCancel}
    >
      <p className={ui.modalText}>
        «{goal.name}» è scaduto. Con una nuova scadenza gli accantonamenti
        riprendono.
      </p>
      <label className={ui.field}>
        <span className={ui.label}>Nuova scadenza</span>
        <input
          className={ui.input}
          type="date"
          min={earliest}
          value={value}
          onChange={(e) => setValue(e.target.value)}
        />
      </label>
      {(localError ?? error) && (
        <p className={ui.errorBox} role="alert">
          {localError ?? error}
        </p>
      )}
      <div className={ui.modalActions}>
        <button
          type="button"
          className={`${ui.button} ${ui.primary}`}
          onClick={confirm}
          disabled={busy}
        >
          {busy ? "Salvataggio…" : "Proroga"}
        </button>
        <button
          type="button"
          className={`${ui.button} ${ui.secondary}`}
          onClick={onCancel}
          disabled={busy}
        >
          Annulla
        </button>
      </div>
    </Modal>
  );
}
