"""Figura 1 - Package di SafeSpend (frontend/src e backend/app)."""
import sys
from pk import *

s = SVG(920, 620, "fig1-package", "Package di SafeSpend",
        "Organizzazione del codice: i package del frontend sotto frontend/src chiamano le API del "
        "backend tramite lib; nel backend controller, servizi, DAO e modelli ORM sono a strati.")

s.zone(32, 32, 856, 124, "FRONTEND/SRC", sub="TypeScript · React · Next.js")
s.zone(32, 196, 856, 336, "BACKEND/APP", sub="Python · FastAPI · SQLAlchemy")

# ---------------------------------------------------------------- frontend
W5, G = 144, 22
xs = [52 + i * (W5 + G) for i in range(5)]
Y = 60
app = P(s, xs[0], Y, W5, "app/", ["page.tsx", "layout.tsx"])
com = P(s, xs[1], Y, W5, "components/", ["componenti", "riutilizzabili"])
svc = P(s, xs[2], Y, W5, "services/", ["un modulo", "per area"])
lib = P(s, xs[3], Y, W5, "lib/", ["api-client.ts", "config.ts"])
typ = P(s, xs[4], Y, W5, "types/", ["api.ts", "APIResponse<T>"])
for a, b in [(app, com), (com, svc), (svc, lib), (lib, typ)]:
    s.edge([(a.right, a.midy), (b.x, b.midy)])
yb = app.bottom + 16
s.edge([(app.cx, app.bottom), (app.cx, yb), (svc.cx, yb), (svc.cx, svc.bottom)])   # app -> services

# ---------------------------------------------------------------- backend
ctl = P(s, 56, 232, 240, "api/controller/", ["un controller per modulo", "router.py"])
dto = P(s, 344, 232, 200, "api/dto/", ["schemi Pydantic", "common/ (APIResponse)"])
cor = P(s, 592, 232, 272, "core/ config/ constants/", ["eccezioni, dipendenze, OpenAPI", "settings, database, logging",
                                                     "messaggi, prefissi, tag"])
ser = P(s, 56, 336, 240, "service/", ["regole di dominio", "un package per modulo"], kind="focal")
dao = P(s, 56, 440, 240, "dao/", ["Data Access Object", "solo query e flush"])
mod = P(s, 344, 440, 200, "models/", ["classi ORM", "(database/schema.sql)"])
s.node(592, dao.by, 160, dao.h, ["PostgreSQL"], kind="store")

s.edge([(ctl.right, ctl.midy), (dto.x, ctl.midy)])                     # controller -> dto
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, ser.top)])                       # controller -> service
s.edge([(ser.right, ser.midy), (dto.cx, ser.midy), (dto.cx, dto.bottom)])   # service -> dto
s.edge([(ser.cx, ser.bottom), (ser.cx, dao.top)])                       # service -> dao
s.edge([(dao.right, dao.midy), (mod.x, dao.midy)])                      # dao -> models
s.edge([(mod.right, mod.midy), (592, mod.midy)])                        # models -> PostgreSQL

# HTTP: lib -> controller (accento)
yh = 172
s.edge([(lib.cx, lib.bottom), (lib.cx, yh), (ctl.right - 20, yh), (ctl.right - 20, ctl.by)],
       color=TEAL, dash=None, head="solid")
s.label(470, yh + 4, "HTTP /api/v1 · JSON", color=TEAL_DARK)

s.legend(556, [
    ("dep", "dipendenza «use»", None),
    ("call", "chiamata HTTP alle API", None),
    ("zone", "radice del codice", None),
])
s.save(sys.argv[1])
