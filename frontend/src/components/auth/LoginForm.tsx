"use client";

/**
 * Login (RF_AUT_2): email and password; the JWT is stored and the user goes back to the page that
 * asked for the login. Errors from the backend: 401 wrong credentials, 423 account locked.
 */

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "@/components/layout/AuthProvider";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { ApiError } from "@/lib/api-client";
import { emailError, requiredError } from "@/lib/validation";
import { authService } from "@/services/auth-service";

import styles from "./auth.module.css";

/** Only paths inside the app, never an external address. */
function safeNext(value: string | null): string {
  return value && value.startsWith("/") && !value.startsWith("//") ? value : "/";
}

export function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const { status } = useAuth();
  const next = safeNext(params.get("next"));

  const [email, setEmail] = useState(params.get("email") ?? "");
  const [password, setPassword] = useState("");
  const [touched, setTouched] = useState({ email: false, password: false });
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  // Already logged in: nothing to do here.
  useEffect(() => {
    if (status === "authenticated") router.replace(next);
  }, [status, next, router]);

  const errors = { email: emailError(email), password: requiredError(password) };
  const valid = !errors.email && !errors.password;

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!valid || sending) return;
    setSending(true);
    setError(null);
    try {
      await authService.login(email.trim(), password);
      router.replace(next);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Accesso non riuscito");
      setPassword("");
      setSending(false);
    }
  };

  let notice: { tone: "info" | "success"; text: string } | null = null;
  if (params.get("expired")) notice = { tone: "info", text: "Sessione scaduta: accedi di nuovo." };
  if (params.get("logout")) notice = { tone: "success", text: "Disconnessione effettuata." };
  if (params.get("deleted")) {
    notice = { tone: "success", text: "Account e dati eliminati definitivamente." };
  }
  if (params.get("registered")) {
    notice = { tone: "success", text: "Registrazione completata: ora puoi accedere." };
  }

  return (
    <div className={styles.page}>
      <div className={styles.panel}>
        <Link href="/login" className={styles.brand}>
          SafeSpend
        </Link>
        <Card>
          <h1 className={styles.title}>Accedi</h1>
          <p className={styles.subtitle}>Scopri quanto puoi spendere oggi senza rischi.</p>

          <form className={styles.form} onSubmit={onSubmit} noValidate>
            {notice && !error && <Alert tone={notice.tone}>{notice.text}</Alert>}
            {error && <Alert tone="error">{error}</Alert>}

            <TextField
              label="Email"
              type="email"
              name="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, email: true }))}
              error={touched.email ? errors.email : null}
              required
            />
            <TextField
              label="Password"
              type="password"
              name="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, password: true }))}
              error={touched.password ? errors.password : null}
              required
            />

            <Button type="submit" block disabled={!valid || sending}>
              {sending ? "Accesso in corso…" : "Accedi"}
            </Button>
          </form>
        </Card>
        <p className={styles.footer}>
          Non hai un account? <Link href="/register">Registrati</Link>
        </p>
      </div>
    </div>
  );
}
