import type { RecurringRule } from "@/services/planning-service";

import { formatDate, formatEuro } from "./format";
import { FREQUENCY_LABELS, RULE_STATUS_LABELS } from "./labels";
import { Badge } from "./ui";
import lists from "./lists.module.css";
import styles from "./planning.module.css";

interface RecurringRuleListProps {
  items: RecurringRule[];
  categoryNames: Map<number, string>;
  onEdit: (rule: RecurringRule) => void;
  onSuspend: (rule: RecurringRule) => void;
  onResume: (rule: RecurringRule) => void;
  onDelete: (rule: RecurringRule) => void;
}

export function RecurringRuleList({ items, categoryNames, onEdit, onSuspend, onResume, onDelete }: RecurringRuleListProps) {
  if (items.length === 0) {
    return <div className={`${lists.tableCard} ${lists.empty}`}>Nessuna voce ricorrente. Aggiungi la prima con “Nuova voce ricorrente”.</div>;
  }
  return (
    <div className={lists.tableCard}>
      <table className={lists.table}>
        <thead>
          <tr>
            <th>Voce</th>
            <th>Categoria</th>
            <th>Frequenza</th>
            <th>Dal</th>
            <th>Fino al</th>
            <th className={lists.right}>Importo</th>
            <th>Stato</th>
            <th className={lists.right}>Azioni</th>
          </tr>
        </thead>
        <tbody>
          {items.map((rule) => {
            // Rules created by a goal or an instalment plan are managed elsewhere (backend: 409).
            const managed = rule.id_goal !== null || rule.is_installment;
            const income = rule.type === "income";
            return (
              <tr key={rule.id_recurring_rule}>
                <td>
                  <div className={lists.rowTitle}>{rule.name}</div>
                  {managed && <div className={lists.rowSub}>Gestita da obiettivo o rate</div>}
                </td>
                <td>{categoryNames.get(rule.id_category) ?? "—"}</td>
                <td>{FREQUENCY_LABELS[rule.frequency]}</td>
                <td className={styles.mono}>{formatDate(rule.first_occurrence_date)}</td>
                <td className={styles.mono}>{rule.end_date ? formatDate(rule.end_date) : "—"}</td>
                <td className={`${lists.right} ${styles.mono} ${income ? styles.positive : styles.negative}`}>
                  {income ? "+" : "−"} {formatEuro(rule.amount)}
                </td>
                <td>
                  <Badge tone={rule.status === "active" ? "ok" : "neutral"}>{RULE_STATUS_LABELS[rule.status]}</Badge>
                </td>
                <td>
                  {!managed && (
                    <div className={lists.rowActions}>
                      {rule.status !== "terminated" && (
                        <>
                          <button type="button" className={`${styles.btn} ${styles.btnGhost} ${styles.btnSmall}`} onClick={() => onEdit(rule)}>
                            Modifica
                          </button>
                          {rule.status === "active" ? (
                            <button type="button" className={`${styles.btn} ${styles.btnGhost} ${styles.btnSmall}`} onClick={() => onSuspend(rule)}>
                              Sospendi
                            </button>
                          ) : (
                            <button type="button" className={`${styles.btn} ${styles.btnGhost} ${styles.btnSmall}`} onClick={() => onResume(rule)}>
                              Riattiva
                            </button>
                          )}
                        </>
                      )}
                      <button type="button" className={`${styles.btn} ${styles.btnGhost} ${styles.btnSmall}`} onClick={() => onDelete(rule)}>
                        Elimina
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
