"""Figura 3 - Hardware/software mapping (deployment diagram)."""
import sys
from dd import *

s = SVG(944, 1000, "fig3-deployment", "Hardware/software mapping di SafeSpend",
        "Il browser dell'utente raggiunge i container frontend e backend del progetto Docker "
        "Compose safespend; il backend usa il container db con il volume safespend_pgdata e "
        "Google Gemini API, lo scheduler lavora sullo stesso database, mentre i job db-init e seed "
        "e gli strumenti db-backup e db-restore lavorano sul database.")


def box(x, y, w, h, stereo, name, sub=None, artifacts=(), kind="normal"):
    fill, stroke = {"normal": (FILL, TEAL), "job": (PAPER, TEAL), "store": (STORE_FILL, MUTED),
                    "folder": (PAPER, MUTED), "external": (EXT_FILL, EXT_STROKE)}[kind]
    dash = "4,3" if kind == "job" else None
    s.rect(x, y, w, h, fill=PAPER, stroke="none", sw=0)
    s.rect(x, y, w, h, fill=fill, stroke=stroke, dash=dash, rx=6)
    tw_ = s.tag(x + 10, y + 10, stereo)
    s.text(x + 18 + tw_, y + 21.5, name, size=12.5, weight=600)
    yy = y + 24
    if sub:
        s.text(x + 12, y + 41, sub, size=9.5, color=SOFT, mono=True)
        yy = y + 50
    for a in artifacts:
        s.rect(x + 12, yy, w - 24, 26, fill=PAPER, stroke=ZONE, sw=0.9, rx=4)
        s.text(x + 22, yy + 17, a, size=10.5, color=INK)
        yy += 32


# --------------------------------------------------------------- zone
s.zone(32, 32, 600, 144, "«DEVICE» DISPOSITIVO UTENTE", dash=None, fill=PAPER, stroke=MUTED)
s.zone(48, 60, 568, 104, "«WEB BROWSER»", sub="Chrome · Firefox · Safari · Edge")
s.zone(32, 216, 880, 700, "«DEVICE» SERVER APPLICATIVO", dash=None, fill=PAPER, stroke=MUTED)
s.zone(48, 248, 848, 552, "«EXECUTION ENVIRONMENT» DOCKER ENGINE")
s.text(472, 793, "progetto Compose safespend · rete safespend_default", size=10, color=SOFT,
       anchor="middle", layer="zones")

# ---------------------------------------------------------------- archi
s.edge([(360, 148), (360, 296)], color=TEAL, dash=None, head="solid", sw=1.4)
s.label(370, 196, "HTTP(S) :3000 · PAGINE E BUNDLE", anchor="start", color=TEAL)
s.edge([(560, 148), (560, 296)], color=TEAL, dash=None, head="solid", sw=1.4)
s.label(570, 196, "HTTP(S) :8000 · REST + JWT", anchor="start", color=TEAL)
s.edge([(840, 296), (840, 152)], color=TEAL, dash=None, head="solid", sw=1.4)
s.label(830, 196, "HTTPS 443", anchor="end", color=TEAL)
s.edge([(560, 424), (560, 552)], dash=None, head="solid")
s.label(570, 474, "TCP 5432 · ASYNCPG", anchor="start")
s.edge([(400, 504), (400, 552)], dash=None, head="solid")
s.label(390, 532, "ASYNCPG", anchor="end")
s.edge([(264, 584), (344, 584)], dash=None, head="solid")
s.label(304, 572, "PSQL")
s.edge([(264, 680), (320, 680), (320, 616), (344, 616)], dash=None, head="solid")
s.label(292, 668, "ASYNCPG")
s.edge([(688, 584), (600, 584)], dash=None, head="solid")
s.label(644, 572, "PG_DUMP/PSQL")
s.edge([(472, 640), (472, 680)], dash=None, head="solid")
s.edge([(72, 584), (58, 584), (58, 868), (72, 868)], dash="5,4", head="open")
s.label(66, 822, "LEGGE ALL'AVVIO", anchor="start")
s.edge([(784, 616), (784, 840)], dash="5,4", head="open")
s.label(794, 744, "SALVA / LEGGE", anchor="start")

# ----------------------------------------------------------------- nodi
box(184, 92, 416, 56, "UI", "Interfaccia SafeSpend", "React · TypeScript, servita dal frontend")
s.node(688, 88, 200, 64, ["Google Gemini API"], tag="SERVIZIO ESTERNO", kind="external", title_size=12,
       sub_lines=["Function Calling"], sub_mono=False)

box(72, 296, 360, 88, "«container»", "frontend", "node:22-alpine · :3000 → host 3000",
    ["Next.js App (server standalone)"])
box(472, 296, 400, 128, "«container»", "backend", "python:3.12-slim · Uvicorn · :8000 → host 8000",
    ["FastAPI App · Modular Monolith (/api/v1)", "Tesseract 5 + Poppler · OCR locale"])
box(72, 416, 360, 88, "«container»", "scheduler", "immagine del backend · nessuna porta",
    ["Scheduler giornaliero · 00:05 Europe/Rome"])
box(72, 552, 192, 64, "«job»", "db-init", "postgres:18 · psql", kind="job")
box(72, 648, 192, 64, "«job»", "seed", "immagine del backend", kind="job")
box(344, 552, 256, 88, "«container»", "db", "postgres:18 · :5432 → host 5433", ["SafeSpend DB"])
box(688, 552, 192, 64, "«tools»", "db-backup/restore", "postgres:18 · profilo tools", kind="job")
box(344, 680, 256, 56, "«volume»", "safespend_pgdata", "/var/lib/postgresql", kind="store")
box(72, 840, 192, 52, "«cartella»", "./database", "schema.sql", kind="folder")
box(688, 840, 192, 52, "«cartella»", "./database", "backups/", kind="folder")

for i, line in enumerate(["In produzione frontend e backend sono esposti in HTTPS (RNF_SE_2)",
                          "tramite un reverse proxy con terminazione TLS."]):
    s.text(288, 852 + i * 15, line, size=10.5, color=SOFT, italic=True)

s.legend(940, [
    ("call", "comunicazione di rete", None),
    ("inv", "comunicazione locale", None),
    ("dep", "lettura/scrittura su cartella", None),
    ("box", "job (si avvia e termina) o strumento su richiesta", (PAPER, TEAL, "4,3")),
])
s.save(sys.argv[1])
