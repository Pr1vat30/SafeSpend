import sys
from classdiag import render
render("../spec/CD_UC_RF_PRE_5.puml", {
    "ChatUI": (1, 0), "ProfileService": (2, 0), "FinancialProfile": (3, 0),
    "FunctionResult": (0, 1), "AssistantService": (1, 1), "GeminiAdapter": (2, 1), "GeminiReply": (3, 1),
    "AlternativeSimulator": (0, 2), "WhatIfSimulator": (1, 2), "CashFlowService": (2, 2), "FunctionCall": (3, 2),
    "Scenario": (1, 3), "Projection": (2, 3), "RiskLevel": (3, 3),
}, sys.argv[1], "CD_UC_RF_PRE_5", "Classi del caso d'uso Consultare l'Assistente Conversazionale.")
