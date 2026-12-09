"""Figura 16 - Pattern Unit of Work (Scheduler)."""
import sys
from um import *

s = SVG(920, 560, "fig16-uow", "Pattern Unit of Work – Scheduler",
        "SchedulerService apre una Unit of Work per ogni voce: database_unit_of_work fornisce un SchedulerDAO "
        "sulla propria sessione e conferma o annulla le modifiche alla chiusura del blocco.")
sc = U(s, 40, 40, 380, "«service»", "SchedulerService", [],
       ["+ run_daily(unit_of_work, today): SchedulerReport", "+ process_rule(dao, rule, today)"], role="client")
uw = U(s, 500, 40, 380, "«interface»", "UnitOfWork", [], ["+ __call__(): AsyncContextManager[SchedulerDAO]"],
       italic=True, role="unit of work")
du = U(s, 500, 200, 380, "«funzione»", "database_unit_of_work", [],
       ["async with AsyncSessionLocal() as session:", "  yield SchedulerDAO(session)",
        "  commit() a fine blocco, rollback() su errore"], kind="focal", role="unit of work concreta")
sd = U(s, 40, 200, 400, "«DAO»", "SchedulerDAO", ["- db: AsyncSession"],
       ["query dello Scheduler; INSERT idempotenti", "grazie ai vincoli UNIQUE"])
fk = U(s, 500, du.bottom + 50, 380, "«test»", "Unit of Work finta", [], ["yield DAO in memoria, senza database"],
       kind="external")
s.edge([(sc.right, 92), (uw.x, 92)])
s.label((sc.right + uw.x) / 2, 84, "per voce")
s.edge([(du.cx, du.y), (du.cx, uw.bottom)], color=INK, dash="5,4", head="tri", sw=1.1)
s.edge([(fk.right, fk.midy), (fk.right + 16, fk.midy), (fk.right + 16, uw.midy), (uw.right, uw.midy)],
       color=INK, dash="5,4", head="tri", sw=1.1)
s.edge([(du.x, du.midy), (sd.right, du.midy)])
s.label((du.x + sd.right) / 2, du.midy - 8, "crea")
s.edge([(sc.cx, sc.bottom), (sc.cx, sd.y)])
note(s, 40, sd.bottom + 34, ["Se una voce fallisce le altre restano confermate", "(RNF_AF_6) e nessuna resta a metà (RNF_AF_2);",
                             "la voce fallita è ripresa al ciclo successivo."])
y = fk.bottom + 40
s.legend(y, [("dep", "dipendenza «use»", None), ("realize", "realizzazione", None),
             ("box", "sostituto nei test", (EXT_FILL, EXT_STROKE))])
s.h = int(y + 44)
s.save(sys.argv[1])
