"""Figura 7 - Strategy Pattern applicato al ForecastEngine (UML class diagram)."""
import sys
from dd import *

s = SVG(920, 552, "fig7-strategy", "Strategy Pattern applicato al ForecastEngine",
        "Il ForecastEngine delega la stima delle uscite variabili a una ForecastStrategy "
        "intercambiabile: PercentileStrategy è la strategia predefinita, MovingAverageStrategy "
        "un esempio di alternativa; entrambe stimano la spesa giornaliera di una categoria.")

LH = 16


def uml(x, y, w, stereo, name, attrs, ops, kind="normal", italic=False):
    h = 44 + (len(attrs) * LH + 10 if attrs else 0) + (len(ops) * LH + 10 if ops else 0)
    fill, stroke, sw = {"normal": (FILL, TEAL, 1), "focal": (TINT, TEAL_DARK, 1.6)}[kind]
    s.rect(x, y, w, h, fill=PAPER, stroke="none", sw=0)
    s.rect(x, y, w, h, fill=fill, stroke=stroke, sw=sw)
    s.text(x + w / 2, y + 17, stereo, size=9.5, color=TEAL, mono=True, anchor="middle")
    s.text(x + w / 2, y + 34, name, size=13, weight=600, anchor="middle", italic=italic)
    yy = y + 44
    for comp in (attrs, ops):
        if not comp:
            continue
        s.raw(f'<line x1="{x}" y1="{yy}" x2="{x + w}" y2="{yy}" stroke="{stroke}" stroke-width="0.8"/>')
        for i, line in enumerate(comp):
            ind = (len(line) - len(line.lstrip())) * 10 * 0.6
            s.text(x + 12 + ind, yy + 16 + i * LH, line.lstrip(), size=10, mono=True)
        yy += len(comp) * LH + 10
    return h


# ---------------------------------------------------------------- archi
# ForecastEngine o-> ForecastStrategy (aggregazione, molteplicità 1)
s.edge([(432, 92), (500, 92)], color=INK, dash=None, head="open", start="diamond", sw=1.1)
s.label(466, 82, "STRATEGY", color=INK)
s.label(492, 108, "1", color=INK)
# realizzazioni
s.edge([(724, 200), (724, 126)], color=INK, dash="5,4", head="tri", sw=1.1)
s.edge([(888, 408), (904, 408), (904, 100), (888, 100)], color=INK, dash="5,4", head="tri", sw=1.1)

# ---------------------------------------------------------------- classi
uml(32, 40, 400, "«Control»", "ForecastEngine",
    ["- strategy: ForecastStrategy"],
    ["+ forecast_daily_expenses(userId, asOf,",
     "      horizonDays): Map<Date, Decimal>"])
uml(500, 40, 388, "«interface»", "ForecastStrategy", [],
    ["+ estimate(dailyExpenses: List<Decimal>): Decimal"],
    kind="focal", italic=True)
uml(560, 200, 328, "«predefinita»", "PercentileStrategy",
    ["- percentile: int = 75", "- windowDays: int = 90", "- minHistoryDays: int = 30"],
    ["+ estimate(dailyExpenses): Decimal"])
uml(560, 360, 328, "«esempio»", "MovingAverageStrategy",
    ["- windowDays: int"], ["+ estimate(dailyExpenses): Decimal"])

s.text(32, 240, "La stima è calcolata per categoria sulla spesa", size=10.5, color=SOFT, italic=True)
s.text(32, 255, "giornaliera degli ultimi 90 giorni. Con meno di 30", size=10.5, color=SOFT, italic=True)
s.text(32, 270, "giorni di storico la stima usa la stima mensile", size=10.5, color=SOFT, italic=True)
s.text(32, 285, "del profilo finanziario (RF_PRE_1).", size=10.5, color=SOFT, italic=True)
s.text(32, 315, "La strategia usata è scelta con l'impostazione", size=10.5, color=SOFT, italic=True)
s.text(32, 330, "FORECAST_STRATEGY (predefinita: percentile).", size=10.5, color=SOFT, italic=True)

s.legend(492, [
    ("assoc", "aggregazione", None),
    ("realize", "realizzazione dell'interfaccia", None),
])
s.save(sys.argv[1])
