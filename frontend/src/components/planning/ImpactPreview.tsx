import type { RulePreview } from "@/services/planning-service";

import { formatDayMonth, formatEuro } from "./format";
import { riskTone } from "./labels";
import { Modal } from "./dialog";
import { Badge } from "./ui";
import forms from "./forms.module.css";
import styles from "./planning.module.css";

interface ImpactPreviewProps {
  preview: RulePreview;
  busy: boolean;
  error: string | null;
  onConfirm: () => void;
  onEdit: () => void;
}

/**
 * Step 5 of UC_RF_CF_2: STS and risk level before and after the rule. When the level becomes
 * Attenzione or Critico (5.a2) it shows the Critical Date and asks to confirm anyway.
 */
export function ImpactPreview({ preview, busy, error, onConfirm, onEdit }: ImpactPreviewProps) {
  const risky = preview.needs_confirmation;
  const critical = preview.risk_level_after === "Critico";
  return (
    <Modal title="Impatto sul tuo Safe-to-Spend" onClose={onEdit}>
      <div className={forms.impact}>
        <div className={forms.impactGrid}>
          <div className={forms.impactCell}>
            <div className={`${styles.statLabel} ${styles.mono}`}>Prima</div>
            <div className={styles.statValue}>{formatEuro(preview.safe_to_spend_before)}</div>
            <Badge tone={riskTone(preview.risk_level_before)}>{preview.risk_level_before}</Badge>
          </div>
          <div className={forms.impactCell}>
            <div className={`${styles.statLabel} ${styles.mono}`}>Dopo</div>
            <div className={styles.statValue}>{formatEuro(preview.safe_to_spend_after)}</div>
            <Badge tone={riskTone(preview.risk_level_after)}>{preview.risk_level_after}</Badge>
          </div>
        </div>
        <p className={styles.statHint}>
          Saldo minimo previsto con la nuova voce: {formatEuro(preview.minimum_balance_after)}
        </p>
        {risky && (
          <p className={`${forms.warning} ${critical ? forms.warningCritical : ""}`} role="alert">
            Questa voce porta il saldo sotto il Safety Buffer il {formatDayMonth(preview.critical_date_after)}
          </p>
        )}
        {error && (
          <p className={styles.errorBox} role="alert">
            {error}
          </p>
        )}
        <div className={forms.dialogActions}>
          <button type="button" className={`${styles.btn} ${styles.btnSecondary}`} onClick={onEdit} disabled={busy}>
            Modifica i dati
          </button>
          <button type="button" className={styles.btn} onClick={onConfirm} disabled={busy}>
            {risky ? "Conferma comunque" : "Conferma e salva"}
          </button>
        </div>
      </div>
    </Modal>
  );
}
