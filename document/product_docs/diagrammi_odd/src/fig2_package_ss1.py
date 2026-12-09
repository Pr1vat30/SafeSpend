"""Figura 2 - Package di SS1 (Gestione Autenticazione e Profilo)."""
import sys
from pk import *

s = SVG(920, 560, "fig2-ss1", "Package di SS1 – Gestione Autenticazione e Profilo",
        "Il controller del profilo usa AuthService e ProfileService; i servizi leggono e scrivono "
        "tramite i DAO del profilo (SS8) sui modelli User e FinancialProfile. Gli altri "
        "sottosistemi proteggono le rotte con le dipendenze CurrentUser e BearerToken.")

A, B, C = 48, 368, 640
WA, WB, WC = 272, 224, 232
R1 = 64
ctl = P(s, A, R1, WA, "api/controller/profile/", ["auth_controller", "profile_controller",
                                                   "dependencies (CurrentUser,", "  BearerToken)"])
dto = P(s, B, R1, WB, "api/dto/profile/", ["RegisterRequest", "LoginRequest · TokenResponse",
                                           "ProfileRead · ProfileUpdate", "InitialSetupRequest",
                                           "DeleteAccountRequest"])
ext = P(s, C, R1, WC, "SS2 – SS9", ["controller degli altri", "sottosistemi"], kind="external")
R2 = max(ctl.bottom, dto.bottom) + 44
ser = P(s, A, R2, WA, "service/profile/", ["AuthService", "ProfileService",
                                           "security (TokenClaims,", "  is_revoked)",
                                           "UnauthorizedError", "AccountLockedError"], kind="focal")
R3 = ser.bottom + 44
dao = P(s, A, R3, WA, "dao/profile/", ["UserDAO · FinancialProfileDAO", "BalanceSnapshotReader",
                                       "UserDataExportDAO"], note="SS8")
mod = P(s, B, R3, WB, "models/profile/", ["User", "FinancialProfile"])

s.edge([(ctl.right, ctl.midy), (dto.x, ctl.midy)])                                 # controller -> dto
s.edge([(ctl.cx, ctl.bottom), (ctl.cx, ser.top)])                                  # controller -> service
s.edge([(ser.right, ser.midy), (dto.cx, ser.midy), (dto.cx, dto.bottom)])          # service -> dto
s.edge([(ser.cx, ser.bottom), (ser.cx, dao.top)])                                  # service -> dao
s.edge([(dao.right, dao.midy), (mod.x, dao.midy)])                                 # dao -> models
y0 = 36                                                                             # altri -> dependencies
s.edge([(ext.cx, ext.top), (ext.cx, y0), (ctl.x + 40, y0), (ctl.x + 40, ctl.top)], color=ACCENT)
s.label((ctl.x + ext.cx) / 2, y0 + 4, "CurrentUser · BearerToken", color=ACCENT)

s.legend(mod.bottom + 56 if mod.bottom > dao.bottom else dao.bottom + 40, [
    ("dep", "dipendenza «use»", None),
    ("dep-accent", "uso dall'esterno di SS1", None),
    ("box", "altri sottosistemi", (EXT_FILL, EXT_STROKE)),
])
s.h = int(dao.bottom + 96)
s.save(sys.argv[1])
