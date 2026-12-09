"""UCD Livello 2 - Aree funzionali."""
import sys
from common import *

s = SVG(1000, 1240, "ucd-livello2", "Use case diagram di livello 2",
        "Casi d'uso di SafeSpend raggruppati nelle cinque aree funzionali, con le associazioni a Utente, "
        "Scheduler e Google Gemini API e le relazioni «extend».")
X0, X1, CX = 260, 740, 500
y = 70
bands = [
    ("Gestire l'account e il profilo finanziario", [(["Gestire l'account"], None),
                                                  (["Configurare il profilo finanziario"], None)], []),
    ("Gestire i dati finanziari", [(["Gestire le transazioni"], None), (["Riconciliare il saldo"], None),
                                   (["Gestire le voci ricorrenti"], None),
                                   (["Gestire entrate e uscite pianificate"], None)], [2, 3]),
    ("Monitorare la situazione finanziaria", [(["Consultare il calendario"], None),
                                              (["Ricevere e gestire un alert di rischio"], None),
                                              (["Ricevere il promemoria di riconciliazione"], None),
                                              (["Ricevere un achievement"], None),
                                              (["Consultare la proiezione del saldo e lo STS"], None)], [1, 2, 3]),
    ("Valutare la sostenibilità di una spesa", [(["Simulare una spesa"], None),
                                                (["Confrontare alternative di acquisto"], None),
                                                (["Consultare l'assistente conversazionale"], None)], []),
    ("Pianificare il risparmio", [(["Gestire gli obiettivi e", "consultarne l'avanzamento"], None)], [0]),
]
all_ucs = []
for title, items, sched in bands:
    ucs, y1, ym = ucd_band(s, X0, X1, y, title, items, CX, w=310)
    all_ucs.append(ucs)
    fan(s, actor(s, 110, ym - 36, "Utente") and (124, ym - 6), ucs, right=True)
    if sched:
        fan(s, actor(s, 890, ym - 36, "Scheduler") and (876, ym - 6), [ucs[i] for i in sched], right=False)
    if title.startswith("Valutare"):
        g = ucs[2]
        fan(s, actor(s, 890, g.cy - 30, "Google\nGemini API") and (876, g.cy), [g], right=False)
    y = y1 + 26
s.rect(X0 - 30, 26, X1 - X0 + 60, y - 26 + 4, fill="#FAFCFD", stroke=ZONE, sw=1.2, rx=12, layer="zones")
s.layers["zones"].insert(0, s.layers["zones"].pop())
s.text(CX, 52, "Sistema SafeSpend", size=12.5, weight=700, color=TEAL_DARK, anchor="middle", layer="zones")
mon, val = all_ucs[2], all_ucs[3]
extend(s, val[0], mon[4])
extend(s, val[1], val[0], "left")
s.h = round(y + 20)
s.save(sys.argv[1])
