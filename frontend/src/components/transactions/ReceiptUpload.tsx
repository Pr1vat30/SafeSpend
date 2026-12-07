"use client";

import { useState, type ChangeEvent, type FormEvent } from "react";

import type { ReceiptData } from "@/services/transaction-service";

import { errorMessage, formatDecimal } from "./format";
import styles from "./transactions.module.css";

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
const ALLOWED_MIME_TYPES = new Set(["image/jpeg", "image/png", "application/pdf"]);
const ALLOWED_EXTENSION_RE = /\.(jpe?g|png|pdf)$/i;
const UNSUPPORTED_MESSAGE =
  "Formato non supportato: carica un'immagine JPG o PNG o un PDF di una pagina, massimo 10 MB";

interface ReceiptUploadProps {
  onExtract: (file: File) => Promise<ReceiptData>;
  onSuccess: (receipt: ReceiptData) => void;
  onCancel: () => void;
}

function validateFile(file: File): string | null {
  if (file.size === 0 || file.size > MAX_UPLOAD_BYTES) {
    return UNSUPPORTED_MESSAGE;
  }
  const hasAllowedMime = file.type !== "" && ALLOWED_MIME_TYPES.has(file.type);
  const hasAllowedExtension = ALLOWED_EXTENSION_RE.test(file.name);
  if (!hasAllowedMime && !hasAllowedExtension) {
    return UNSUPPORTED_MESSAGE;
  }
  return null;
}

export function ReceiptUpload({ onExtract, onSuccess, onCancel }: ReceiptUploadProps) {
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] ?? null;
    setFile(selected);
    setError(selected ? validateFile(selected) : null);
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!file) {
      setError("Seleziona un file JPG, PNG o PDF da analizzare");
      return;
    }
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const receipt = await onExtract(file);
      onSuccess(receipt);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <form className={styles.panel} onSubmit={(e) => void handleSubmit(e)} noValidate>
      <h2>Carica scontrino o fattura (OCR)</h2>
      <p className={styles.muted}>
        Carica un&apos;immagine JPG/PNG o un PDF di una pagina (massimo 10 MB). I dati estratti
        verranno mostrati in bozza prima del salvataggio.
      </p>
      <div className={styles.fields}>
        <label className={styles.field}>
          File scontrino o fattura
          <input
            type="file"
            accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
            onChange={handleFileChange}
            disabled={loading}
          />
        </label>
      </div>
      {file && !error && (
        <p className={styles.muted}>
          File selezionato: <strong>{file.name}</strong> ({formatDecimal(file.size / 1024)} KB)
        </p>
      )}
      {error && <p className={styles.error}>{error}</p>}
      <div className={styles.actions}>
        <button type="submit" className={styles.button} disabled={loading}>
          {loading ? "Analisi in corso…" : "Analizza scontrino"}
        </button>
        <button
          type="button"
          className={`${styles.button} ${styles.secondary}`}
          onClick={onCancel}
          disabled={loading}
        >
          Annulla
        </button>
      </div>
    </form>
  );
}
