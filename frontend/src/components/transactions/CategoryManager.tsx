"use client";

import { useId, useState, type FormEvent } from "react";

import {
  transactionService,
  type Category,
  type CategoryType,
} from "@/services/transaction-service";

import { ConfirmDialog } from "./ConfirmDialog";
import { CATEGORY_TYPE_LABELS, errorMessage } from "./format";
import styles from "./transactions.module.css";

interface CategoryManagerProps {
  categories: Category[];
  /** Called after every successful change so the parent reloads the list. */
  onChanged: () => void;
}

export function CategoryManager({ categories, onChanged }: CategoryManagerProps) {
  const baseId = useId();
  const [name, setName] = useState("");
  const [createTouched, setCreateTouched] = useState(false);
  const [createSubmitted, setCreateSubmitted] = useState(false);
  const [type, setType] = useState<CategoryType>("expense");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingName, setEditingName] = useState("");
  const [renameTouched, setRenameTouched] = useState(false);
  const [renameSubmitted, setRenameSubmitted] = useState(false);
  const [deleting, setDeleting] = useState<Category | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const rawCreateNameError = name.trim() === "" ? "Il nome della categoria è obbligatorio" : null;
  const isCreateValid = rawCreateNameError === null;
  const createNameError = createTouched || createSubmitted ? rawCreateNameError : null;

  const rawRenameError =
    editingName.trim() === "" ? "Il nome della categoria è obbligatorio" : null;
  const isRenameValid = rawRenameError === null;
  const renameError = renameTouched || renameSubmitted ? rawRenameError : null;

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      onChanged();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  function handleCreate(event: FormEvent) {
    event.preventDefault();
    setCreateSubmitted(true);
    if (!isCreateValid) return;
    void run(async () => {
      await transactionService.createCategory(name.trim(), type);
      setName("");
      setCreateTouched(false);
      setCreateSubmitted(false);
    });
  }

  function handleRename(category: Category) {
    setRenameSubmitted(true);
    if (!isRenameValid) return;
    void run(async () => {
      await transactionService.renameCategory(category.id_category, editingName.trim());
      setEditingId(null);
      setRenameTouched(false);
      setRenameSubmitted(false);
    });
  }

  function handleDelete(category: Category) {
    // Close the dialog first: if the backend refuses (category still in use), the error shows.
    setDeleting(null);
    void run(async () => {
      const result = await transactionService.removeCategory(category.id_category);
      setNotice(
        `Categoria eliminata. Transazioni riassegnate a «Altro»: ${result.reassigned_transactions}.`,
      );
    });
  }

  return (
    <div>
      <form className={styles.panel} onSubmit={handleCreate} noValidate>
        <h2>Nuova categoria</h2>
        <div className={styles.fields}>
          <label className={styles.field}>
            Nome
            <input
              type="text"
              value={name}
              maxLength={100}
              aria-invalid={createNameError !== null}
              aria-describedby={createNameError ? `${baseId}-create-name-error` : undefined}
              onChange={(e) => {
                setName(e.target.value);
                if (!createTouched) setCreateTouched(true);
              }}
              onBlur={() => setCreateTouched(true)}
            />
            {createNameError && (
              <span id={`${baseId}-create-name-error`} className={styles.error} role="alert">
                {createNameError}
              </span>
            )}
          </label>
          <label className={styles.field}>
            Tipologia
            <select value={type} onChange={(e) => setType(e.target.value as CategoryType)}>
              <option value="expense">{CATEGORY_TYPE_LABELS.expense}</option>
              <option value="income">{CATEGORY_TYPE_LABELS.income}</option>
              <option value="both">{CATEGORY_TYPE_LABELS.both}</option>
            </select>
          </label>
        </div>
        <div className={styles.actions}>
          <button type="submit" className={styles.button} disabled={busy || !isCreateValid}>
            Crea categoria
          </button>
        </div>
      </form>

      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className={styles.income} role="status">
          {notice}
        </p>
      )}

      <div className={styles.panel}>
        <ul className={styles.list}>
          {categories.map((category) => (
            <li key={category.id_category} className={styles.listItem}>
              {editingId === category.id_category ? (
                <div className={styles.field}>
                  <div className={styles.inline}>
                    <input
                      type="text"
                      value={editingName}
                      maxLength={100}
                      aria-label="Nuovo nome"
                      aria-invalid={renameError !== null}
                      aria-describedby={renameError ? `${baseId}-rename-name-error` : undefined}
                      onChange={(e) => {
                        setEditingName(e.target.value);
                        if (!renameTouched) setRenameTouched(true);
                      }}
                      onBlur={() => setRenameTouched(true)}
                    />
                    <button
                      type="button"
                      className={styles.button}
                      disabled={busy || !isRenameValid}
                      onClick={() => handleRename(category)}
                    >
                      Salva
                    </button>
                    <button
                      type="button"
                      className={`${styles.button} ${styles.secondary}`}
                      onClick={() => {
                        setEditingId(null);
                        setRenameTouched(false);
                        setRenameSubmitted(false);
                      }}
                    >
                      Annulla
                    </button>
                  </div>
                  {renameError && (
                    <span id={`${baseId}-rename-name-error`} className={styles.error} role="alert">
                      {renameError}
                    </span>
                  )}
                </div>
              ) : (
                <>
                  <span>
                    {category.name}{" "}
                    <span className={styles.muted}>
                      · {CATEGORY_TYPE_LABELS[category.type]}
                      {category.is_default ? " · predefinita" : ""}
                    </span>
                  </span>
                  {!category.is_default && (
                    <div className={styles.inline}>
                      <button
                        type="button"
                        className={`${styles.button} ${styles.secondary}`}
                        onClick={() => {
                          setEditingId(category.id_category);
                          setEditingName(category.name);
                          setRenameTouched(false);
                          setRenameSubmitted(false);
                        }}
                      >
                        Rinomina
                      </button>
                      <button
                        type="button"
                        className={`${styles.button} ${styles.danger}`}
                        onClick={() => setDeleting(category)}
                      >
                        Elimina
                      </button>
                    </div>
                  )}
                </>
              )}
            </li>
          ))}
        </ul>
      </div>

      {deleting && (
        <ConfirmDialog
          title="Eliminare la categoria?"
          message={`Le transazioni di «${deleting.name}» non verranno cancellate: saranno spostate nella categoria «Altro».`}
          confirmLabel="Elimina categoria"
          busy={busy}
          onConfirm={() => handleDelete(deleting)}
          onCancel={() => setDeleting(null)}
        />
      )}
    </div>
  );
}
