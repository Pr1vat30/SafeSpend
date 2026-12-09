"use client";

/**
 * Financial profile (UI_RC_6): account data, Safety Buffer (RF_CF_3), estimate of the variable
 * expenses (RF_PRE_1), horizon (RF_CF_5), consent to the AI assistant (RNF_PV_2), CSV export
 * (RNF_PV_3) and account deletion (RF_AUT_4).
 */

import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "@/components/layout/AuthProvider";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { Modal } from "@/components/ui/Modal";
import { formatDay, parseMoney, toInput } from "@/components/ui/money";
import ui from "@/components/ui/ui.module.css";
import { ApiError } from "@/lib/api-client";
import { amountError, requiredError } from "@/lib/validation";
import { profileService } from "@/services/profile-service";
import type { HorizonDays, Profile, ProfileUpdateInput } from "@/types/profile";

import { HorizonField } from "./HorizonField";
import styles from "./profile.module.css";

const message = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);

export function ProfileView() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    profileService
      .get()
      .then((p) => active && setProfile(p))
      .catch((err: unknown) => active && setLoadError(message(err, "Profilo non disponibile")));
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}>Profilo finanziario</h1>
        <p className={styles.sub}>
          I parametri usati per calcolare proiezione e Safe-to-Spend, il consenso all&apos;assistente
          e i tuoi dati.
        </p>
      </header>

      {loadError && <Alert tone="error">{loadError}</Alert>}
      {!profile && !loadError && <p className={ui.muted}>Caricamento…</p>}

      {profile && (
        <>
          <AccountCard profile={profile} />
          <FinancialCard profile={profile} onSaved={setProfile} />
          <AssistantCard profile={profile} onSaved={setProfile} />
          <DataCard />
        </>
      )}
    </div>
  );
}

// ---- Account --------------------------------------------------------------------------------

function AccountCard({ profile }: { profile: Profile }) {
  const { user } = profile;
  return (
    <Card>
      <h2 className={styles.cardTitle}>Account</h2>
      <dl className={styles.facts}>
        <div>
          <dt>Nome e cognome</dt>
          <dd>
            {user.name} {user.surname}
          </dd>
        </div>
        <div>
          <dt>Email</dt>
          <dd>{user.email}</dd>
        </div>
        <div>
          <dt>Iscritto dal</dt>
          <dd>{formatDay(user.created_at.slice(0, 10))}</dd>
        </div>
      </dl>
    </Card>
  );
}

// ---- Financial parameters (RF_CF_3, RF_PRE_1, RF_CF_5) ----------------------------------------

type FinancialField = "buffer" | "estimate";

function FinancialCard({ profile, onSaved }: { profile: Profile; onSaved: (p: Profile) => void }) {
  const saved = profile.financial_profile;
  const [form, setForm] = useState({
    buffer: toInput(saved.safety_buffer),
    estimate: toInput(saved.estimated_variable_expenses),
  });
  const [horizon, setHorizon] = useState<HorizonDays>(saved.horizon_days);
  const [touched, setTouched] = useState<Partial<Record<FinancialField, boolean>>>({});
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  /** RF_CF_3: the server answered 409, the user has to confirm the zero STS. */
  const [zeroSts, setZeroSts] = useState<string | null>(null);

  const errors: Record<FinancialField, string | null> = {
    buffer: amountError(form.buffer),
    estimate: amountError(form.estimate, { optional: true }),
  };
  const valid = !errors.buffer && !errors.estimate;

  // Only the fields that changed are sent (PATCH /profile).
  const changes: ProfileUpdateInput = {};
  const buffer = parseMoney(form.buffer);
  const estimate = form.estimate.trim() ? parseMoney(form.estimate) : null;
  if (buffer !== null && Number(buffer) !== Number(saved.safety_buffer)) {
    changes.safety_buffer = buffer;
  }
  const savedEstimate = saved.estimated_variable_expenses;
  if (
    (estimate === null) !== (savedEstimate === null) ||
    (estimate !== null && Number(estimate) !== Number(savedEstimate))
  ) {
    changes.estimated_variable_expenses = estimate;
  }
  if (horizon !== saved.horizon_days) changes.horizon_days = horizon;
  const dirty = Object.keys(changes).length > 0;

  const edit = (field: FinancialField) => (event: { target: { value: string } }) => {
    setForm((f) => ({ ...f, [field]: event.target.value }));
    setDone(false);
    setZeroSts(null);
  };

  const save = async (confirmZeroSts: boolean) => {
    setSending(true);
    setError(null);
    try {
      const updated = await profileService.update({ ...changes, confirm_zero_sts: confirmZeroSts });
      onSaved(updated);
      setZeroSts(null);
      setDone(true);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) setZeroSts(err.message);
      else setError(message(err, "Salvataggio non riuscito"));
    } finally {
      setSending(false);
    }
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (valid && dirty && !sending) void save(false);
  };

  return (
    <Card>
      <h2 className={styles.cardTitle}>Parametri di calcolo</h2>
      <p className={styles.cardSub}>
        Dopo il salvataggio Safe-to-Spend e proiezione vengono ricalcolati.
      </p>
      <form className={styles.form} onSubmit={onSubmit} noValidate>
        {error && <Alert tone="error">{error}</Alert>}
        {done && !dirty && <Alert tone="success">Profilo aggiornato.</Alert>}

        <div className={styles.row}>
          <TextField
            label="Safety Buffer (€)"
            name="safety_buffer"
            inputMode="decimal"
            value={form.buffer}
            onChange={edit("buffer")}
            onBlur={() => setTouched((t) => ({ ...t, buffer: true }))}
            error={touched.buffer ? errors.buffer : null}
            hint="La cifra da tenere sempre da parte."
            required
          />
          <TextField
            label="Spese variabili al mese (€)"
            name="estimated_variable_expenses"
            inputMode="decimal"
            placeholder="Stimate dalle transazioni"
            value={form.estimate}
            onChange={edit("estimate")}
            onBlur={() => setTouched((t) => ({ ...t, estimate: true }))}
            error={touched.estimate ? errors.estimate : null}
            hint="Facoltativo: lascia vuoto per usare la stima automatica."
          />
        </div>
        <HorizonField
          value={horizon}
          onChange={(value) => {
            setHorizon(value);
            setDone(false);
          }}
          disabled={sending}
        />

        {zeroSts ? (
          <div className={styles.confirm} role="alert">
            <p>{zeroSts}</p>
            <div className={styles.actions}>
              <Button onClick={() => void save(true)} disabled={sending}>
                {sending ? "Salvataggio…" : "Conferma e salva"}
              </Button>
              <Button variant="secondary" onClick={() => setZeroSts(null)} disabled={sending}>
                Annulla
              </Button>
            </div>
          </div>
        ) : (
          <div className={styles.actions}>
            <Button type="submit" disabled={!valid || !dirty || sending}>
              {sending ? "Salvataggio…" : "Salva modifiche"}
            </Button>
          </div>
        )}
      </form>
    </Card>
  );
}

// ---- AI assistant consent (RNF_PV_2) --------------------------------------------------------

function AssistantCard({ profile, onSaved }: { profile: Profile; onSaved: (p: Profile) => void }) {
  const consent = profile.financial_profile.ai_consent;
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggle = async () => {
    setSending(true);
    setError(null);
    try {
      onSaved(await profileService.update({ ai_consent: !consent }));
    } catch (err) {
      setError(message(err, "Salvataggio non riuscito"));
    } finally {
      setSending(false);
    }
  };

  return (
    <Card>
      <div className={styles.switchRow}>
        <div>
          <h2 className={styles.cardTitle} id="consenso-assistente">
            Assistente conversazionale
          </h2>
          <p className={ui.muted}>
            Per rispondere, l&apos;assistente invia a Google Gemini dati aggregati sulla tua
            situazione (saldo, scadenze, Safe-to-Spend). Puoi revocare il consenso in ogni momento.
          </p>
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={consent}
          aria-labelledby="consenso-assistente"
          className={styles.switch}
          onClick={() => void toggle()}
          disabled={sending}
        />
      </div>
      <p className={`${ui.muted} ${styles.spaced}`} role="status">
        {consent
          ? "Consenso dato: l'assistente è attivo."
          : "Consenso non dato: l'assistente è disattivato."}
      </p>
      {error && (
        <div className={styles.spaced}>
          <Alert tone="error">{error}</Alert>
        </div>
      )}
    </Card>
  );
}

// ---- Export and deletion (RNF_PV_3, RF_AUT_4) -----------------------------------------------

function DataCard() {
  const { accountDeleted } = useAuth();
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const exportCsv = async () => {
    setExporting(true);
    setExportError(null);
    try {
      const { blob, filename } = await profileService.exportCsv();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename ?? "safespend_dati.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(message(err, "Esportazione non riuscita"));
    } finally {
      setExporting(false);
    }
  };

  return (
    <>
      <Card>
        <h2 className={styles.cardTitle}>I tuoi dati</h2>
        <p className={styles.cardSub}>
          Scarica in un file CSV tutti i dati personali e finanziari salvati in SafeSpend. I tuoi
          dati non vengono ceduti né venduti a terzi.
        </p>
        {exportError && (
          <div className={styles.spacedBelow}>
            <Alert tone="error">{exportError}</Alert>
          </div>
        )}
        <Button variant="secondary" onClick={() => void exportCsv()} disabled={exporting}>
          {exporting ? "Preparazione del file…" : "Esporta i dati (CSV)"}
        </Button>
      </Card>

      <Card className={styles.danger}>
        <h2 className={styles.cardTitle}>Elimina account</h2>
        <p className={styles.cardSub}>
          Account, transazioni, voci ricorrenti, obiettivi e tutti gli altri dati vengono eliminati
          in modo definitivo. L&apos;operazione non si può annullare.
        </p>
        <Button variant="secondary" className={styles.dangerButton} onClick={() => setDeleting(true)}>
          Elimina account
        </Button>
      </Card>

      {deleting && <DeleteDialog onCancel={() => setDeleting(false)} onDeleted={accountDeleted} />}
    </>
  );
}

function DeleteDialog({ onCancel, onDeleted }: { onCancel: () => void; onDeleted: () => void }) {
  const [password, setPassword] = useState("");
  const [touched, setTouched] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fieldError = requiredError(password);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setTouched(true);
    if (fieldError || sending) return;
    setSending(true);
    setError(null);
    try {
      await profileService.deleteAccount(password);
      onDeleted();
    } catch (err) {
      setError(message(err, "Eliminazione non riuscita"));
      setPassword("");
      setTouched(false);
      setSending(false);
    }
  };

  return (
    <Modal title="Eliminare l'account?" onClose={sending ? () => undefined : onCancel}>
      <p className={ui.muted}>
        Tutti i tuoi dati verranno eliminati in modo definitivo. Per confermare inserisci la password.
      </p>
      <form className={styles.form} onSubmit={onSubmit} noValidate>
        {error && <Alert tone="error">{error}</Alert>}
        <TextField
          label="Password"
          type="password"
          name="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onBlur={() => setTouched(true)}
          error={touched ? fieldError : null}
          required
        />
        <div className={ui.modalActions}>
          <Button type="submit" className={styles.dangerSolid} disabled={sending}>
            {sending ? "Eliminazione…" : "Elimina definitivamente"}
          </Button>
          <Button variant="secondary" onClick={onCancel} disabled={sending}>
            Annulla
          </Button>
        </div>
      </form>
    </Modal>
  );
}
