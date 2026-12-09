"use client";

import { useEffect, type ReactNode } from "react";

import forms from "./forms.module.css";
import styles from "./planning.module.css";

interface ModalProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
}

/** Dialog over the page; Esc closes it. */
export function Modal({ title, onClose, children }: ModalProps) {
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className={forms.overlay}>
      <div className={forms.dialog} role="dialog" aria-modal="true" aria-label={title}>
        <h2 className={forms.dialogTitle}>{title}</h2>
        {children}
      </div>
    </div>
  );
}

interface ConfirmDialogProps {
  title: string;
  message: string;
  confirmLabel: string;
  busy: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({ title, message, confirmLabel, busy, onConfirm, onCancel }: ConfirmDialogProps) {
  return (
    <Modal title={title} onClose={onCancel}>
      <p className={styles.muted}>{message}</p>
      <div className={forms.dialogActions}>
        <button type="button" className={`${styles.btn} ${styles.btnSecondary}`} onClick={onCancel} disabled={busy}>
          Annulla
        </button>
        <button type="button" className={`${styles.btn} ${styles.btnDanger}`} onClick={onConfirm} disabled={busy}>
          {confirmLabel}
        </button>
      </div>
    </Modal>
  );
}

interface FieldProps {
  label: string;
  error?: string;
  full?: boolean;
  children: ReactNode;
}

/** Label + control + message next to the field (UC_RF_CF_2, step 4.a2). */
export function Field({ label, error, full, children }: FieldProps) {
  const classes = [forms.field, error ? forms.fieldInvalid : "", full ? forms.fieldFull : ""].join(" ");
  return (
    <label className={classes}>
      {label}
      {children}
      {error && (
        <span className={forms.fieldError} role="alert">
          {error}
        </span>
      )}
    </label>
  );
}
