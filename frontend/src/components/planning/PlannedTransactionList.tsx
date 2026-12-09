import type { PlannedStatus, PlannedTransaction } from "@/services/planning-service";

import { formatDate, formatEuro } from "./format";
import { PLANNED_STATUS_LABELS } from "./labels";
import { Badge } from "./ui";
import lists from "./lists.module.css";
import styles from "./planning.module.css";

interface PlannedTransactionListProps {
  items: PlannedTransaction[];
  categoryNames: Map<number, string>;
  onEdit: (planned: PlannedTransaction) => void;
  onCancel: (planned: PlannedTransaction) => void;
  onDelete: (planned: PlannedTransaction) => void;
}

const STATUS_TONE: Record<PlannedStatus, "primary" | "ok" | "neutral" | "warn"> = {
  planned: "primary",
  pending_confirmation: "warn",
  recorded: "ok",
  cancelled: "neutral",
};

export function PlannedTransactionList({ items, categoryNames, onEdit, onCancel, onDelete }: PlannedTransactionListProps) {
  if (items.length === 0) {
    return <div className={`${lists.tableCard} ${lists.empty}`}>Nessun movimento pianificato.</div>;
  }
  return (
    <div className={lists.tableCard}>
      <table className={lists.table}>
        <thead>
          <tr>
            <th>Data</th>
            <th>Movimento</th>
            <th>Categoria</th>
            <th className={lists.right}>Importo</th>
            <th>Stato</th>
            <th className={lists.right}>Azioni</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const income = item.type === "income";
            return (
              <tr key={item.id_planned_transaction}>
                <td className={styles.mono}>{formatDate(item.planned_date)}</td>
                <td>
                  <div className={lists.rowTitle}>{item.name}</div>
                  {item.description && <div className={lists.rowSub}>{item.description}</div>}
                </td>
                <td>{categoryNames.get(item.id_category) ?? "—"}</td>
                <td className={`${lists.right} ${styles.mono} ${income ? styles.positive : styles.negative}`}>
                  {income ? "+" : "−"} {formatEuro(item.amount)}
                </td>
                <td>
                  <Badge tone={STATUS_TONE[item.status]}>{PLANNED_STATUS_LABELS[item.status]}</Badge>
                </td>
                <td>
                  <div className={lists.rowActions}>
                    {item.status === "planned" && (
                      <>
                        <button type="button" className={`${styles.btn} ${styles.btnGhost} ${styles.btnSmall}`} onClick={() => onEdit(item)}>
                          Modifica
                        </button>
                        <button type="button" className={`${styles.btn} ${styles.btnGhost} ${styles.btnSmall}`} onClick={() => onCancel(item)}>
                          Annulla
                        </button>
                      </>
                    )}
                    {item.status !== "recorded" && (
                      <button type="button" className={`${styles.btn} ${styles.btnGhost} ${styles.btnSmall}`} onClick={() => onDelete(item)}>
                        Elimina
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
