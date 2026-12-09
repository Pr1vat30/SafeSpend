"""Figura 2 - Diagramma architetturale (tre livelli, Modular Monolith)."""
import sys
from dd import *

s = SVG(944, 1000, "fig2-architettura", "Architettura a tre livelli di SafeSpend",
        "Il browser chiama via HTTPS l'API Layer del backend FastAPI, che instrada le richieste "
        "ai moduli SS1-SS7 e SS9; SS1-SS5 e SS9 accedono a PostgreSQL tramite i DAO di SS8 e SS7 usa "
        "Google Gemini API tramite il GeminiAdapter.")


def cylinder(x, y, w, h, title, sub):
    ry = 8
    s.raw(f'<path d="M{x},{y + ry} L{x},{y + h - ry} A{w / 2},{ry} 0 0 0 {x + w},{y + h - ry} '
          f'L{x + w},{y + ry} A{w / 2},{ry} 0 0 0 {x},{y + ry} Z" fill="{STORE_FILL}" stroke="{MUTED}"/>')
    s.raw(f'<ellipse cx="{x + w / 2}" cy="{y + ry}" rx="{w / 2}" ry="{ry}" fill="{STORE_FILL}" stroke="{MUTED}"/>')
    s.text(x + w / 2, y + h / 2 + 8, title, size=12.5, weight=600, anchor="middle")
    s.text(x + w / 2, y + h / 2 + 24, sub, size=10, color=SOFT, mono=True, anchor="middle")


# ---------------------------------------------------------------- livelli
s.zone(32, 32, 880, 132, "PRESENTATION", dash=None, sub="Next.js · React · TypeScript, nel browser")
s.zone(32, 192, 880, 420, "APPLICATION", dash=None,
       sub="Python · FastAPI · Modular Monolith (unico deployment)")
s.zone(56, 304, 616, 296, "SS1 – SS5 E SS9 · MODULI CON ACCESSO AI DATI")
s.zone(32, 664, 632, 128, "PERSISTENCE", dash=None, sub="SS8 · Accesso al Database")

# ------------------------------------------------------------------ archi
s.edge([(472, 164), (472, 228)], color=TEAL, dash=None, head="solid", sw=1.4)
s.label(482, 185, "HTTPS · REST/JSON + JWT", anchor="start", color=TEAL)
s.edge([(364, 276), (364, 304)], dash=None, head="solid")          # API -> SS1..SS5
s.edge([(772, 276), (772, 340)], dash=None, head="solid")          # API -> SS6
s.edge([(876, 276), (876, 536), (856, 536)], dash=None, head="solid")  # API -> SS7
s.edge([(320, 600), (320, 704)], dash=None, head="solid")          # SS1..SS5 -> DAO
s.label(330, 640, "DAO", anchor="start")
s.edge([(424, 744), (456, 744)], dash=None, head="solid")          # DAO -> pool
s.edge([(536, 768), (536, 832)], dash=None, head="solid")          # pool -> DB
s.label(546, 812, "TCP 5432 · ASYNCPG", anchor="start")
s.edge([(772, 584), (772, 704)], color=TEAL, dash=None, head="solid", sw=1.4)  # SS7 -> Gemini
s.label(782, 650, "HTTPS 443", anchor="start", color=TEAL)

# ------------------------------------------------------------------ nodi UI
ui = [("SS9", ["DashboardUI", "CalendarUI"], 100), ("SS1", ["RegistrationUI", "LoginUI", "ProfileUI"], 112),
      ("SS3", ["TransactionUI", "ReconciliationUI", "RecurringRuleUI"], 128), ("SS6", ["SimulationUI"], 104),
      ("SS5", ["GoalUI"], 88), ("SS4", ["AchievementUI"], 108), ("SS7", ["ChatUI"], 88)]
total = sum(w for _, _, w in ui)
gap = (880 - 32 - total) / (len(ui) - 1)
x = 48
for tag, lines, w in ui:
    s.node(round(x), 64, w, 84, lines, tag=tag, title_size=11)
    x += w + gap

# --------------------------------------------------------------- backend
s.node(56, 228, 832, 48, ["API Layer"], sub_lines=[], kind="plain")
s.text(140, 257, "router REST /api/v1 · validazione input (Pydantic) · verifica JWT · CORS",
       size=10, color=SOFT, mono=True)
CW = 184
mods = [
    (72, 336, 144, "SS1", ["Autenticazione", "e Profilo"], ["AuthService", "ProfileService"]),
    (272, 336, 144, "SS2", ["Cashflow", "e Previsioni"], ["CashFlowService", "ForecastEngine", "AlertService", "Scheduler"]),
    (472, 336, 144, "SS3", ["Transazioni", "e Ricorrenze"], ["TransactionService · OcrService",
                                                              "CategoryService", "RecurringRuleService",
                                                              "PlannedTransactionService", "ReconciliationService"]),
    (72, 496, 88, "SS4", ["Achievements"], ["AchievementService"]),
    (272, 496, 88, "SS5", ["Obiettivi"], ["GoalService"]),
]
for x, y, h, tag, t, sub in mods:
    s.node(x, y, CW, h, t, tag=tag, sub_lines=sub, sub_mono=False, sub_size=10)
s.node(688, 340, 168, 112, ["Simulazioni e", "Valutazione Rischi"], tag="SS6",
       sub_lines=["WhatIfSimulator", "AlternativeSimulator"], sub_mono=False)
s.node(688, 472, 168, 112, ["Assistente", "Conversazionale"], tag="SS7",
       sub_lines=["AssistantService", "GeminiAdapter"], sub_mono=False)
s.node(472, 496, CW, 88, ["Dashboard"], tag="SS9", sub_lines=["DashboardService", "CalendarService"],
       sub_mono=False, sub_size=10)

# ------------------------------------------------------------ persistenza
s.node(56, 704, 368, 80, ["DAO di entità"], sub_lines=[
    "User · FinancialProfile · Category · Transaction · Goal",
    "RecurringRule · PlannedTransaction · Alert · DailySts",
    "BalanceSnapshot · Achievement · UserAchievement"], kind="store", sub_mono=False, title_size=12)
s.node(456, 720, 160, 48, ["ConnectionPool"], sub_lines=["SQLAlchemy async"], kind="store",
       align="center", title_size=12)
cylinder(464, 832, 144, 72, "PostgreSQL 18", "ACID")
s.node(696, 704, 168, 64, ["Google Gemini API"], tag="ESTERNO", kind="external",
       sub_lines=["Function Calling"], sub_mono=False, title_size=12)

for i, line in enumerate(["SS9 legge i dati di SS2, SS3 e SS5", "senza modificarli; dipendenze tra",
                          "i moduli: vedi Figura 1."]):
    s.text(696, 824 + i * 15, line, size=10.5, color=SOFT, italic=True)
s.legend(936, [
    ("call", "chiamata HTTP(S)", None),
    ("inv", "invocazione interna", None),
    ("zone", "freccia sul riquadro: vale per ciascun modulo contenuto", None),
    ("box", "servizio esterno", (EXT_FILL, EXT_STROKE)),
], x1=900)
s.save(sys.argv[1])
