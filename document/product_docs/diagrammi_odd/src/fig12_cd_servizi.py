"""Figura 12 - Class diagram ristrutturato, vista B: servizi per sottosistema e dipendenze."""
import sys
import classdiag
from classdiag import render

G = {"AssistantService": (0, 0), "GeminiAdapter": (1, 0),
     "WhatIfSimulator": (2, 0), "AlternativeSimulator": (3, 0),
     "DashboardService": (4, 0), "CalendarService": (5, 0),
     "ProfileService": (0, 1), "AuthService": (1, 1),
     "CashFlowService": (2, 1), "ForecastEngine": (3, 1), "AlertChecker": (4, 1), "AlertService": (5, 1),
     "AchievementService": (0, 2), "GoalService": (1, 2), "SchedulerService": (2, 2),
     "PlannedTransactionService": (0, 3), "RecurringRuleService": (1, 3),
     "TransactionService": (2, 3), "ReconciliationService": (3, 3), "OcrService": (4, 3)}
PK = [("SS7 Assistente", ["AssistantService", "GeminiAdapter"]),
      ("SS6 Simulazioni", ["WhatIfSimulator", "AlternativeSimulator"]),
      ("SS9 Dashboard", ["DashboardService", "CalendarService"]),
      ("SS1 Account e profilo", ["ProfileService", "AuthService"]),
      ("SS2 Cashflow, alert e Scheduler", ["CashFlowService", "ForecastEngine", "AlertChecker", "AlertService",
                                            "SchedulerService"]),
      ("SS3 Transazioni e ricorrenze", ["PlannedTransactionService", "RecurringRuleService",
                                        "TransactionService", "ReconciliationService", "OcrService"]),
      ("SS5", ["GoalService"]), ("SS4", ["AchievementService"])]
classdiag.GX, classdiag.GY = 70, 124
render("../spec/CD_servizi.puml", G, sys.argv[1],
       "Class diagram ristrutturato – servizi e dipendenze",
       "Classi di servizio raggruppate per sottosistema con le dipendenze «use» tra loro; "
       "tutte accedono al database tramite i DAO di SS8.", packages=PK, compact=True,
       notes=[((5, 3), 0, 24, ["Tutti i service accedono ai dati", "tramite i DAO di SS8."])])
