"""SCD_Scenario (UC_RF_PRE_2): ciclo di vita di uno scenario What-if in memoria."""
import sys
from common import *

s = SVG(1200, 570, "scd-scenario", "Statechart di Scenario",
        "Uno scenario è creato in memoria, valutato come Sostenibile, Attenzione o Critico, eventualmente "
        "usato come base del confronto e infine scartato senza essere mai salvato.")

# stato composito Valutato
s.rect(520, 60, 654, 236, fill=PAPER, stroke="none", sw=0, rx=14, layer="zones")
s.rect(520, 60, 654, 236, fill="#FAFCFD", stroke=TEAL_DARK, sw=1.3, rx=14, layer="zones")
s.text(536, 82, "Valutato", size=12.5, weight=600, layer="zones")
cx = 832
initial(s, cx, 92)
trans(s, [(cx, 99), (cx, 127)])
decision(s, cx, 140)
trans(s, [(cx - 13, 140), (621, 140), (621, 210)], ["[Saldo Minimo ≥ Safety Buffer]"], (720, 130))
trans(s, [(cx + 13, 140), (1058, 140), (1058, 210)], ["[Saldo Minimo < 0]"], (950, 130))
trans(s, [(cx, 153), (cx, 210)], ["[0 ≤ Saldo Minimo < Safety Buffer]"], (842, 186), "start")
state(s, 536, 210, 170, 58, "Sostenibile", ["entry / etichetta verde"])
state(s, 722, 210, 220, 72, "Attenzione", ["entry / evidenzia la Data Critica",
                                          "entry / evidenzia \"Confronta alternative\""])
state(s, 958, 210, 200, 72, "Critico", ["entry / evidenzia la Data Critica",
                                       "entry / evidenzia \"Confronta altern.\""])

initial(s, 210, 40)
trans(s, [(210, 47), (210, 110)], ["createScenario(amount, date, category)", "[parametri validi]"],
      (222, 68), "start")
trans(s, [(360, 132), (520, 132)], ["evaluateScenario(s)", "/ calculateCashFlow(s),", "classifyRisk(p)"],
      (440, 88))
trans(s, [(160, 182), (160, 449), (400, 449)], ["discardScenario(s)", "[calcolo non riuscito]"], (172, 310),
      "start")
trans(s, [(620, 296), (620, 420)], ["discardScenario(s)", "[chiusura della simulazione]"], (608, 352), "end")
trans(s, [(1000, 296), (1000, 400)], ["confrontaAlternative()"], (1010, 352), "start")
trans(s, [(860, 449), (700, 449)], ["discardScenario(s) [confronto", "chiuso o modalità applicata]"], (780, 476))
trans(s, [(550, 478), (550, 512)])
final(s, 550, 522)

state(s, 60, 110, 300, 72, "Creato", ["entry / alloca lo scenario in memoria",
                                      "(nessuna scrittura sul database)"])
state(s, 400, 420, 300, 58, "Scartato", ["entry / rilascia la memoria"])
state(s, 860, 400, 320, 72, "Base del confronto", ["entry / usato come modalità \"immediata\"",
                                                   "di compareAlternatives() (UC_RF_PRE_3)"])
lines_text(s, 860, 512, ["Lo scenario non viene mai salvato: \"Applica\" crea",
                         "una PlannedTransaction o una RecurringRule (RNF_AF_1)."], size=10.5, color=SOFT,
           mask=False, italic=True)
s.save(sys.argv[1])
