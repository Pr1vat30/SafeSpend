"""CD_SafeSpend: (A) modello delle entità e (B) package con classi Boundary/Control e dipendenze.

La versione con tutte le relazioni è in fig_CD_SafeSpend_completo.py.
"""
import re
import sys
import classdiag
from classdiag import parse, render
from common import SVG, TEAL_DARK, SOFT, INK, RULE

SPEC = "../spec/CD_SafeSpend.puml"
classes, rels, order = parse(SPEC)
ENT = ["User", "FinancialProfile", "Transaction", "Category", "BalanceSnapshot", "TransactionType",
       "RecurringRule", "PlannedTransaction", "Goal", "Alert", "Achievement", "DailySts"]

# ------------------------------------------------------------ pannello A
lines = ["@startuml"]
for n in ENT:
    c = classes[n]
    if c["kind"] == "enum":
        lines.append(f"enum {n} {{")
    else:
        lines.append(f"class {n} <<{c['stereo']}>> {{")
    lines += ["  " + a for a in c["attrs"]] + ["}"]
for r in rels:
    if r["a"] in ENT and r["b"] in ENT:
        ma = f'"{r["ma"]}" ' if r["ma"] else ""
        mb = f'"{r["mb"]}" ' if r["mb"] else ""
        lab = f' : {r["label"]}' if r["label"] else ""
        lines.append(f'{r["a"]} {ma}{r["arrow"]} {mb}{r["b"]}{lab}')
lines.append("@enduml")
open("/tmp/cd_ent.puml" if False else "../spec/.CD_SafeSpend_entita.puml", "w").write("\n".join(lines))
GA = {"FinancialProfile": (0, 0), "Alert": (1, 0), "Achievement": (2, 0),
      "Goal": (0, 1), "User": (1, 1), "BalanceSnapshot": (2, 1),
      "RecurringRule": (0, 2), "Category": (1, 2), "PlannedTransaction": (2, 2),
      "TransactionType": (0, 3), "Transaction": (1, 3), "DailySts": (3, 0)}
sa = render("../spec/.CD_SafeSpend_entita.puml", GA, "../svg/.cd_a.svg", "A", "A")

# ------------------------------------------------------------ pannello B
PKG = {
    "Account e profilo": ["ProfileUI", "AuthService", "ProfileService"],
    "Proiezione e dashboard": ["DashboardUI", "CalendarUI", "CashFlowService", "ForecastEngine", "Projection",
                               "ProjectedMovement", "RiskLevel"],
    "Transazioni e saldo": ["TransactionUI", "ReconciliationUI", "TransactionService", "OcrService",
                            "CategoryService", "ReconciliationService"],
    "Ricorrenze e pianificazione": ["RecurringRuleUI", "RecurringRuleService", "PlannedTransactionService"],
    "Simulazioni e alternative": ["SimulationUI", "WhatIfSimulator", "AlternativeSimulator", "Scenario",
                                  "PaymentOption"],
    "Obiettivi di risparmio": ["GoalUI", "GoalService"],
    "Verifiche periodiche": ["Scheduler", "AlertService", "AchievementUI", "AchievementService"],
    "Assistente conversazionale": ["ChatUI", "AssistantService", "GeminiAdapter", "FunctionCall",
                                   "FunctionResult"],
}
ENT_PKG = {"User": "Account e profilo", "FinancialProfile": "Account e profilo",
           "Transaction": "Transazioni e saldo", "Category": "Transazioni e saldo",
           "BalanceSnapshot": "Transazioni e saldo", "TransactionType": "Transazioni e saldo",
           "RecurringRule": "Ricorrenze e pianificazione", "PlannedTransaction": "Ricorrenze e pianificazione",
           "Goal": "Obiettivi di risparmio", "Alert": "Verifiche periodiche", "Achievement": "Verifiche periodiche",
           "DailySts": "Verifiche periodiche"}
where = {c: p for p, cs in PKG.items() for c in cs}
where.update(ENT_PKG)
ALIAS = {p: "P%d" % i for i, p in enumerate(PKG)}
deps = {}
for r in rels:
    a, b = r["a"], r["b"]
    if a in ENT:          # le associazioni tra entità sono nel pannello A
        continue
    pa, pb = where[a], where[b]
    if pa == pb:
        continue
    deps.setdefault((pa, pb), []).append(b)
LABELS = {
    ("Proiezione e dashboard", "Account e profilo"): "impostazioni, orizzonte",
    ("Proiezione e dashboard", "Transazioni e saldo"): "legge B₀ e storico",
    ("Proiezione e dashboard", "Ricorrenze e pianificazione"): "voci e movimenti",
    ("Proiezione e dashboard", "Verifiche periodiche"): "alert attivi",
    ("Ricorrenze e pianificazione", "Simulazioni e alternative"): "anteprima",
    ("Simulazioni e alternative", "Proiezione e dashboard"): "calcolo",
    ("Simulazioni e alternative", "Ricorrenze e pianificazione"): "applica la modalità",
    ("Obiettivi di risparmio", "Simulazioni e alternative"): "sostenibilità",
    ("Obiettivi di risparmio", "Ricorrenze e pianificazione"): "accantonamento",
    ("Verifiche periodiche", "Ricorrenze e pianificazione"): "occorrenze e uscite",
    ("Verifiche periodiche", "Obiettivi di risparmio"): "checkGoalStatus",
    ("Verifiche periodiche", "Transazioni e saldo"): "riconciliazioni",
    ("Verifiche periodiche", "Proiezione e dashboard"): "proiezione",
    ("Assistente conversazionale", "Proiezione e dashboard"): "funzioni",
    ("Assistente conversazionale", "Simulazioni e alternative"): "funzioni",
    ("Assistente conversazionale", "Account e profilo"): "consenso",
}
lines = ["@startuml"]
for p, cs in PKG.items():
    lines.append(f"class {ALIAS[p]} <<package>> {{")
    for c in cs:
        st = classes[c]["stereo"] or "enumeration"
        lines.append(f"  {c} ({st.replace('Entity in memoria', 'in memoria')})")
    lines.append("}")
for (pa, pb), _ in deps.items():
    lab = LABELS.get((pa, pb), "")
    lines.append(f"{ALIAS[pa]} ..> {ALIAS[pb]}" + (f" : {lab}" if lab else ""))
lines.append("@enduml")
open("../spec/.CD_SafeSpend_package.puml", "w").write("\n".join(lines))
GB = {ALIAS["Assistente conversazionale"]: (0, 0), ALIAS["Verifiche periodiche"]: (1, 0),
      ALIAS["Obiettivi di risparmio"]: (2, 0),
      ALIAS["Ricorrenze e pianificazione"]: (1, 1), ALIAS["Simulazioni e alternative"]: (2, 1),
      ALIAS["Account e profilo"]: (0, 2), ALIAS["Proiezione e dashboard"]: (1, 2),
      ALIAS["Transazioni e saldo"]: (2, 2)}
classdiag.GX, classdiag.GY = 110, 84
sb = render("../spec/.CD_SafeSpend_package.puml", GB, "../svg/.cd_b.svg", "B", "B")

# ------------------------------------------------------------ composizione
def inner(path):
    t = open(path, encoding="utf-8").read()
    w, h = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', t).groups())
    body = t[t.index("</defs>") + len("</defs>"):t.rindex("</svg>")]
    defs = t[t.index("<defs>"):t.index("</defs>") + len("</defs>")]
    return w, h, body, defs


wa, ha, ba, defs = inner("../svg/.cd_a.svg")
wb, hb, bb, _ = inner("../svg/.cd_b.svg")
for name, alias in ALIAS.items():
    bb = bb.replace(f">{alias}</text>", f">{name}</text>")
W = max(wa, wb)
H = 40 + ha + 60 + hb
out = SVG(round(W), round(H), "cd-safespend", "Class diagram complessivo di SafeSpend",
          "Pannello A: entità persistenti con associazioni e molteplicità. Pannello B: classi Boundary e Control "
          "raggruppate per area, con le dipendenze tra le aree.")
out.text(40, 30, "A · MODELLO DELLE ENTITÀ", size=11, weight=700, mono=True, color=TEAL_DARK, layer="top",
         spacing="0.1em")
out.raw(f'<svg x="{(W - wa) / 2}" y="40" width="{wa}" height="{ha}" viewBox="0 0 {wa} {ha}">{ba}</svg>', "top")
yb = 40 + ha + 20
out.raw(f'<line x1="40" y1="{yb}" x2="{W - 40}" y2="{yb}" stroke="{RULE}"/>', "top")
out.text(40, yb + 30, "B · CLASSI BOUNDARY E CONTROL PER AREA E DIPENDENZE TRA LE AREE", size=11, weight=700,
         mono=True, color=TEAL_DARK, layer="top", spacing="0.1em")
out.raw(f'<svg x="{(W - wb) / 2}" y="{yb + 40}" width="{wb}" height="{hb}" viewBox="0 0 {wb} {hb}">{bb}</svg>', "top")
svg = out.render().replace("<defs>", defs + "<defs>", 1)
open(sys.argv[1], "w", encoding="utf-8").write(svg)
