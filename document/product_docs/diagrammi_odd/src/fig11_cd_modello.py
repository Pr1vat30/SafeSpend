"""Figura 11 - Class diagram ristrutturato, vista A: modelli ORM e associazioni."""
import sys
import classdiag
from classdiag import render

G = {"Achievement": (0, 0), "UserAchievement": (1, 0), "User": (2, 0), "FinancialProfile": (3, 0),
     "Goal": (0, 1), "RecurringRule": (1, 1), "Category": (2, 1), "Alert": (3, 1),
     "BalanceSnapshot": (0, 2), "Transaction": (1, 2), "PlannedTransaction": (2, 2)}
classdiag.GX, classdiag.GY = 90, 80
render("../spec/CD_modello.puml", G, sys.argv[1],
       "Class diagram ristrutturato – modelli e associazioni",
       "Modelli ORM di backend/app/models con attributi principali, associazioni e molteplicità. "
       "Ogni modello, tranne Achievement, appartiene a un User (id_user).",
       notes=[((3, 2), 0, 20, ["Ogni modello tranne Achievement", "appartiene a un User (id_user);",
                               "le associazioni con User sono", "omesse per leggibilità."])])
