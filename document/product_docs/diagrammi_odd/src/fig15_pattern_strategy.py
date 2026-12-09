"""Figura 15 - Pattern Strategy (previsione delle spese variabili)."""
import sys
from um import *

s = SVG(920, 480, "fig15-strategy", "Pattern Strategy – previsione delle spese variabili",
        "ForecastEngine delega la stima di ogni categoria a una ForecastStrategy intercambiabile; "
        "PercentileStrategy è la strategia configurata con FORECAST_STRATEGY.")
fe = U(s, 40, 40, 380, "«service»", "ForecastEngine", ["- strategy: ForecastStrategy"],
       ["+ forecast_daily_expenses(user_id,", "    as_of, horizon_days)"], kind="focal", role="context")
fs = U(s, 500, 40, 380, "«interface»", "ForecastStrategy", [],
       ["+ estimate(daily_expenses: list[Decimal]): Decimal"], italic=True, role="strategy")
ps = U(s, 560, 210, 320, "«strategy»", "PercentileStrategy", ["- percentile: int = 75"],
       ["+ estimate(daily_expenses): Decimal"], role="concrete strategy")
cf = U(s, 40, 230, 380, "«service»", "CashFlowService", [], ["+ calculate_cash_flow(user_id, ...)"],
       role="client")
s.edge([(fe.right, 92), (fs.x, 92)], color=INK, dash=None, head="open", start="diamond", sw=1.1)
s.label((fe.right + fs.x) / 2, 84, "1", color=INK)
s.edge([(ps.cx, ps.y), (ps.cx, fs.bottom)], color=INK, dash="5,4", head="tri", sw=1.1)
s.edge([(cf.cx, cf.y), (cf.cx, fe.bottom)])
note(s, 40, cf.bottom + 34, ["Un nuovo algoritmo implementa estimate e si registra tra le strategie",
                             "disponibili: ForecastEngine e CashFlowService non cambiano."])
y = cf.bottom + 90
s.legend(y, [("assoc", "aggregazione", None), ("realize", "realizzazione", None),
             ("dep", "dipendenza «use»", None)])
s.h = int(y + 44)
s.save(sys.argv[1])
