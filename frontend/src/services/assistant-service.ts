/**
 * Assistant service: wraps POST /assistant/messages (RF_PRE_5) and the consent of the profile
 * (RNF_PV_2), so components never build URLs themselves.
 */

import { apiFetch } from "@/lib/api-client";

/** Limits of AssistantMessageRequest (backend/app/api/dto/assistant/schema.py). */
export const MAX_QUESTION_LENGTH = 500;
export const MAX_CONTEXT_TURNS = 10;
export const MAX_TURN_LENGTH = 2000;

export interface ChatTurn {
  role: "user" | "assistant";
  text: string;
}

/** A value of the box shown apart from the text, already formatted by the backend. */
export interface CalculatedValue {
  key: string;
  label: string;
  value: string;
}

export type Outcome = "answer" | "out_of_scope" | "unavailable" | "unverified";

export interface AssistantReply {
  text: string;
  values: CalculatedValue[];
  outcome: Outcome;
  disclaimer: string;
}

/** Same token as the other services: `safespend_token` or `NEXT_PUBLIC_DEV_TOKEN` in dev. */
function authHeaders(): Record<string, string> {
  const token =
    (typeof window !== "undefined" ? window.localStorage.getItem("safespend_token") : null) ??
    process.env.NEXT_PUBLIC_DEV_TOKEN;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * The server keeps no conversation: the chat sends back its previous turns, the last
 * MAX_CONTEXT_TURNS, each cut to MAX_TURN_LENGTH characters.
 */
export function contextOf(turns: ChatTurn[]): ChatTurn[] {
  return turns
    .slice(-MAX_CONTEXT_TURNS)
    .map((turn) => ({ role: turn.role, text: turn.text.slice(0, MAX_TURN_LENGTH) }));
}

export const assistantService = {
  sendMessage(text: string, previous: ChatTurn[]): Promise<AssistantReply> {
    return apiFetch<AssistantReply>("/assistant/messages", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({ text, context: contextOf(previous) }),
    });
  },

  /** Explicit consent to the assistant (RNF_PV_2), revocable from the financial profile. */
  async giveConsent(): Promise<void> {
    await apiFetch<unknown>("/profile", {
      method: "PATCH",
      headers: authHeaders(),
      body: JSON.stringify({ ai_consent: true }),
    });
  },
};
