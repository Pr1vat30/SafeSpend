import sys
from classdiag import render
render("../spec/CD_UC_RF_PRE_3.puml", {
    "PlannedTransaction": (0, 0), "SimulationUI": (1, 0),
    "PlannedTransactionService": (0, 1), "AlternativeSimulator": (1, 1), "PaymentOption": (2, 1),
    "PaymentMode": (3, 1),
    "RecurringRuleService": (0, 2), "WhatIfSimulator": (1, 2), "Scenario": (2, 2),
    "RecurringRule": (0, 3), "CashFlowService": (1, 3), "Projection": (2, 3), "RiskLevel": (3, 3),
}, sys.argv[1], "CD_UC_RF_PRE_3", "Classi del caso d'uso Confrontare Alternative di Acquisto.")
