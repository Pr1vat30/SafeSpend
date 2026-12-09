"""SCD_PlannedTransaction (UC_RF_CF_1): ciclo di vita di un movimento pianificato."""
import sys
from common import *

s = SVG(1140, 590, "scd-plannedtransaction", "Statechart di PlannedTransaction",
        "Stati Prevista, In attesa di conferma, Registrata ed Eliminata di un movimento pianificato "
        "con gli eventi che li collegano.")

initial(s, 465, 30)
trans(s, [(465, 37), (465, 96)], ["createPlannedTransaction(data) [dati validi]",
                                   "oppure applyOption(option) dall'Alternative Simulator"], (453, 58), "end")
trans(s, [(630, 112), (860, 112)], ["runDailyChecks(date) [uscita, data = oggi]",
                                     "/ executeDuePlannedTransactions(date)"], (745, 82))
trans(s, [(630, 152), (860, 152)], ["confirmPlannedIncome(id) [entrata]"], (745, 172))
trans(s, [(360, 168), (360, 330)], ["runDailyChecks(date)", "[entrata, data superata", "senza conferma]"],
      (372, 232), "start")
trans(s, [(540, 330), (540, 168)], ["postponePlannedIncome(id,", "newDate) [newDate futura]"], (552, 238),
      "start")
trans(s, [(630, 370), (980, 370), (980, 152)], ["confirmPlannedIncome(id)"], (790, 360))
trans(s, [(300, 150), (250, 150), (250, 540), (300, 540)], ["deletePlannedTransaction(id)"], (240, 350), "end")
trans(s, [(465, 418), (465, 520)], ["deletePlannedTransaction(id)"], (477, 474), "start")
trans(s, [(980, 96), (980, 46)])
final(s, 980, 36)
trans(s, [(630, 540), (706, 540)])
final(s, 716, 540)

state(s, 300, 96, 330, 72, "Prevista", ["entry / inclusa nella proiezione",
                                        "updatePlannedTransaction(id, data) / ricalcola STS e proiezione"])
state(s, 860, 96, 240, 56, "Registrata", ["entry / crea la Transaction corrispondente"])
state(s, 300, 330, 330, 88, "In attesa di conferma", ["entry / esclusa dalla proiezione",
                                                     "entry / la dashboard chiede di confermare",
                                                     "l'incasso o di spostare la data"])
state(s, 300, 520, 330, 40, "Eliminata")
s.save(sys.argv[1])
