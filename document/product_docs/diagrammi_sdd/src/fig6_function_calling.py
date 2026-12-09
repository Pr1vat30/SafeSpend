"""Figura 6 - Flusso di Function Calling dell'assistente AI (sequence diagram)."""
import sys
from dd import *

s = SVG(920, 824, "fig6-function-calling", "Ciclo di Function Calling dell'assistente AI",
        "La domanda dell'utente passa dall'AssistantService al GeminiAdapter e a Gemini, che "
        "richiede l'esecuzione di una funzione; il servizio la esegue sui motori deterministici e "
        "Gemini formula la spiegazione; se Gemini non risponde entro 10 secondi si usa il fallback.")

LX = [88, 288, 472, 656, 832]
HEADS = [("ChatUI", "Boundary · SS7"), ("AssistantService", "Control · SS7"),
         ("GeminiAdapter", "Boundary · SS7"), ("Google Gemini API", "servizio esterno"),
         ("Motori deterministici", "SS2 · SS6")]
TOP, BOTTOM = 96, 696

# lifeline e teste
for i, (x, (name, sub)) in enumerate(zip(LX, HEADS)):
    s.raw(f'<line x1="{x}" y1="{TOP}" x2="{x}" y2="{BOTTOM}" stroke="{ZONE}" stroke-width="1" '
          f'stroke-dasharray="4,4"/>', "zones")
    kind = "external" if i == 3 else "normal"
    s.node(x - 80, 40, 160, 56, [name], sub_lines=[sub], kind=kind, align="center",
           title_size=12, sub_size=9.5)

# barre di attivazione
def act(x, y0, y1, color=TEAL):
    s.rect(x - 5, y0, 10, y1 - y0, fill=TINT, stroke=color, sw=0.9, rx=1)


ACTIVE = (1, 2, 4)


def message(n, a, b, y, text, ret, color):
    xa, xb = LX[a], LX[b]
    d = 1 if xb > xa else -1
    xs = xa + (5 * d if a in ACTIVE else 0)
    xe = xb - (5 * d if b in ACTIVE else 0)
    s.edge([(xs, y), (xe, y)], color=color, dash="5,4" if ret else None,
           head="open" if ret else "solid", sw=1.2)
    s.label((xs + xe) / 2, y - 7, f"{n}  {text}", color=ACCENT if color == ACCENT else INK, size=9,
            layer="top")


act(LX[1], 124, 664)
act(LX[2], 190, 290); act(LX[2], 366, 462); act(LX[2], 548, 566)
act(LX[4], 304, 346); act(LX[4], 584, 626)

# frammento alt (disegnato per primo, sotto i messaggi)
s.rect(48, 148, 836, 524, fill="none", stroke=TEAL_DARK, sw=1, rx=2, layer="zones")
s.raw(f'<path d="M48,148 L96,148 L96,160 L88,168 L48,168 Z" fill="{TINT}" stroke="{TEAL_DARK}"/>', "zones")
s.text(58, 162, "alt", size=10, weight=700, mono=True, color=TEAL_DARK, layer="zones")
s.text(108, 162, "[Gemini risponde entro 10 s]", size=10, color=SOFT, italic=True, layer="zones")
s.raw(f'<line x1="48" y1="512" x2="884" y2="512" stroke="{TEAL_DARK}" stroke-dasharray="6,4"/>', "zones")
s.text(58, 530, "[errore o timeout: fallback, OD_6]", size=10, color=SOFT, italic=True,
       layer="zones")

for m in [
    (1, 0, 1, 132, "process_message(text, context)", False, TEAL),
    (2, 1, 2, 196, "send(text)", False, MUTED),
    (3, 2, 3, 224, "domanda senza dati personali", False, TEAL),
    (4, 3, 2, 252, "FunctionCall", True, TEAL),
    (5, 2, 1, 280, "FunctionCall", True, MUTED),
    (6, 1, 4, 312, "esegue la funzione richiesta", False, ACCENT),
    (7, 4, 1, 340, "valori calcolati", True, ACCENT),
    (8, 1, 2, 372, "send_result(results)", False, MUTED),
    (9, 2, 3, 400, "solo valori aggregati", False, TEAL),
    (10, 3, 2, 428, "spiegazione", True, TEAL),
    (11, 2, 1, 456, "GeminiReply", True, MUTED),
    (12, 1, 0, 488, "risposta e valori calcolati", True, TEAL),
    ("F1", 2, 1, 560, "errore o timeout", True, MUTED),
    ("F2", 1, 4, 592, "calcolo deterministico", False, MUTED),
    ("F3", 4, 1, 620, "valori numerici", True, MUTED),
    ("F4", 1, 0, 652, "valori + messaggio standard", True, TEAL),
]:
    message(*m)

for i, line in enumerate(["Il consenso all'assistente (ai_consent del profilo, SS1) è verificato a ogni messaggio; "
                          "start_chat apre la conversazione con le funzioni disponibili.",
                          "Le funzioni esposte a Gemini sono quelle di CashFlowService (SS2), WhatIfSimulator e "
                          "AlternativeSimulator (SS6).",
                          "Prima della risposta, interpret_response verifica che ogni valore provenga dalle "
                          "funzioni (RNF_AF_7)."]):
    s.text(48, 724 + i * 15, line, size=10.5, color=SOFT, italic=True)

s.legend(764, [
    ("call", "chiamata", None),
    ("dep", "risposta", None),
    ("dep-accent", "esecuzione deterministica: unico punto in cui nascono i numeri", None),
])
s.save(sys.argv[1])
