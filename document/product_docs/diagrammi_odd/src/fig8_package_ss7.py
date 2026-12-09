"""Figura 8 - Package di SS7 (Gestione Assistente Conversazionale)."""
import sys
from pk import *

s = SVG(920, 560, "fig8-ss7", "Package di SS7 – Gestione Assistente Conversazionale",
        "L'assistente interpreta il messaggio con Google Gemini (Function Calling) tramite l'interfaccia "
        "LanguageModel, calcola i valori con i motori di SS2 e SS6 e verifica il consenso registrato in SS1.")
R1 = 40
ctl = at(s, 0, 1, R1, "api/controller/", ["assistant/"])
dto = at(s, 1, 1, R1, "api/dto/", ["assistant/", "AssistantMessageRequest", "AssistantReplyRead"])
ss1 = at(s, 3, 1, R1, "SS1", ["FinancialProfileDAO", "(consenso all'assistente)"], kind="external")
R2 = below(ctl, dto, ss1)
svc = at(s, 0, 2, R2, "service/assistant/", ["AssistantService", "tools: AssistantTools · TOOL_SPECS",
                                             "EngineFinancialData · value_check",
                                             "llm: LanguageModel · ChatSession",
                                             "gemini_adapter: GeminiAdapter"], kind="focal")
eng = at(s, 3, 1, R2, "SS2 · SS6", ["CashFlowService", "WhatIfSimulator", "AlternativeSimulator"],
         kind="external")
R3 = below(svc, eng)
gem = at(s, 0, 2, R3, "Google Gemini API", ["google-genai · Function Calling"], kind="external")

s.edge([(ctl.right, ctl.midy), (dto.x, ctl.midy)])
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, svc.top)])
yg = (dto.bottom + svc.top) / 2
s.edge([(svc.right - 40, svc.top), (svc.right - 40, yg), (ss1.cx, yg), (ss1.cx, ss1.bottom)])
s.label((svc.right + ss1.cx) / 2, yg - 8, "consenso")
s.edge([(svc.right, eng.midy), (eng.x, eng.midy)])
s.label((svc.right + eng.x) / 2, eng.midy - 8, "FinancialData")
s.edge([(svc.cx, svc.bottom), (svc.cx, gem.top)], color=ACCENT)
s.label(svc.cx + 12, (svc.bottom + gem.top) / 2 + 4, "LanguageModel", color=ACCENT, anchor="start")
finish(s, gem.bottom, [("dep", "dipendenza «use»", None),
       ("dep-accent", "chiamata al modello linguistico esterno", None),
       ("box", "altri sottosistemi e servizi esterni", (EXT_FILL, EXT_STROKE))])
s.save(sys.argv[1])
