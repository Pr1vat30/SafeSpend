import sys
import classdiag
from classdiag import render
classdiag.LIMIT = 4
classdiag.GX, classdiag.GY = 84, 70
G = {
    # Account e profilo / Proiezione e dashboard
    "ProfileUI": (0, 0), "AuthService": (1, 0), "ProfileService": (0, 1), "User": (1, 1),
    "FinancialProfile": (0, 2),
    "DashboardUI": (2, 0), "CalendarUI": (3, 0), "CashFlowService": (2, 1), "ForecastEngine": (3, 1),
    "Projection": (2, 2), "ProjectedMovement": (3, 2), "RiskLevel": (4, 2),
    # Transazioni e saldo / Ricorrenze e pianificazione
    "TransactionUI": (0, 3), "ReconciliationUI": (1, 3), "OcrService": (2, 3),
    "TransactionService": (0, 4), "ReconciliationService": (1, 4), "BalanceSnapshot": (2, 4),
    "TransactionType": (0, 5), "Transaction": (1, 5), "Category": (2, 5),
    "RecurringRuleUI": (3, 3), "RecurringRuleService": (3, 4), "RecurringRule": (3, 5),
    "PlannedTransactionService": (4, 4), "PlannedTransaction": (4, 5),
    # Simulazioni / Obiettivi / Verifiche periodiche
    "SimulationUI": (0, 6), "AlternativeSimulator": (1, 6), "WhatIfSimulator": (0, 7), "PaymentOption": (1, 7),
    "Scenario": (0, 8),
    "GoalUI": (2, 6), "GoalService": (2, 7), "Goal": (2, 8),
    "Scheduler": (3, 6), "AchievementUI": (4, 6), "AlertService": (3, 7), "AchievementService": (4, 7),
    "Alert": (3, 8), "Achievement": (4, 8), "DailySts": (3, 9),
    # Assistente conversazionale
    "ChatUI": (0, 9), "AssistantService": (1, 9), "GeminiAdapter": (2, 9),
    "FunctionCall": (1, 10), "FunctionResult": (2, 10),
}
P = [
    ("Account e profilo", ["ProfileUI", "AuthService", "ProfileService", "User", "FinancialProfile"]),
    ("Proiezione e dashboard", ["DashboardUI", "CalendarUI", "CashFlowService", "ForecastEngine", "Projection",
                                "ProjectedMovement", "RiskLevel"]),
    ("Transazioni e saldo", ["TransactionUI", "ReconciliationUI", "OcrService", "TransactionService",
                             "ReconciliationService", "BalanceSnapshot", "TransactionType", "Transaction",
                             "Category"]),
    ("Ricorrenze e pianificazione", ["RecurringRuleUI", "RecurringRuleService", "RecurringRule",
                                     "PlannedTransactionService", "PlannedTransaction"]),
    ("Simulazioni e alternative", ["SimulationUI", "AlternativeSimulator", "WhatIfSimulator", "PaymentOption",
                                   "Scenario"]),
    ("Obiettivi di risparmio", ["GoalUI", "GoalService", "Goal"]),
    ("Verifiche periodiche", ["Scheduler", "AchievementUI", "AlertService", "AchievementService", "Alert",
                              "Achievement", "DailySts"]),
    ("Assistente conversazionale", ["ChatUI", "AssistantService", "GeminiAdapter", "FunctionCall",
                                    "FunctionResult"]),
]
render("../spec/CD_SafeSpend.puml", G, sys.argv[1], "CD_SafeSpend (versione completa)",
       "Class diagram complessivo di SafeSpend: classi Boundary, Control ed Entity raggruppate per area.",
       packages=P, compact=True)
