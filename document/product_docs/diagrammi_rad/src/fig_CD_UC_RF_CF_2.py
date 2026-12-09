import sys
from classdiag import render
render("../spec/CD_UC_RF_CF_2.puml", {
    "RecurringRuleUI": (0, 0), "Scheduler": (1, 0),
    "RecurringRuleService": (0, 1), "WhatIfSimulator": (1, 1), "Scenario": (2, 1),
    "RecurringRule": (0, 2), "CashFlowService": (1, 2), "Projection": (2, 2),
    "Transaction": (0, 3), "Category": (1, 3), "Frequency": (2, 3), "RuleStatus": (3, 3),
}, sys.argv[1], "CD_UC_RF_CF_2", "Classi del caso d'uso Gestire una Voce Ricorrente.")
