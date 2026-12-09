"use client";

/**
 * Registration (RF_AUT_1, RNF_LE_1): name, surname, email, password and the three mandatory
 * declarations. Fields are checked while typing and the button stays disabled until the form is
 * valid (RNF_USA_4). After the registration the user is logged in automatically.
 */

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Checkbox, TextField } from "@/components/ui";
import { ApiError } from "@/lib/api-client";
import { MESSAGES, emailError, passwordError, requiredError } from "@/lib/validation";
import { authService } from "@/services/auth-service";

import styles from "./auth.module.css";

const EMPTY = {
  name: "",
  surname: "",
  email: "",
  password: "",
  confirm: "",
  privacy: false,
  disclaimer: false,
  adult: false,
};
type Form = typeof EMPTY;
type FieldName = keyof Form;

function validate(form: Form): Record<FieldName, string | null> {
  return {
    name: requiredError(form.name),
    surname: requiredError(form.surname),
    email: emailError(form.email),
    password: passwordError(form.password),
    confirm: form.confirm === form.password ? null : MESSAGES.passwordMismatch,
    privacy: form.privacy ? null : MESSAGES.privacy,
    disclaimer: form.disclaimer ? null : MESSAGES.disclaimer,
    adult: form.adult ? null : MESSAGES.adult,
  };
}

export function RegisterForm() {
  const router = useRouter();
  const [form, setForm] = useState<Form>(EMPTY);
  const [touched, setTouched] = useState<Partial<Record<FieldName, boolean>>>({});
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const errors = validate(form);
  const valid = Object.values(errors).every((e) => e === null);
  const shown = (field: FieldName) => (touched[field] ? errors[field] : null);

  const set = <K extends FieldName>(field: K, value: Form[K]) => {
    setForm((f) => ({ ...f, [field]: value }));
    if (typeof value === "boolean") setTouched((t) => ({ ...t, [field]: true }));
  };
  const touch = (field: FieldName) => () => setTouched((t) => ({ ...t, [field]: true }));

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!valid || sending) return;
    setSending(true);
    setError(null);
    const email = form.email.trim();
    try {
      await authService.register({
        name: form.name.trim(),
        surname: form.surname.trim(),
        email,
        password: form.password,
        privacy_accepted: form.privacy,
        disclaimer_accepted: form.disclaimer,
        is_adult: form.adult,
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registrazione non riuscita");
      setSending(false);
      return;
    }
    try {
      await authService.login(email, form.password);
      router.replace("/");
    } catch {
      // Account created but automatic login failed: let the user log in by hand.
      router.replace(`/login?registered=1&email=${encodeURIComponent(email)}`);
    }
  };

  return (
    <div className={styles.page}>
      <div className={`${styles.panel} ${styles.wide}`}>
        <Link href="/login" className={styles.brand}>
          SafeSpend
        </Link>
        <Card>
          <h1 className={styles.title}>Crea un account</h1>
          <p className={styles.subtitle}>Bastano pochi dati: il resto lo imposterai dopo.</p>

          <form className={styles.form} onSubmit={onSubmit} noValidate>
            {error && <Alert tone="error">{error}</Alert>}

            <div className={styles.row}>
              <TextField
                label="Nome"
                name="name"
                autoComplete="given-name"
                maxLength={100}
                value={form.name}
                onChange={(e) => set("name", e.target.value)}
                onBlur={touch("name")}
                error={shown("name")}
                required
              />
              <TextField
                label="Cognome"
                name="surname"
                autoComplete="family-name"
                maxLength={100}
                value={form.surname}
                onChange={(e) => set("surname", e.target.value)}
                onBlur={touch("surname")}
                error={shown("surname")}
                required
              />
            </div>
            <TextField
              label="Email"
              type="email"
              name="email"
              autoComplete="email"
              maxLength={254}
              value={form.email}
              onChange={(e) => set("email", e.target.value)}
              onBlur={touch("email")}
              error={shown("email")}
              required
            />
            <TextField
              label="Password"
              type="password"
              name="password"
              autoComplete="new-password"
              maxLength={128}
              value={form.password}
              onChange={(e) => set("password", e.target.value)}
              onBlur={touch("password")}
              error={shown("password")}
              hint={MESSAGES.password}
              required
            />
            <TextField
              label="Conferma password"
              type="password"
              name="confirm"
              autoComplete="new-password"
              maxLength={128}
              value={form.confirm}
              onChange={(e) => set("confirm", e.target.value)}
              onBlur={touch("confirm")}
              error={shown("confirm")}
              required
            />

            <div className={styles.consents}>
              <Checkbox
                name="privacy"
                checked={form.privacy}
                onChange={(e) => set("privacy", e.target.checked)}
                error={shown("privacy")}
              >
                Ho letto e accetto l&apos;informativa sulla privacy.
              </Checkbox>
              <Checkbox
                name="disclaimer"
                checked={form.disclaimer}
                onChange={(e) => set("disclaimer", e.target.checked)}
                error={shown("disclaimer")}
              >
                Ho capito che SafeSpend fornisce informazioni a supporto delle mie decisioni e non
                è consulenza finanziaria.
              </Checkbox>
              <Checkbox
                name="adult"
                checked={form.adult}
                onChange={(e) => set("adult", e.target.checked)}
                error={shown("adult")}
              >
                Dichiaro di essere maggiorenne.
              </Checkbox>
            </div>

            <Button type="submit" block disabled={!valid || sending}>
              {sending ? "Registrazione in corso…" : "Crea account"}
            </Button>
          </form>
        </Card>
        <p className={styles.footer}>
          Hai già un account? <Link href="/login">Accedi</Link>
        </p>
      </div>
    </div>
  );
}
