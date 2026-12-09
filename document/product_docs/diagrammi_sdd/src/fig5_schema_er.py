"""Figura 5 - Schema ER concettuale (notazione di Chen, cardinalità (min,max)).

Entità, attributi e cardinalità coerenti con database/schema.sql e con la Figura 4.
"""
import sys
from dd import *

DX = 64
s = SVG(1384, 1032, "fig5-schema-er", "Schema ER concettuale di SafeSpend",
        "Undici entità con i loro attributi e diciassette relazioni con cardinalità (min,max): "
        "User è al centro, le transazioni sono classificate per categoria e collegate a voci "
        "ricorrenti, movimenti pianificati e riconciliazioni del saldo.")
s.offset = (DX, 0)
EW = 140


def entity(x, y, name, h=48):
    s.rect(x, y, EW, h, fill=PAPER, stroke="none", sw=0)
    s.rect(x, y, EW, h, fill=TINT, stroke=TEAL, sw=1.3, rx=4)
    s.text(x + EW / 2, y + h / 2 + 4.5, name, size=12.5, weight=600, anchor="middle")


IDENT = {"sts_date"}


def attr_circle(cx, cy, ident=False):
    fill = INK if ident else PAPER
    s.raw(f'<circle cx="{cx}" cy="{cy}" r="3.6" fill="{fill}" stroke="{INK}" stroke-width="1.1"/>', "top")


def attr_label(x, y, name, anchor):
    opt = name.endswith("?")
    name = name.rstrip("?")
    s.text(x, y + 3.8, name + (" (0,1)" if opt else ""), size=10.5, anchor=anchor, layer="top",
           weight=600 if name.startswith("id_") or name in IDENT else 400)


def comb_side(x_box, y_center, attrs, side):
    """Pettine di attributi a sinistra (side=-1) o a destra (side=1) dell'entità."""
    n = len(attrs)
    ys = [y_center - (n - 1) * 7.5 + i * 15 for i in range(n)]
    spine = x_box + side * 12
    s.raw(f'<path d="M{x_box},{y_center} L{spine},{y_center} M{spine},{ys[0]} L{spine},{ys[-1]}" '
          f'stroke="{INK}" stroke-width="1" fill="none"/>', "edges")
    for a, yy in zip(attrs, ys):
        cx = spine + side * 10
        s.raw(f'<line x1="{spine}" y1="{yy}" x2="{cx}" y2="{yy}" stroke="{INK}" stroke-width="1"/>', "edges")
        attr_circle(cx, yy, a.startswith("id_") or a in IDENT)
        attr_label(cx + side * 8, yy, a, "end" if side < 0 else "start")


def comb_vertical(x_spine, y_attach, attrs, direction):
    """Pettine verticale sopra (direction=-1) o sotto (direction=1) l'entità; etichette a destra."""
    n = len(attrs)
    ys = [y_attach + direction * (16 + i * 15) for i in range(n)]
    s.raw(f'<path d="M{x_spine},{y_attach} L{x_spine},{ys[-1]}" stroke="{INK}" stroke-width="1" fill="none"/>',
          "edges")
    for a, yy in zip(attrs, ys):
        s.raw(f'<line x1="{x_spine}" y1="{yy}" x2="{x_spine + 10}" y2="{yy}" stroke="{INK}" stroke-width="1"/>',
              "edges")
        attr_circle(x_spine + 10, yy, a.startswith("id_"))
        attr_label(x_spine + 18, yy, a, "start")


def rel(pts, diamond, name, name_pos, hops=()):
    s.edge(pts, color=INK, dash=None, head=None, sw=1.1, hops=hops)
    cx, cy = diamond
    s.raw(f'<path d="M{cx - 16},{cy} L{cx},{cy - 11} L{cx + 16},{cy} L{cx},{cy + 11} Z" '
          f'fill="{FILL}" stroke="{TEAL}" stroke-width="1.3"/>', "nodes")
    nx, ny, anchor = name_pos
    s.text(nx, ny, name, size=10.5, weight=600, color=TEAL_DARK, anchor=anchor, layer="top", italic=True)


def card(x, y, text, anchor="start"):
    s.label(x, y, text, color=INK, size=9, anchor=anchor, layer="top", weight=500)


# ----------------------------------------------------------- relazioni
# lato sinistro di User (porte 232, 256, 272, 288)
rel([(340, 232), (600, 232)], (470, 232), "Possiede", (470, 216, "middle"))
card(352, 226, "(1,1)"); card(592, 226, "(0,1)", "end")
rel([(600, 256), (480, 256), (480, 400), (340, 400)], (410, 400), "Riceve", (410, 384, "middle"))
card(592, 250, "(0,N)", "end"); card(352, 394, "(1,1)")
rel([(600, 272), (520, 272), (520, 564), (340, 564)], (430, 564), "Definisce", (430, 548, "middle"))
card(592, 266, "(0,N)", "end"); card(352, 558, "(1,1)")
rel([(600, 288), (560, 288), (560, 768), (340, 768)], (430, 768), "Configura", (430, 752, "middle"))
card(592, 282, "(0,N)", "end"); card(352, 762, "(1,1)")
rel([(340, 796), (580, 796), (580, 620), (624, 620), (624, 588)], (450, 796), "Classifica_R",
    (450, 820, "middle"))
card(352, 790, "(1,1)"); card(632, 610, "(0,N)")
rel([(270, 588), (270, 760)], (270, 674), "Accantona", (290, 678, "start"))
card(278, 604, "(0,1)"); card(278, 752, "(0,1)")
rel([(270, 808), (270, 880), (620, 880), (620, 816)], (440, 880), "Genera", (440, 902, "middle"))
card(278, 828, "(0,N)"); card(628, 836, "(0,1)")
# centro
rel([(720, 296), (720, 540)], (720, 418), "Personalizza", (702, 422, "end"))
card(728, 314, "(0,N)"); card(728, 532, "(0,1)")
rel([(700, 752), (700, 588)], (700, 670), "Classifica_T", (682, 674, "end"))
card(708, 606, "(0,N)"); card(708, 744, "(0,1)")
# lato destro di User (porte 232, 256, 272, 288)
rel([(740, 232), (1000, 232)], (870, 232), "Sblocca", (852, 220, "end"))
s.raw(f'<line x1="870" y1="221" x2="870" y2="203" stroke="{INK}" stroke-width="1"/>', "edges")
attr_circle(870, 199)
s.text(880, 203, "unlocked_at", size=10.5, layer="top")
card(748, 226, "(0,N)"); card(992, 226, "(0,N)", "end")
rel([(740, 256), (950, 256), (950, 784), (1000, 784)], (950, 620), "Riconcilia", (932, 624, "end"))
card(748, 250, "(0,N)"); card(994, 778, "(1,1)", "end")
rel([(740, 272), (900, 272), (900, 540), (1000, 540)], (900, 410), "Pianifica", (882, 414, "end"),
    hops=[(950, 540)])
card(748, 266, "(0,N)"); card(992, 534, "(1,1)", "end")
rel([(740, 244), (975, 244), (975, 400), (1000, 400)], (975, 322), "Memorizza", (997, 326, "start"))
card(983, 282, "(0,N)"); card(983, 362, "(1,1)")
rel([(740, 288), (780, 288), (780, 768), (740, 768)], (780, 640), "Registra", (762, 644, "end"))
card(748, 282, "(0,N)"); card(748, 762, "(1,1)")
rel([(740, 564), (1000, 564)], (870, 564), "Classifica_P", (870, 548, "middle"),
    hops=[(780, 564), (950, 564)])
card(748, 558, "(0,N)"); card(992, 558, "(1,1)", "end")
rel([(740, 788), (840, 788), (840, 588), (1000, 588)], (840, 700), "Origina", (858, 704, "start"),
    hops=[(950, 588)])
card(748, 782, "(0,1)"); card(992, 582, "(0,1)", "end")
rel([(740, 808), (1000, 808)], (880, 808), "Rettifica", (880, 830, "middle"))
card(748, 802, "(0,1)"); card(994, 802, "(0,1)", "end")

# ------------------------------------------------------------- entità
entity(200, 224, "Financial Profile")
entity(600, 224, "User", h=72)
entity(1000, 208, "Achievement")
entity(1000, 376, "Daily STS")
entity(200, 376, "Alert")
entity(200, 540, "Goal")
entity(600, 540, "Category")
entity(1000, 528, "Planned Transaction", h=72)
entity(200, 760, "Recurring Rule")
entity(600, 752, "Transaction", h=64)
entity(1000, 768, "Balance Snapshot")

comb_side(200, 248, ["safety_buffer", "horizon_days", "estimated_variable_expenses?", "ai_consent",
                     "updated_at"], -1)
comb_side(200, 400, ["id_alert", "type", "message", "trigger_date", "status", "created_at",
                     "resolved_at?"], -1)
comb_side(200, 564, ["id_goal", "name", "target_amount", "deadline", "installment_frequency",
                     "installment_amount", "status", "created_at"], -1)
comb_side(200, 784, ["id_recurring_rule", "name", "type", "amount", "frequency", "first_occurrence_date",
                     "end_date?", "last_processed_occurrence_date?", "is_installment", "status",
                     "created_at"], -1)
comb_side(1140, 232, ["id_achievement", "name", "description", "badge_path", "criterion"], 1)
comb_side(1140, 400, ["sts_date", "daily_sts"], 1)
comb_side(1140, 564, ["id_planned_transaction", "name", "type", "amount", "planned_date", "description?",
                      "origin", "status", "created_at"], 1)
comb_side(1140, 792, ["id_snapshot", "real_balance", "calculated_balance", "reconciliation_date",
                      "created_at"], 1)
comb_vertical(616, 224, list(reversed(["id_user", "name", "surname", "email", "password",
                                       "privacy_accepted_at", "disclaimer_accepted_at",
                                       "failed_login_attempts", "locked_until?", "tokens_valid_after?",
                                       "created_at"])), -1)
comb_vertical(612, 540, list(reversed(["id_category", "name", "type", "is_default", "created_at"])), -1)
comb_vertical(724, 816, ["id_transaction", "description?", "type", "amount", "transaction_date",
                         "occurrence_date?", "origin", "created_at"], 1)

# ------------------------------------------------------------- legenda
LY = 968
s.raw(f'<line x1="{32 - DX}" y1="{LY}" x2="{1384 - 32 - DX}" y2="{LY}" stroke="{RULE}"/>', "top")
s.text(32 - DX, LY + 22, "LEGENDA", size=8.5, color=SOFT, weight=700, mono=True, layer="top",
       spacing="0.14em")
x = 48
s.rect(x, LY + 10, 34, 16, fill=TINT, stroke=TEAL, sw=1.3, rx=3, layer="top")
s.text(x + 44, LY + 22, "entità", size=10, layer="top")
x += 110
s.raw(f'<path d="M{x},{LY + 18} L{x + 16},{LY + 7} L{x + 32},{LY + 18} L{x + 16},{LY + 29} Z" '
      f'fill="{FILL}" stroke="{TEAL}" stroke-width="1.3"/>', "top")
s.text(x + 42, LY + 22, "relazione", size=10, layer="top")
x += 130
attr_circle(x + 6, LY + 18, True)
s.text(x + 18, LY + 22, "identificatore", size=10, layer="top")
x += 130
attr_circle(x + 6, LY + 18)
s.text(x + 18, LY + 22, "attributo; (0,1) se opzionale", size=10, layer="top")
x += 230
s.text(x, LY + 22, "(min,max): partecipazione dell'entità alla relazione", size=10, layer="top")
s.save(sys.argv[1])
