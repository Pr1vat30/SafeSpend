"""UCD Livello 1 - Contesto del sistema."""
import sys
from common import *

s = SVG(1000, 500, "ucd-livello1", "Use case diagram di livello 1",
        "Contesto di SafeSpend: l'Utente usa le cinque aree funzionali, lo Scheduler avvia le elaborazioni "
        "periodiche e Google Gemini API supporta la valutazione di una spesa.")
s.rect(320, 30, 360, 450, fill="#FAFCFD", stroke=ZONE, sw=1, rx=10, layer="zones")
s.text(500, 54, "Sistema SafeSpend", size=12.5, weight=700, color=TEAL_DARK, anchor="middle", layer="zones")
Y = [100, 180, 260, 340, 420]
A = UC(s, 500, Y[0], ["Gestire l'account", "e il profilo finanziario"], w=270)
B = UC(s, 500, Y[1], ["Gestire i dati finanziari"], w=270)
C = UC(s, 500, Y[2], ["Monitorare la situazione", "finanziaria"], w=270)
E = UC(s, 500, Y[3], ["Pianificare il risparmio"], w=270)
D = UC(s, 500, Y[4], ["Valutare la sostenibilità", "di una spesa"], w=270)
fan(s, actor(s, 150, 230, "Utente") and (164, 260), [A, B, C, E, D], right=True)
fan(s, actor(s, 850, 230, "Scheduler") and (836, 260), [B, C, E], right=False)
fan(s, actor(s, 850, 390, "Google Gemini API") and (836, 420), [D], right=False)
s.save(sys.argv[1])
