"""Figura 13 - Pattern Data Access Object."""
import sys
from um import *

s = SVG(920, 520, "fig13-dao", "Pattern Data Access Object",
        "I servizi accedono ai dati solo tramite i DAO, che incapsulano le query SQLAlchemy sulla sessione "
        "asincrona condivisa e restituiscono modelli o valori di dominio.")
ts = U(s, 40, 40, 400, "«service»", "TransactionService", [],
       ["+ create_transaction(user_id, ...)", "+ list_transactions(user_id, ...)"], role="client")
ws = U(s, 480, 40, 400, "«service»", "WhatIfSimulator", [], ["+ submit_simulation(user_id, data)"], role="client")
td = U(s, 40, 200, 400, "«DAO»", "TransactionDAO", ["- db: AsyncSession"],
       ["+ add(t: Transaction): Transaction", "+ list(user_id, filtri): list[Transaction]",
        "+ calculated_balance(user_id): Decimal"], kind="focal", role="data access object")
sd = U(s, 480, 200, 400, "«DAO»", "SimulationDAO", ["- db: AsyncSession"],
       ["+ is_usable_expense_category(user_id,", "    id_category): bool"], kind="focal",
       role="data access object")
yb = max(td.bottom, sd.bottom) + 56
db = U(s, 40, yb, 840, "«SQLAlchemy»", "AsyncSession", [],
       ["flush() nei DAO · commit() o rollback() una sola volta in get_db, a fine richiesta"],
       kind="external", role="data source")
s.edge([(ts.cx, ts.bottom), (ts.cx, td.y)])
s.edge([(ws.cx, ws.bottom), (ws.cx, sd.y)])
s.edge([(td.cx, td.bottom), (td.cx, db.y)])
s.edge([(sd.cx, sd.bottom), (sd.cx, db.y)])
note(s, 40, db.bottom + 30, ["Ogni query filtra su id_user (RNF_SE_3); il servizio decide come usare il risultato."])
y = db.bottom + 60
s.legend(y, [("dep", "dipendenza «use»", None), ("box", "componente esterno", (EXT_FILL, EXT_STROKE))])
s.h = int(y + 44)
s.save(sys.argv[1])
