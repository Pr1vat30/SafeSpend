"""Figura 4 - Package di SS3 (Gestione Transazioni e Ricorrenze)."""
import sys
from pk import *

s = SVG(920, 700, "fig4-ss3", "Package di SS3 – Gestione Transazioni e Ricorrenze",
        "Controller, servizi, DAO e modelli di transazioni, categorie, riconciliazioni, OCR, voci ricorrenti, "
        "movimenti pianificati; le occorrenze sono registrate dallo Scheduler di SS2 e l'anteprima delle ricorrenze usa il What-if Simulator di SS6.")
R1 = 40
ctl = at(s, 0, 2, R1, "api/controller/", ["transaction/ (transaction, category,", "  reconciliation, ocr)",
                                          "recurring_rule/", "planned_transaction/"])
dto = at(s, 2, 1, R1, "api/dto/", ["transaction/", "recurring_rule/", "planned_transaction/"])
usr = at(s, 3, 1, R1, "SS2 · SS5 · SS6", ["SchedulerService", "GoalService", "AlternativeSimulator"], kind="external")
R2 = below(ctl, dto, usr)
svc = at(s, 0, 2, R2, "service/", ["transaction/: TransactionService,", "  CategoryService, ReconciliationService,",
                                   "  OcrService", "recurring_rule/: RecurringRuleService",
                                   "planned_transaction/: PlannedTransaction-", "  Service"], kind="focal")
ss6 = at(s, 3, 1, R2, "SS6", ["WhatIfSimulator", "(ImpactSimulator)"], kind="external")
ocr = at(s, 2, 1, R2 + 110, "Tesseract 5 · Poppler", ["motore OCR esterno"], kind="external")
R3 = below(svc, ocr)
dao = at(s, 0, 2, R3, "dao/", ["transaction/: TransactionDAO, CategoryDAO,", "  BalanceSnapshotDAO",
                               "recurring_rule/ · planned_transaction/"], note="SS8")
mod = at(s, 2, 2, R3, "models/", ["Transaction · Category · BalanceSnapshot", "RecurringRule", "PlannedTransaction"])

s.edge([(ctl.right, ctl.midy), (dto.x, ctl.midy)])
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, svc.top)])
s.edge([(svc.cx, svc.bottom), (svc.cx, dao.top)])
s.edge([(dao.right, dao.midy), (mod.x, dao.midy)])
yg = (usr.bottom + svc.top) / 2
s.edge([(usr.cx, usr.bottom), (usr.cx, yg), (svc.right - 40, yg), (svc.right - 40, svc.top)])
s.edge([(svc.right, ss6.midy), (ss6.x, ss6.midy)], color=ACCENT)
s.label((svc.right + ss6.x) / 2 + 60, ss6.midy - 8, "anteprima", color=ACCENT)
s.edge([(svc.right, ocr.midy), (ocr.x, ocr.midy)])
finish(s, max(dao.bottom, mod.bottom), [("dep", "dipendenza «use»", None),
       ("dep-accent", "anteprima dell'impatto (SS3 → SS6)", None),
       ("box", "altri sottosistemi e componenti esterni", (EXT_FILL, EXT_STROKE))])
s.save(sys.argv[1])
