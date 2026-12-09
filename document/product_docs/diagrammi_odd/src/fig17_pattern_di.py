"""Figura 17 - Pattern Dependency Injection (service, DAO e data)."""
import sys
from um import *

s = SVG(920, 560, "fig17-di", "Pattern Dependency Injection",
        "I service ricevono DAO e orologio dal costruttore: in produzione li crea il factory usato da FastAPI "
        "Depends, nei test vengono passati DAO in memoria e una data fissa.")
ct = U(s, 40, 40, 250, "«controller»", "profile_controller", [], ["service: ProfileServiceDep"])
fa = U(s, 340, 40, 270, "«factory · Depends»", "get_profile_service", [], ["(db: DbSession) -> ProfileService"],
       role="injector")
ts = U(s, 660, 40, 220, "«test»", "test di unità", [], ["ProfileService(dao finti)"], kind="external",
       role="injector")
ps = U(s, 340, 200, 540, "«service»", "ProfileService",
       ["- users: UserDAO · profiles: FinancialProfileDAO", "- snapshots: BalanceSnapshotReader · export: UserDataExportDAO"],
       ["+ __init__(users, profiles, snapshots, export)"], kind="focal", role="client")
yb = ps.bottom + 56
rd = U(s, 340, yb, 270, "«DAO»", "DAO reali (SS8)", [], ["UserDAO(db), FinancialProfileDAO(db) ..."],
       role="dipendenza")
fd = U(s, 660, yb, 220, "«test»", "DAO in memoria", [], ["stesse operazioni, nessun DB"], kind="external")
s.edge([(ct.right, 92), (fa.x, 92)])
s.label((ct.right + fa.x) / 2, 84, "Depends")
s.edge([(fa.cx, fa.bottom), (fa.cx, ps.y)])
s.label(fa.cx + 6, (fa.bottom + ps.y) / 2 + 4, "crea", anchor="start")
s.edge([(ts.cx, ts.bottom), (ts.cx, ps.y)])
s.edge([(ps.x + 135, ps.bottom), (ps.x + 135, rd.y)])
s.edge([(ps.x + 430, ps.bottom), (ps.x + 430, fd.y)])
s.label(ps.x + 430 + 6, (ps.bottom + fd.y) / 2 + 4, "nei test", anchor="start")
note(s, 40, 230, ["Allo stesso modo i service", "ricevono today() (data di", "Europe/Rome): i test usano", "una data fissa e verificano",
                  "con esattezza i casi limite", "sulle date."])
y = rd.bottom + 40
s.legend(y, [("dep", "dipendenza «use»", None), ("box", "sostituto nei test", (EXT_FILL, EXT_STROKE))])
s.h = int(y + 44)
s.save(sys.argv[1])
