"""Figura 6 - Package di SS5 (Gestione Obiettivi)."""
import sys
from pk import *

s = SVG(920, 540, "fig6-ss5", "Package di SS5 – Gestione Obiettivi",
        "Controller, servizio, DAO e modello degli obiettivi; l'accantonamento è una voce ricorrente "
        "di SS3, la sostenibilità è verificata con il Cash Flow Engine di SS2.")
R1 = 40
ctl = at(s, 0, 1, R1, "api/controller/", ["goal/"])
dto = at(s, 1, 1, R1, "api/dto/", ["goal/", "GoalCreate · GoalUpdate", "GoalExtendDeadline", "GoalRead · GoalList"])
sch = at(s, 3, 1, R1, "SS2", ["SchedulerService"], kind="external")
R2 = below(ctl, dto, sch)
svc = at(s, 0, 1, R2, "service/goal/", ["GoalService", "  save_goal", "  update_goal", "  extend_deadline",
                                        "  check_goal_status"], kind="focal")
ss3 = at(s, 2, 1, R2, "SS3", ["RecurringRuleService"], kind="external")
ss2 = at(s, 3, 1, R2, "SS2", ["CashFlowService"], kind="external")
R3 = below(svc, ss3, ss2)
dao = at(s, 0, 1, R3, "dao/goal/", ["GoalDAO"], note="SS8")
mod = at(s, 1, 1, R3, "models/goal/", ["Goal"])

s.edge([(ctl.right, ctl.midy), (dto.x, ctl.midy)])
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, svc.top)])
s.edge([(svc.cx, svc.bottom), (svc.cx, dao.top)])
s.edge([(dao.right, dao.midy), (mod.x, dao.midy)])
yg = (dto.bottom + svc.top) / 2
s.edge([(sch.cx, sch.bottom), (sch.cx, yg), (svc.right - 30, yg), (svc.right - 30, svc.top)])
s.edge([(svc.right, ss3.midy), (ss3.x, ss3.midy)], color=ACCENT)
s.label((svc.right + ss3.x) / 2, ss3.midy - 8, "accantonamento", color=ACCENT)
y2 = ss3.bottom + 16
s.edge([(svc.right, y2), (ss2.cx, y2), (ss2.cx, ss2.bottom)])
finish(s, max(dao.bottom, mod.bottom), [("dep", "dipendenza «use»", None),
       ("dep-accent", "accantonamento come voce ricorrente (SS5 → SS3)", None),
       ("box", "altri sottosistemi", (EXT_FILL, EXT_STROKE))])
s.save(sys.argv[1])
