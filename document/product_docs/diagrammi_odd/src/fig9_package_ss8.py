"""Figura 9 - Package di SS8 (Gestione Accesso al Database)."""
import sys
from pk import *

s = SVG(920, 520, "fig9-ss8", "Package di SS8 – Gestione Accesso al Database",
        "Un DAO per entità, raggruppati per sottosistema; tutti usano la sessione asincrona di config/database "
        "verso PostgreSQL 18 e restituiscono i modelli ORM.")
R1 = 40
usr = at(s, 0, 4, R1, "SS1 – SS7 · SS9", ["service/ di ogni sottosistema"], kind="external")
R2 = below(usr)
dao = at(s, 0, 4, R2, "dao/", ["profile/: UserDAO, FinancialProfileDAO, UserDataExportDAO",
                               "transaction/: TransactionDAO, CategoryDAO, BalanceSnapshotDAO",
                               "recurring_rule/: RecurringRuleDAO · planned_transaction/: PlannedTransactionDAO",
                               "cashflow/: CashFlowDAO · alert/: AlertDAO, DailyStsDAO · goal/: GoalDAO",
                               "achievement/ · scheduler/ · simulation/ · dashboard/"], kind="focal")
R3 = below(dao)
cfg = at(s, 0, 1, R3, "config/", ["database.py", "engine · AsyncSessionLocal", "get_db"])
mod = at(s, 1, 2, R3, "models/", ["un modello ORM per tabella", "(common/base.py: Base)"])
pg = at(s, 3, 1, R3, "PostgreSQL 18", ["database SafeSpend"], kind="store")

s.edge([(usr.cx, usr.bottom), (usr.cx, dao.top)])
s.edge([(cfg.cx, dao.bottom), (cfg.cx, cfg.top)])
s.edge([(mod.cx, dao.bottom), (mod.cx, mod.top)])
yb = cfg.bottom + 20
s.edge([(cfg.cx, cfg.bottom), (cfg.cx, yb), (pg.cx, yb), (pg.cx, pg.bottom)], color=ACCENT)
s.label((mod.right + pg.x) / 2 + 40, yb - 8, "asyncpg", color=ACCENT)
finish(s, max(cfg.bottom, pg.bottom) + 20, [("dep", "dipendenza «use»", None),
       ("dep-accent", "connessione asincrona al database", None),
       ("box", "sottosistemi utilizzatori", (EXT_FILL, EXT_STROKE))])
s.save(sys.argv[1])
