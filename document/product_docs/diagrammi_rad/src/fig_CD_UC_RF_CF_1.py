import sys
from classdiag import render
render("../spec/CD_UC_RF_CF_1.puml", {
    "AlertService": (0, 0), "DashboardUI": (1, 0), "ProfileService": (2, 0), "FinancialProfile": (3, 0),
    "ForecastEngine": (0, 1), "CashFlowService": (1, 1), "BalanceSnapshot": (2, 1), "Transaction": (3, 1),
    "ExpenseEstimate": (0, 2), "Projection": (1, 2), "RecurringRule": (2, 2), "PlannedTransaction": (3, 2),
    "MovementSource": (0, 3), "ProjectedMovement": (1, 3), "RiskLevel": (2, 3),
}, sys.argv[1], "CD_UC_RF_CF_1", "Classi del caso d'uso Consultare la Proiezione del Saldo e lo STS.")
