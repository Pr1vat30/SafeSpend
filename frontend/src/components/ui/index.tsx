"use client";

/**
 * Shared UI components (DESIGN.md). Import them from "@/components/ui" in any module:
 *
 *   import { Button, TextField, Checkbox, Alert, Card } from "@/components/ui";
 */

import { useId, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode } from "react";

import styles from "./ui.module.css";

const cx = (...names: (string | false | null | undefined)[]) => names.filter(Boolean).join(" ");

// ---- Button -------------------------------------------------------------------------------

type ButtonVariant = "primary" | "secondary" | "ghost";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  block?: boolean;
}

/** Primary = solid violet, secondary = border, ghost = text only (DESIGN.md). */
export function Button({ variant = "primary", block, className, ...props }: ButtonProps) {
  return (
    <button
      type="button"
      {...props}
      className={cx(styles.button, styles[variant], block && styles.block, className)}
    />
  );
}

// ---- Text field ---------------------------------------------------------------------------

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  /** Shown under the field when not null (and only once the field has been touched). */
  error?: string | null;
  hint?: string;
}

/** Labelled input with the error next to the field (RNF_USA_4, RNF_USA_5). */
export function TextField({ label, error, hint, id, className, ...props }: TextFieldProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const messageId = `${inputId}-message`;
  return (
    <div className={cx(styles.field, className)}>
      <label htmlFor={inputId} className={styles.label}>
        {label}
      </label>
      <input
        id={inputId}
        className={cx(styles.input, error && styles.inputInvalid)}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? messageId : undefined}
        {...props}
      />
      {error ? (
        <p id={messageId} className={styles.error}>
          {error}
        </p>
      ) : (
        hint && (
          <span id={messageId} className={styles.hint}>
            {hint}
          </span>
        )
      )}
    </div>
  );
}

// ---- Checkbox -----------------------------------------------------------------------------

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  children: ReactNode;
  error?: string | null;
}

export function Checkbox({ children, error, id, ...props }: CheckboxProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  return (
    <div className={styles.field}>
      <label htmlFor={inputId} className={styles.checkboxRow}>
        <input
          id={inputId}
          type="checkbox"
          className={styles.checkbox}
          aria-invalid={error ? true : undefined}
          {...props}
        />
        <span>{children}</span>
      </label>
      {error && <p className={styles.error}>{error}</p>}
    </div>
  );
}

// ---- Alert --------------------------------------------------------------------------------

type AlertTone = "error" | "success" | "info";
const ALERT_CLASS: Record<AlertTone, string> = {
  error: styles.alertError,
  success: styles.alertSuccess,
  info: styles.alertInfo,
};

export function Alert({ tone = "info", children }: { tone?: AlertTone; children: ReactNode }) {
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cx(styles.alert, ALERT_CLASS[tone])}>
      {children}
    </div>
  );
}

// ---- Card ---------------------------------------------------------------------------------

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <section className={cx(styles.card, className)}>{children}</section>;
}
