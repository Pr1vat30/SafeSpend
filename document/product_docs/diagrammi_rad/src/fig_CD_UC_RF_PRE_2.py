import sys
from classdiag import render
render("../spec/CD_UC_RF_PRE_2.puml", {
    "SimulationUI": (0, 0),
    "WhatIfSimulator": (0, 1), "Scenario": (1, 1),
    "CashFlowService": (0, 2), "ProfileService": (1, 2), "FinancialProfile": (2, 2),
    "ForecastEngine": (0, 3), "Projection": (1, 3), "RiskLevel": (2, 3),
}, sys.argv[1], "CD_UC_RF_PRE_2", "Classi del caso d'uso Simulare una Spesa.")
