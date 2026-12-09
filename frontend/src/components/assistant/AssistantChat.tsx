"use client";

import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";

import frame from "@/components/frame/frame.module.css";
import { Badge, riskTone, type Tone } from "@/components/frame/Screen";
import { ApiError } from "@/lib/api-client";
import {
  assistantService,
  type AssistantReply,
  type ChatTurn,
  MAX_QUESTION_LENGTH,
  type Outcome,
} from "@/services/assistant-service";

import styles from "./assistant.module.css";

/** Example questions of RF_PRE_5: balance, STS, deadlines and sustainability of an expense. */
const SUGGESTIONS = [
  "Vorrei comprare un computer da 600 €, riesco a coprire l'affitto a fine mese?",
  "Quanto posso spendere oggi senza intaccare il Safety Buffer?",
  "Quando è la mia Data Critica e quanto sarà il saldo?",
  "Mi conviene pagare a rate un acquisto da 900 €?",
];

const OUTCOME_BADGES: Partial<Record<Outcome, { tone: Tone; label: string }>> = {
  out_of_scope: { tone: "neutral", label: "Domanda fuori ambito" },
  unverified: { tone: "warn", label: "Risposta sostituita dai valori calcolati" },
  unavailable: { tone: "critical", label: "Assistente non disponibile" },
};

/** Note of RNF_USA_6, always visible on the page (the backend repeats it in every reply). */
const DISCLAIMER = "Informazioni a supporto delle tue decisioni, non consulenza finanziaria";

const NETWORK_ERROR = "Impossibile contattare l'assistente, riprova più tardi";

type Message =
  | { id: number; role: "user"; text: string }
  | { id: number; role: "assistant"; reply: AssistantReply };

/** Turns of the conversation as the backend expects them in `context`. */
function turnsOf(messages: Message[]): ChatTurn[] {
  return messages.map((m) =>
    m.role === "user" ? { role: "user", text: m.text } : { role: "assistant", text: m.reply.text },
  );
}

function ReplyCard({ reply }: { reply: AssistantReply }) {
  const badge = OUTCOME_BADGES[reply.outcome];
  return (
    <article className={styles.reply} aria-label="Risposta dell'assistente">
      {badge && <Badge tone={badge.tone}>{badge.label}</Badge>}
      <p className={styles.replyText}>{reply.text}</p>
      {reply.values.length > 0 && (
        <section className={styles.values} aria-label="Valori calcolati da SafeSpend">
          <p className={`${frame.statLabel} ${frame.mono}`}>Valori calcolati da SafeSpend</p>
          <dl className={styles.valueList}>
            {reply.values.map((value, index) => (
              // The same key can appear twice (e.g. Saldo Minimo without and with the expense).
              <div key={`${value.key}-${index}`} className={styles.valueRow}>
                <dt>{value.label}</dt>
                <dd className={frame.mono}>
                  {value.key.startsWith("risk_level") ? (
                    <Badge tone={riskTone(value.value)}>{value.value}</Badge>
                  ) : (
                    value.value
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      )}
      <p className={styles.disclaimer}>ⓘ {reply.disclaimer}</p>
    </article>
  );
}

/** Chat with the AI assistant (RF_PRE_5, UC_RF_PRE_5). */
export function AssistantChat() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [consentNeeded, setConsentNeeded] = useState<string | null>(null);
  const nextId = useRef(1);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  const question = draft.trim();
  const tooLong = question.length > MAX_QUESTION_LENGTH;

  async function ask(text: string, previous: Message[]) {
    setSending(true);
    setError(null);
    try {
      const reply = await assistantService.sendMessage(text, turnsOf(previous));
      setMessages((current) => [...current, { id: nextId.current++, role: "assistant", reply }]);
      setConsentNeeded(null);
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 403) setConsentNeeded(text);
      else setError(reason instanceof ApiError && reason.status < 500 ? reason.message : NETWORK_ERROR);
    } finally {
      setSending(false);
    }
  }

  function send(text: string) {
    const value = text.trim();
    if (!value || value.length > MAX_QUESTION_LENGTH || sending) return;
    const previous = messages;
    setMessages([...previous, { id: nextId.current++, role: "user", text: value }]);
    setDraft("");
    void ask(value, previous);
  }

  async function activateConsent() {
    if (consentNeeded === null) return;
    setSending(true);
    try {
      await assistantService.giveConsent();
    } catch {
      setSending(false);
      setError("Impossibile attivare il consenso, riprova più tardi");
      return;
    }
    await ask(consentNeeded, messages.slice(0, -1));
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    send(draft);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send(draft);
    }
  }

  function restart() {
    setMessages([]);
    setError(null);
    setConsentNeeded(null);
    setDraft("");
  }

  return (
    <div className={styles.chat}>
      <div className={styles.toolbar}>
        <span className={`${frame.muted} ${styles.privacy}`}>
          A Google Gemini vengono inviati solo la domanda e valori aggregati, mai i tuoi
          movimenti. La conversazione non viene salvata.
        </span>
        <button
          type="button"
          className={`${frame.btn} ${frame.btnSecondary}`}
          onClick={restart}
          disabled={sending || messages.length === 0}
        >
          Nuova conversazione
        </button>
      </div>

      {messages.length === 0 && (
        <section aria-label="Domande di esempio">
          <p className={`${frame.statLabel} ${frame.mono}`}>Prova a chiedere</p>
          <div className={styles.suggestions}>
            {SUGGESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                className={styles.suggestion}
                onClick={() => send(suggestion)}
                disabled={sending}
              >
                {suggestion}
              </button>
            ))}
          </div>
        </section>
      )}

      <div className={styles.messages} role="log" aria-live="polite" aria-label="Conversazione">
        {messages.map((message) =>
          message.role === "user" ? (
            <p key={message.id} className={styles.question}>
              {message.text}
            </p>
          ) : (
            <ReplyCard key={message.id} reply={message.reply} />
          ),
        )}
        {sending && (
          <p className={`${frame.muted} ${styles.pending}`} role="status">
            L&apos;assistente sta elaborando la risposta…
          </p>
        )}
        <div ref={bottom} />
      </div>

      {consentNeeded !== null && !sending && (
        <div className={`${frame.card} ${styles.consent}`} role="alert">
          <p>
            Per usare l&apos;assistente serve il tuo consenso: la domanda e alcuni valori aggregati
            (Safe-to-Spend, Saldo Minimo, livello di rischio) vengono inviati a Google Gemini. Puoi
            revocarlo in ogni momento dal profilo finanziario.
          </p>
          <button type="button" className={frame.btn} onClick={activateConsent}>
            Attiva il consenso e invia
          </button>
        </div>
      )}
      {error && (
        <p className={frame.errorBox} role="alert">
          {error}
        </p>
      )}

      <form className={styles.composer} onSubmit={onSubmit}>
        <label htmlFor="assistant-question" className={styles.srOnly}>
          Domanda per l&apos;assistente
        </label>
        <textarea
          id="assistant-question"
          className={styles.input}
          rows={2}
          placeholder="Chiedi su saldo, Safe-to-Spend, scadenze o sostenibilità di una spesa…"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          aria-invalid={tooLong}
          aria-describedby="assistant-counter"
        />
        <div className={styles.composerFooter}>
          <span
            id="assistant-counter"
            className={`${frame.mono} ${tooLong ? frame.expense : frame.muted} ${styles.counter}`}
          >
            {question.length}/{MAX_QUESTION_LENGTH}
            {tooLong && " · domanda troppo lunga"}
          </span>
          <button type="submit" className={frame.btn} disabled={!question || tooLong || sending}>
            Invia
          </button>
        </div>
        <p className={styles.disclaimer}>ⓘ {DISCLAIMER}</p>
      </form>
    </div>
  );
}
