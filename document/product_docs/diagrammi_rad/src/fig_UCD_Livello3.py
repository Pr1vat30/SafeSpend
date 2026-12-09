"""UCD Livello 3 - Casi d'uso e requisiti."""
import sys
from common import *

s = SVG(1100, 1400, "ucd-livello3", "Use case diagram di livello 3",
        "Casi d'uso di dettaglio di SafeSpend con i requisiti funzionali di riferimento, le associazioni agli "
        "attori e le relazioni «extend».")
X0, X1, CX = 290, 810, 550
bands = [
    ("Gestire l'account e il profilo finanziario", [
        (["Registrarsi"], "RF_AUT_1"), (["Accedere e uscire"], "RF_AUT_2, RF_AUT_3"),
        (["Cancellare l'account"], "RF_AUT_4"),
        (["Configurare profilo e Safety Buffer"], "RF_AUT_5, RF_CF_3")], []),
    ("Gestire i dati finanziari", [
        (["Inserire una transazione"], "RF_TRA_1"),
        (["Inserire da scontrino o fattura (OCR)"], "RF_TRA_5"),
        (["Consultare, modificare o cancellare transazioni"], "RF_TRA_2-4"),
        (["Gestire le categorie"], "RF_TRA_6"), (["Riconciliare il saldo"], "RF_SAL_1"),
        (["Gestire una voce ricorrente"], "UC_RF_CF_2"),
        (["Gestire entrate e uscite pianificate"], "RF_CF_6")], [5, 6]),
    ("Monitorare la situazione finanziaria", [
        (["Consultare il calendario"], "RF_CG_1"),
        (["Ricevere e gestire un alert di rischio"], "UC_RF_CG_3"),
        (["Ricevere il promemoria di riconciliazione"], "RF_SAL_2"),
        (["Ricevere un achievement"], "RF_PRE_6"),
        (["Consultare la proiezione del saldo e lo STS"], "UC_RF_CF_1")], [1, 2, 3]),
    ("Valutare la sostenibilità di una spesa", [
        (["Simulare una spesa"], "UC_RF_PRE_2"),
        (["Confrontare alternative di acquisto"], "UC_RF_PRE_3"),
        (["Consultare l'assistente conversazionale"], "UC_RF_PRE_5")], []),
    ("Pianificare il risparmio", [
        (["Gestire gli obiettivi di risparmio"], "RF_OBI_1"),
        (["Consultare l'avanzamento degli obiettivi"], "RF_OBI_2")], [1]),
]
y = 70
res = []
for title, items, sched in bands:
    ucs, y1, ym = ucd_band(s, X0, X1, y, title, items, CX, w=340, sp=54)
    res.append(ucs)
    fan(s, actor(s, 120, ym - 36, "Utente") and (134, ym - 6), ucs, right=True, gap=8, step=14)
    if sched:
        tg = [ucs[i] for i in sched]
        yc = sum(u.cy for u in tg) / len(tg)
        fan(s, actor(s, 980, yc - 30, "Scheduler") and (966, yc), tg, right=False, gap=8, step=14)
    if title.startswith("Valutare"):
        g = ucs[2]
        fan(s, actor(s, 980, g.cy - 30, "Google\nGemini API") and (966, g.cy), [g], right=False)
    y = y1 + 22
s.rect(X0 - 30, 26, X1 - X0 + 60, y - 26 + 4, fill="#FAFCFD", stroke=ZONE, sw=1.2, rx=12, layer="zones")
s.layers["zones"].insert(0, s.layers["zones"].pop())
s.text(CX, 52, "Sistema SafeSpend", size=12.5, weight=700, color=TEAL_DARK, anchor="middle", layer="zones")
extend(s, res[1][1], res[1][0])
extend(s, res[3][0], res[2][4])
extend(s, res[3][1], res[3][0], "left")
s.h = round(y + 20)
s.save(sys.argv[1])
