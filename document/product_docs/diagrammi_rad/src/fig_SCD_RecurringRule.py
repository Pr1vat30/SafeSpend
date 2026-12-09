"""SCD_RecurringRule (UC_RF_CF_2): ciclo di vita di una voce ricorrente."""
import sys
from common import *

s = SVG(1040, 570, "scd-recurringrule", "Statechart di RecurringRule",
        "Stati Attiva, Sospesa, Terminata ed Eliminata di una voce ricorrente con gli eventi che li collegano.")

DONE = ["runDailyChecks(date)", "[data di fine superata]"]
initial(s, 260, 30)
trans(s, [(260, 37), (260, 100)], ["createRule(data) [anteprima confermata", "e salvataggio riuscito]"],
      (272, 58), "start")
trans(s, [(440, 124), (680, 124)], ["suspendRule(id)"], (560, 114))
trans(s, [(680, 160), (440, 160)], ["resumeRule(id) [data di fine non superata]",
                                     "/ riprende dalla prossima occorrenza futura"], (560, 180))
trans(s, [(380, 202), (380, 329), (420, 329)], DONE, (370, 258), "end")
trans(s, [(740, 172), (740, 329), (700, 329)], DONE, (752, 258), "start")
trans(s, [(140, 202), (140, 469), (340, 469)], ["deleteRule(id)"], (240, 459))
trans(s, [(940, 172), (940, 469), (780, 469)], ["deleteRule(id)"], (860, 459))
trans(s, [(560, 358), (560, 440)], ["deleteRule(id)"], (572, 404), "start")
trans(s, [(560, 300), (560, 276)])
final(s, 560, 266)
trans(s, [(560, 498), (560, 532)])
final(s, 560, 542)

state(s, 80, 100, 360, 102, "Attiva", ["entry / ricalcola STS e proiezione",
                                       "do / registerDueOccurrences(date): registra come",
                                       "Transaction ogni occorrenza, una sola volta (RNF_AF_6)",
                                       "updateRule(id, data) / vale per le occorrenze future"])
state(s, 680, 100, 320, 72, "Sospesa", ["entry / esclusa dalla proiezione, ricalcola STS",
                                        "updateRule(id, data) / vale per le occorrenze future"])
state(s, 420, 300, 280, 58, "Terminata", ["entry / nessuna nuova occorrenza"])
state(s, 340, 440, 440, 58, "Eliminata", ["entry / le transazioni già registrate restano invariate"])
s.save(sys.argv[1])
