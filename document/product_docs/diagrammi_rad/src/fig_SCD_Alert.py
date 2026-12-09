"""SCD_Alert (UC_RF_CG_3): ciclo di vita di un alert."""
import sys
from common import *

s = SVG(1060, 450, "scd-alert", "Statechart di Alert",
        "Stati Attivo, Letto e Risolto di un alert con gli eventi della verifica giornaliera e della lettura.")

KEEP = ["evaluateAlerts(p, previous) [condizione ancora vera]", "/ aggiorna messaggio e importi"]
GONE = ["evaluateAlerts(p, previous)", "[condizione non più vera]"]
initial(s, 240, 30)
trans(s, [(240, 37), (240, 110)], ["evaluateAlerts(p, previous) [condizione vera e nessun",
                                    "alert dello stesso tipo attivo o letto]"], (252, 58), "start")
trans(s, [(420, 150), (640, 150)], ["markAsRead(id)"], (530, 140))
trans(s, [(240, 210), (240, 349), (330, 349)], GONE, (252, 270), "start")
trans(s, [(820, 210), (820, 349), (730, 349)], GONE, (808, 270), "end")
trans(s, [(530, 378), (530, 404)])
final(s, 530, 414)

state(s, 60, 110, 360, 100, "Attivo", ["entry / mostra l'alert in dashboard con il colore",
                                      "del rischio", KEEP[0], KEEP[1]])
state(s, 640, 110, 360, 100, "Letto", ["entry / apre la proiezione con la Data Critica",
                                      "evidenziata", KEEP[0], KEEP[1]])
state(s, 330, 320, 400, 58, "Risolto", ["entry / rimuove l'alert dalla dashboard, registra resolved_at"])
s.save(sys.argv[1])
