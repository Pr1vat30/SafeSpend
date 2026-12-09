"""Figura 4 - CD_SDD: modello logico delle entità (notazione crow's foot).

Tabelle, colonne e cardinalità ricavate da database/schema.sql.
"""
import sys
from dd import *

W_T = 264
C0, C1, C2 = 32, 416, 800
RH, HEAD = 17, 26

s = SVG(1096, 1080, "fig4-modello-logico", "Modello logico delle entità di SafeSpend",
        "Le dodici tabelle del database PostgreSQL con colonne, tipi, chiavi e cardinalità "
        "delle relazioni in notazione crow's foot.")

TABLES = {
    "_user": (C1, 40, [("id_user", "bigint", "PK"), ("name", "varchar(100)", ""),
                       ("surname", "varchar(100)", ""), ("email", "varchar(254)", "UQ"),
                       ("password", "text", ""), ("privacy_accepted_at", "timestamptz", ""),
                       ("disclaimer_accepted_at", "timestamptz", ""),
                       ("failed_login_attempts", "integer", ""), ("locked_until", "timestamptz", ""),
                       ("tokens_valid_after", "timestamptz", ""), ("created_at", "timestamptz", "")]),
    "financial_profile": (C0, 40, [("id_user", "bigint", "PK FK"), ("safety_buffer", "numeric(12,2)", ""),
                                   ("horizon_days", "integer", ""),
                                   ("estimated_variable_expenses", "numeric(12,2)", ""),
                                   ("ai_consent", "boolean", ""), ("updated_at", "timestamptz", "")]),
    "user_achievement": (C2, 40, [("id_user", "bigint", "PK FK"), ("id_achievement", "bigint", "PK FK"),
                                  ("unlocked_at", "timestamptz", "")]),
    "achievement": (C2, 180, [("id_achievement", "bigint", "PK"), ("name", "varchar(100)", ""),
                              ("description", "text", ""), ("badge_path", "text", ""),
                              ("criterion", "jsonb", "")]),
    "daily_sts": (C2, 336, [("id_user", "bigint", "PK FK"), ("sts_date", "date", "PK"),
                            ("daily_sts", "numeric(12,2)", "")]),
    "alert": (C0, 264, [("id_alert", "bigint", "PK"), ("id_user", "bigint", "FK"),
                        ("type", "varchar(25)", ""), ("message", "text", ""),
                        ("trigger_date", "date", ""), ("status", "varchar(15)", ""),
                        ("created_at", "timestamptz", ""), ("resolved_at", "timestamptz", "")]),
    "goal": (C0, 472, [("id_goal", "bigint", "PK"), ("id_user", "bigint", "FK"),
                       ("name", "varchar(100)", ""), ("target_amount", "numeric(12,2)", ""),
                       ("deadline", "date", ""), ("installment_frequency", "varchar(10)", ""),
                       ("installment_amount", "numeric(12,2)", ""), ("status", "varchar(20)", ""),
                       ("created_at", "timestamptz", "")]),
    "category": (C1, 472, [("id_category", "bigint", "PK"), ("id_user", "bigint", "FK"),
                           ("name", "varchar(100)", ""), ("type", "varchar(10)", ""),
                           ("is_default", "boolean", ""), ("created_at", "timestamptz", "")]),
    "planned_transaction": (C2, 472, [("id_planned_transaction", "bigint", "PK"), ("id_user", "bigint", "FK"),
                                      ("id_category", "bigint", "FK"), ("name", "varchar(140)", ""),
                                      ("type", "varchar(10)", ""), ("amount", "numeric(12,2)", ""),
                                      ("planned_date", "date", ""), ("description", "varchar(140)", ""),
                                      ("origin", "varchar(25)", ""), ("status", "varchar(25)", ""),
                                      ("created_at", "timestamptz", "")]),
    "recurring_rule": (C0, 720, [("id_recurring_rule", "bigint", "PK"), ("id_user", "bigint", "FK"),
                                 ("id_category", "bigint", "FK"), ("id_goal", "bigint", "FK UQ"),
                                 ("name", "varchar(100)", ""), ("type", "varchar(10)", ""),
                                 ("amount", "numeric(12,2)", ""), ("frequency", "varchar(10)", ""),
                                 ("first_occurrence_date", "date", ""), ("end_date", "date", ""),
                                 ("last_processed_occurrence_date", "date", ""),
                                 ("is_installment", "boolean", ""), ("status", "varchar(20)", ""),
                                 ("created_at", "timestamptz", "")]),
    "transaction": (C1, 736, [("id_transaction", "bigint", "PK"), ("id_user", "bigint", "FK"),
                              ("id_category", "bigint", "FK"), ("id_recurring_rule", "bigint", "FK"),
                              ("id_planned_transaction", "bigint", "FK UQ"),
                              ("description", "varchar(140)", ""), ("type", "varchar(15)", ""),
                              ("amount", "numeric(12,2)", ""), ("transaction_date", "date", ""),
                              ("occurrence_date", "date", ""), ("origin", "varchar(20)", ""),
                              ("created_at", "timestamptz", "")]),
    "balance_snapshot": (C2, 736, [("id_snapshot", "bigint", "PK"), ("id_user", "bigint", "FK"),
                                   ("id_adjustment_transaction", "bigint", "FK UQ"),
                                   ("real_balance", "numeric(12,2)", ""),
                                   ("calculated_balance", "numeric(12,2)", ""),
                                   ("reconciliation_date", "date", ""), ("created_at", "timestamptz", "")]),
}


def table(name, x, y, cols):
    h = HEAD + len(cols) * RH + 6
    s.rect(x, y, W_T, h, fill=PAPER, stroke="none", sw=0)
    s.rect(x, y, W_T, h, fill=FILL, stroke=TEAL, rx=6)
    s.raw(f'<path d="M{x},{y + HEAD} L{x},{y + 6} Q{x},{y} {x + 6},{y} L{x + W_T - 6},{y} '
          f'Q{x + W_T},{y} {x + W_T},{y + 6} L{x + W_T},{y + HEAD} Z" fill="{TINT}" stroke="{TEAL}"/>')
    s.text(x + W_T / 2, y + 17.5, name, size=12, weight=600, anchor="middle")
    for i, (c, t, k) in enumerate(cols):
        ry = y + HEAD + i * RH
        if i % 2 == 1:
            s.raw(f'<rect x="{x + 1}" y="{ry + 2}" width="{W_T - 2}" height="{RH}" fill="{TEAL}" fill-opacity="0.04"/>')
        bold = 600 if "PK" in k else 400
        s.text(x + 10, ry + 14, c, size=10.5, weight=bold)
        cx = x + 10 + tw(c, 10.5, bold=bold > 400) + 6
        for chip in k.split():
            cw = 18 if len(chip) == 2 else 22
            s.rect(cx, ry + 5, cw, 11, fill=TINT if chip == "PK" else PAPER, stroke=TEAL, sw=0.7, rx=2)
            s.text(cx + cw / 2, ry + 13.3, chip, size=7.5, color=TEAL_DARK, weight=700, mono=True,
                   anchor="middle")
            cx += cw + 3
        s.text(x + W_T - 10, ry + 14, t, size=9.5, color=SOFT, mono=True, anchor="end")
    return h


def crow(p, d, kind):
    """Simbolo crow's foot sull'estremo p; d = versore che esce dalla tabella."""
    (x, y), (dx, dy) = p, d
    px, py = -dy, dx  # perpendicolare
    L = s.layers["top"]

    def at(t, o=0):
        return x + dx * t + px * o, y + dy * t + py * o

    def bar(t):
        a, b = at(t, -6), at(t, 6)
        L.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{INK}" stroke-width="1.2"/>')

    def circ(t):
        c = at(t)
        L.append(f'<circle cx="{c[0]}" cy="{c[1]}" r="4" fill="{PAPER}" stroke="{INK}" stroke-width="1.2"/>')

    def foot():
        tip = at(12)
        for o in (-7, 0, 7):
            a = at(0, o)
            L.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{tip[0]}" y2="{tip[1]}" stroke="{INK}" stroke-width="1.2"/>')

    if kind == "one":
        bar(6); bar(11)
    elif kind == "zero_one":
        bar(6); circ(16)
    elif kind == "zero_many":
        foot(); circ(17)
    elif kind == "one_many":
        foot(); bar(15)


def rel(pts, near_first, near_last, hops=()):
    s.edge(pts, color=INK, dash=None, head=None, sw=1.1, hops=hops)

    def direction(a, b):
        return ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))
    crow(pts[0], direction(pts[0], pts[1]), near_first)
    crow(pts[-1], direction(pts[-1], pts[-2]), near_last)


R0 = C0 + W_T          # bordo destro colonna 0
R1 = C1 + W_T
# relazioni (primo punto sulla tabella figlia, ultimo sul padre)
rel([(R0, 96), (C1, 96)], "zero_one", "one")                                   # financial_profile
rel([(R0, 300), (324, 300), (324, 136), (C1, 136)], "zero_many", "one")        # alert
rel([(R0, 520), (344, 520), (344, 168), (C1, 168)], "zero_many", "one")        # goal
rel([(R0, 760), (364, 760), (364, 200), (C1, 200)], "zero_many", "one")        # recurring_rule.id_user
rel([(R0, 792), (388, 792), (388, 560), (C1, 560)], "zero_many", "one")        # recurring_rule.id_category
rel([(160, 720), (160, 657)], "zero_one", "zero_one")                          # recurring_rule.id_goal
rel([(500, 472), (500, 259)], "zero_many", "zero_one")                         # category.id_user
rel([(C2, 520), (R1, 520)], "zero_many", "one")                                # planned.id_category
rel([(500, 736), (500, 606)], "zero_many", "zero_one")                         # transaction.id_category
rel([(C1, 880), (R0, 880)], "zero_many", "zero_one")                           # transaction.id_recurring_rule
rel([(C2, 80), (R1, 80)], "zero_many", "one")                                  # user_achievement.id_user
rel([(932, 180), (932, 123)], "zero_many", "one")                              # user_achievement.id_achievement
rel([(C2, 496), (740, 496), (740, 220), (R1, 220)], "zero_many", "one")        # planned.id_user
rel([(R1, 760), (716, 760), (716, 240), (R1, 240)], "zero_many", "one",
    hops=[(716, 520)])                                                         # transaction.id_user
rel([(R1, 800), (764, 800), (764, 640), (C2, 640)], "zero_one", "zero_one")    # transaction.id_planned
rel([(C2, 840), (R1, 840)], "zero_one", "zero_one")                            # balance_snapshot.id_adj
rel([(C2, 384), (764, 384), (764, 252), (R1, 252)], "zero_many", "one",
    hops=[(740, 252), (716, 252)])                                            # daily_sts.id_user
rel([(C2 + W_T, 780), (1080, 780), (1080, 20), (640, 20), (640, 40)], "zero_many", "one")  # snapshot.id_user

for name, (x, y, cols) in TABLES.items():
    table(name, x, y, cols)

y = s.legend(1016, [], x1=1064)
L = s.layers["top"]
items = [("one", "esattamente uno"), ("zero_one", "zero o uno"), ("zero_many", "zero o più")]
x = 110
for kind, text in items:
    L.append(f'<line x1="{x}" y1="1034" x2="{x + 36}" y2="1034" stroke="{INK}" stroke-width="1.1"/>')
    crow((x + 36, 1034), (-1, 0), kind)
    s.text(x + 46, 1038, text, size=10, layer="top")
    x += 160
s.text(x, 1038, "PK chiave primaria · FK chiave esterna · UQ vincolo di unicità", size=10, color=INK, layer="top")
s.save(sys.argv[1])
