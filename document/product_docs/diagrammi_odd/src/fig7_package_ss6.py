"""Figura 7 - Package di SS6 (Gestione Simulazione e Valutazione Rischi)."""
import sys
from pk import *

s = SVG(920, 520, "fig7-ss6", "Package di SS6 – Gestione Simulazione e Valutazione Rischi",
        "What-if Simulator e Alternative Simulator calcolano gli scenari con il Cash Flow Engine di SS2; "
        "la modalità scelta è salvata tramite SS3.")
R1 = 40
ctl = at(s, 0, 1, R1, "api/controller/", ["simulation/"])
dto = at(s, 1, 1, R1, "api/dto/", ["simulation/", "SimulationRequest", "AlternativesRequest",
                                   "ApplyOptionRequest · *Read"])
usr = at(s, 3, 1, R1, "SS3 · SS7", ["RecurringRuleService", "AssistantTools"], kind="external")
R2 = below(ctl, dto, usr)
svc = at(s, 0, 1, R2, "service/simulation/", ["WhatIfSimulator", "  submit_simulation", "  evaluate_scenario",
                                              "AlternativeSimulator", "  compare_alternatives",
                                              "  evaluate_best_option", "  apply_option"], kind="focal")
ss3 = at(s, 2, 1, R2, "SS3", ["TransactionService", "RecurringRuleService"], kind="external")
ss2 = at(s, 3, 1, R2, "SS2", ["CashFlowService", "CashFlowDAO"], kind="external")
R3 = below(svc, ss3, ss2)
dao = at(s, 0, 1, R3, "dao/simulation/", ["SimulationDAO"], note="SS8")

s.edge([(ctl.right, ctl.midy), (dto.x, ctl.midy)])
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, svc.top)])
s.edge([(svc.cx, svc.bottom), (svc.cx, dao.top)])
yg = (dto.bottom + svc.top) / 2
s.edge([(usr.cx, usr.bottom), (usr.cx, yg), (svc.right - 30, yg), (svc.right - 30, svc.top)])
s.edge([(svc.right, ss3.midy), (ss3.x, ss3.midy)], color=ACCENT)
s.label((svc.right + ss3.x) / 2, ss3.midy - 8, "apply_option", color=ACCENT)
y2 = ss3.bottom + 16
s.edge([(svc.right, y2), (ss2.cx, y2), (ss2.cx, ss2.bottom)])
finish(s, dao.bottom, [("dep", "dipendenza «use»", None),
       ("dep-accent", "salvataggio della modalità scelta (SS6 → SS3)", None),
       ("box", "altri sottosistemi", (EXT_FILL, EXT_STROKE))])
s.save(sys.argv[1])
