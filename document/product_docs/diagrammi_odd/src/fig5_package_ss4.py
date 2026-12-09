"""Figura 5 - Package di SS4 (Gestione Achievements)."""
import sys
from pk import *

s = SVG(920, 500, "fig5-ss4", "Package di SS4 – Gestione Achievements",
        "Controller, servizio, DAO e modelli degli achievement; lo Scheduler di SS2 invoca la verifica "
        "degli sblocchi, che legge i dati di SS1 e SS3.")
R1 = 40
ctl = at(s, 0, 1, R1, "api/controller/", ["achievement/"])
dto = at(s, 1, 1, R1, "api/dto/", ["achievement/", "AchievementRead", "AchievementList"])
sch = at(s, 3, 1, R1, "SS2", ["SchedulerService"], kind="external")
R2 = below(ctl, dto, sch)
svc = at(s, 0, 2, R2, "service/achievement/", ["AchievementService", "  check_and_unlock_for_user",
                                               "  get_achievements"], kind="focal")
oth = at(s, 3, 1, R2, "SS1 · SS3", ["profilo, transazioni,", "riconciliazioni"], kind="external")
R3 = below(svc, oth)
dao = at(s, 0, 2, R3, "dao/achievement/", ["AchievementDAO"], note="SS8")
mod = at(s, 2, 2, R3, "models/achievement/", ["Achievement · UserAchievement"])

s.edge([(ctl.right, ctl.midy), (dto.x, ctl.midy)])
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, svc.top)])
s.edge([(svc.cx, svc.bottom), (svc.cx, dao.top)])
s.edge([(dao.right, dao.midy), (mod.x, dao.midy)])
yg = (sch.bottom + svc.top) / 2
s.edge([(sch.cx, sch.bottom), (sch.cx, yg), (svc.right - 40, yg), (svc.right - 40, svc.top)], color=ACCENT)
s.label(sch.cx - 70, yg - 8, "job giornaliero", color=ACCENT)
s.edge([(svc.right, oth.midy), (oth.x, oth.midy)])
finish(s, max(dao.bottom, mod.bottom), [("dep", "dipendenza «use»", None),
       ("dep-accent", "invocazione dello Scheduler (SS2 → SS4)", None),
       ("box", "altri sottosistemi", (EXT_FILL, EXT_STROKE))])
s.save(sys.argv[1])
