"""Figura 1 - Diagramma di decomposizione in sottosistemi (package diagram)."""
import sys
from dd import *

s = SVG(920, 696, "fig1-decomposizione", "Decomposizione di SafeSpend in sottosistemi",
        "Dipendenze tra i nove sottosistemi SS1-SS9: la dashboard e l'accesso al database "
        "sono legati al gruppo SS1-SS5, con la dipendenza reciproca tra SS3 e SS6 e le "
        "invocazioni dello Scheduler verso SS4 e SS5.")

W, H = 176, 72
C0, C1, C2, CR = 56, 264, 472, 712
RA, RB = 232, 368
SCHED = "1.5,3"

# ---------------------------------------------------------------- riquadro
s.zone(32, 136, 640, 336, "SS1 – SS5 · MODULI CON ACCESSO AI DATI")

# ------------------------------------------------------------------ archi
# SS9 -> gruppo, gruppo -> SS8
s.edge([(236, 104), (236, 136)])
s.edge([(352, 472), (352, 520)])
# SS7
s.edge([(736, 104), (736, 176), (144, 176), (144, RB)])            # -> SS1
s.edge([(768, 104), (768, 192), (320, 192), (320, RA)])            # -> SS2
s.edge([(856, 104), (856, RA)])                                    # -> SS6
s.label(152, 300, "CONSENSO", anchor="start")
# SS6 -> SS2
s.edge([(744, RA), (744, 208), (384, 208), (384, RA)])
# SS2
s.edge([(440, 268), (C2, 268)], dash=SCHED, sw=1.6)                 # -> SS5 (Scheduler)
s.edge([(352, 304), (352, RB)], dash=SCHED, sw=1.6)                 # -> SS4 (Scheduler)
s.edge([(288, 304), (288, 336), (200, 336), (200, RB)])            # -> SS1
s.edge([(416, 304), (416, 336), (512, 336), (512, RB)])            # -> SS3
# SS5
s.edge([(568, 304), (568, RB)])                                    # -> SS3
s.edge([(648, 268), (CR, 268)])                                    # -> SS6
# SS4
s.edge([(C1, 404), (232, 404)])                                    # -> SS1
s.edge([(440, 404), (C2, 404)])                                    # -> SS3
# SS3 <-> SS6 (dipendenza reciproca, accento)
s.edge([(776, 304), (776, 392), (648, 392)], color=ACCENT)
s.label(712, 381, "SALVA SCELTA", color=ACCENT)
s.edge([(648, 416), (808, 416), (808, 304)], color=ACCENT)
s.label(728, 434, "ANTEPRIMA", color=ACCENT)

# ------------------------------------------------------------------ nodi
s.node(32, 32, 408, H, ["Dashboard"], tag="SS9",
       sub_lines=["Dashboard · Calendario (sola lettura) · DashboardUI · CalendarUI"])
s.node(CR, 32, W, H, ["Assistente", "Conversazionale"], tag="SS7")
s.node(C1, RA, W, H, ["Cashflow", "e Previsioni"], tag="SS2")
s.node(C2, RA, W, H, ["Obiettivi"], tag="SS5")
s.node(CR, RA, W, H, ["Simulazioni e", "Valutazione Rischi"], tag="SS6")
s.node(C0, RB, W, H, ["Autenticazione", "e Profilo"], tag="SS1")
s.node(C1, RB, W, H, ["Achievements"], tag="SS4")
s.node(C2, RB, W, H, ["Transazioni", "e Ricorrenze"], tag="SS3")
s.node(32, 520, 640, 72, ["Accesso al Database"], tag="SS8", kind="store",
       sub_lines=["un DAO per entità · ConnectionPool verso PostgreSQL 18"])

s.legend(632, [
    ("dep", "dipendenza «use»", None),
    ("sched", "invocazione dello Scheduler (SS2)", None),
    ("dep-accent", "dipendenza reciproca SS3 ⇄ SS6", None),
    ("zone", "freccia sul riquadro: vale per ciascun sottosistema contenuto", None),
])
s.save(sys.argv[1])
