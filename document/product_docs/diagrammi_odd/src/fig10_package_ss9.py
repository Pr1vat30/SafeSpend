"""Figura 10 - Package di SS9 (Gestione Dashboard)."""
import sys
from pk import *

s = SVG(920, 520, "fig10-ss9", "Package di SS9 – Gestione Dashboard",
        "Dashboard e calendario in sola lettura: la proiezione viene dal Cash Flow Engine di SS2, "
        "voci e profilo dai DAO di SS1 e SS3 tramite interfacce di lettura.")
R1 = 40
ctl = at(s, 0, 1, R1, "api/controller/", ["dashboard/", "calendar/"])
dto = at(s, 1, 1, R1, "api/dto/", ["dashboard/: DashboardRead", "calendar/: CalendarMonth"])
R2 = below(ctl, dto)
svc = at(s, 0, 2, R2, "service/", ["dashboard/: DashboardService", "calendar/: CalendarService",
                                   "«interfacce di lettura»", "RuleReader · PlannedReader",
                                   "CategoryReader · ProfileReader"], kind="focal")
ss2 = at(s, 3, 1, R2, "SS2", ["CashFlowService", "CashFlowDAO"], kind="external")
R3 = below(svc, ss2)
dao = at(s, 0, 1, R3, "dao/dashboard/", ["DashboardDAO"], note="SS8")
oth = at(s, 2, 2, R3, "SS1 · SS3", ["FinancialProfileDAO · CategoryDAO",
                                    "RecurringRuleDAO · PlannedTransactionDAO"], kind="external")

s.edge([(ctl.right, ctl.midy), (dto.x, ctl.midy)])
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, svc.top)])
s.edge([(dao.cx, svc.bottom), (dao.cx, dao.top)])
s.edge([(svc.right, ss2.midy), (ss2.x, ss2.midy)], color=ACCENT)
s.label((svc.right + ss2.x) / 2, ss2.midy - 8, "proiezione", color=ACCENT)
s.edge([(svc.right - 40, svc.bottom), (svc.right - 40, oth.midy), (oth.x, oth.midy)])
finish(s, max(dao.bottom, oth.bottom), [("dep", "dipendenza «use»", None),
       ("dep-accent", "proiezione del saldo (SS9 → SS2)", None),
       ("box", "altri sottosistemi", (EXT_FILL, EXT_STROKE))])
s.save(sys.argv[1])
