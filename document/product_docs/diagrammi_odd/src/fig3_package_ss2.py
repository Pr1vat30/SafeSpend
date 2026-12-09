"""Figura 3 - Package di SS2 (Gestione Cashflow e Previsioni)."""
import sys
from pk import *

s = SVG(920, 640, "fig3-ss2", "Package di SS2 – Gestione Cashflow e Previsioni",
        "Il Cash Flow Engine (service/cashflow) legge i dati tramite CashFlowDAO e fornisce la "
        "proiezione a simulazioni, assistente e dashboard; la verifica degli alert lo usa tramite "
        "l'adattatore cashflow_projector e salva alert e STS giornaliero con i propri DAO; lo Scheduler "
        "(service/scheduler) avvia ogni giorno occorrenze, movimenti pianificati, obiettivi, alert e achievement.")

W5, G = 152, 20
X = [40 + i * (W5 + G) for i in range(5)]
R1 = 40
ctl = P(s, X[0], R1, W5, "api/controller/alert/", ["alert_controller"])
dal = P(s, X[1], R1, W5, "api/dto/alert/", ["AlertRead"])
dcf = P(s, X[2], R1, W5, "api/dto/cashflow/", ["ProjectionRead", "DailyBalanceRead"])
usr = P(s, X[3], R1, W5, "SS6 · SS7 · SS9", ["simulazioni,", "assistente, dashboard"], kind="external")
per = P(s, X[4], R1, W5, "SS4 · SS5", ["achievement,", "obiettivi"], kind="external")
R2 = max(ctl.bottom, dcf.bottom, usr.bottom, per.bottom) + 48
sal = P(s, X[0], R2, W5, "service/alert/", ["AlertChecker", "AlertRules", "AlertService", "alert_job",
                                            "cashflow_projector"], kind="focal")
scf = P(s, X[2], R2, W5, "service/cashflow/", ["CashFlowService", "ForecastEngine", "ForecastStrategy",
                                               "PercentileStrategy", "recurrences"], kind="focal")
sch = P(s, X[4], R2, W5, "service/scheduler/", ["SchedulerService", "occurrences", "unit_of_work",
                                                "periodic_checks", "run"], kind="focal")
R3 = max(sal.bottom, scf.bottom, sch.bottom) + 48
dal2 = P(s, X[0], R3, W5, "dao/alert/", ["AlertDAO", "DailyStsDAO"], note="SS8")
mal = P(s, X[1], R3, W5, "models/alert/", ["Alert"])
dcf2 = P(s, X[2], R3, W5, "dao/cashflow/", ["CashFlowDAO"], note="SS8")
oth = P(s, X[3], R3, W5, "SS1 · SS3", ["FinancialProfile,", "RecurringRule,", "PlannedTransaction"],
        kind="external")
dsc = P(s, X[4], R3, W5, "dao/scheduler/", ["SchedulerDAO"], note="SS8")

s.edge([(ctl.right, ctl.midy), (dal.x, ctl.midy)])                      # controller -> dto alert
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, sal.top)])                       # controller -> service alert
s.edge([(sal.cx, sal.bottom), (sal.cx, dal2.top)])                      # service alert -> dao alert
s.edge([(dal2.right, dal2.midy), (mal.x, dal2.midy)])                   # dao alert -> models
s.edge([(scf.cx, scf.top), (scf.cx, dcf.bottom)])                       # service cashflow -> dto
s.edge([(scf.cx, scf.bottom), (scf.cx, dcf2.top)])                      # service cashflow -> dao
s.edge([(dcf2.right, dcf2.midy), (oth.x, dcf2.midy)])                   # dao cashflow -> SS1/SS3
s.edge([(usr.cx, usr.bottom), (usr.cx, scf.midy), (scf.right, scf.midy)])   # utilizzatori -> engine
s.edge([(sch.cx, sch.top), (sch.cx, per.bottom)])                       # scheduler -> SS4/SS5
s.edge([(sch.cx, sch.bottom), (sch.cx, dsc.top)])                       # scheduler -> dao scheduler
yg = R3 - 24
s.edge([(sch.x + 24, sch.bottom), (sch.x + 24, yg), (sal.right - 30, yg), (sal.right - 30, sal.bottom)])
s.label((scf.right + sch.x) / 2 + 6, yg - 8, "alert_job")
# alert -> engine tramite l'adattatore (accento)
s.edge([(sal.right, sal.midy), (scf.x, sal.midy)], color=ACCENT)
s.label((sal.right + scf.x) / 2, sal.midy - 8, "Projector", color=ACCENT)

s.legend(R3 + 18 + 14 + 3 * LINE + 6 + 36, [
    ("dep", "dipendenza «use»", None),
    ("dep-accent", "adattatore alert → Cash Flow Engine", None),
    ("box", "altri sottosistemi", (EXT_FILL, EXT_STROKE)),
])
s.h = int(oth.bottom + 96)
s.save(sys.argv[1])
