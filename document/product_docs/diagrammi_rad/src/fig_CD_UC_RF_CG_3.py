import sys
from classdiag import render
render("../spec/CD_UC_RF_CG_3.puml", {
    "Scheduler": (0, 0), "TransactionService": (1, 0), "DashboardUI": (2, 0),
    "CashFlowService": (0, 1), "AlertService": (1, 1), "DailySts": (2, 1),
    "Projection": (0, 2), "Alert": (1, 2),
    "AlertType": (1, 3), "AlertStatus": (2, 3),
}, sys.argv[1], "CD_UC_RF_CG_3", "Classi del caso d'uso Ricevere e Gestire un Alert di Rischio.",
    notes=[((0, 3), 0, 30, ["Vale anche per gli altri controller che modificano i dati",
                                             "(voci ricorrenti, movimenti pianificati, riconciliazione)."]),
           ((2, 2), 0, 30, ["Il colore dell'alert in dashboard è quello del",
                              "livello di rischio della proiezione corrente."])])
