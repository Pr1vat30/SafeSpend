"""Package UML (cartella con linguetta) sopra le primitive di dd.py."""
from dd import *

TAB_H = 18
LINE = 15


def pkg_height(lines):
    return TAB_H + 14 + max(1, len(lines)) * LINE + 6


def pkg(s, x, y, w, name, lines=(), kind="normal", note=None):
    """Disegna il package e restituisce (x, y_corpo, w, h_corpo)."""
    fill, stroke, sw = {"normal": (FILL, TEAL, 1), "focal": (TINT, TEAL_DARK, 1.5),
                        "external": (EXT_FILL, EXT_STROKE, 1), "store": (STORE_FILL, MUTED, 1)}[kind]
    tab_w = round(tw(name, 10, mono=True, bold=True) + 22)
    h = pkg_height(lines) - TAB_H
    by = y + TAB_H
    s.rect(x, y, tab_w, TAB_H + 4, fill=TINT if kind != "external" else EXT_FILL, stroke=stroke, sw=sw, rx=3)
    s.rect(x, by, w, h, fill=PAPER, stroke="none", sw=0, rx=4)
    s.rect(x, by, w, h, fill=fill, stroke=stroke, sw=sw, rx=4)
    s.text(x + 11, y + 13, name, size=10, color=TEAL_DARK, weight=700, mono=True)
    for i, ln in enumerate(lines):
        italic = ln.startswith("«")
        s.text(x + 12, by + 18 + i * LINE, ln, size=10, color=INK if not italic else SOFT, mono=not italic,
               italic=italic)
    if note:
        s.text(x + w - 10, y + 13, note, size=8.5, color=SOFT, mono=True, anchor="end")
    return x, by, w, h


class P:
    """Geometria di un package disegnato: agganci per gli archi."""
    def __init__(self, s, x, y, w, name, lines=(), **kw):
        self.x, self.top = x, y
        self.bx, self.by, self.w, self.h = pkg(s, x, y, w, name, lines, **kw)
        self.bottom = self.by + self.h
        self.midy = self.by + self.h / 2
        self.right = x + w
        self.cx = x + w / 2


# griglia a 4 colonne per le figure dei sottosistemi
COLW, GAP, X0 = 196, 24, 40
def col(i, span=1):
    return X0 + i * (COLW + GAP), span * COLW + (span - 1) * GAP

def at(s, c, span, y, name, lines, **kw):
    x, w = col(c, span)
    return P(s, x, y, w, name, lines, **kw)

def below(*ps, gap=48):
    return max(p.bottom for p in ps) + gap

def finish(s, last_bottom, items):
    y = last_bottom + 36
    s.legend(y, items)
    s.h = int(y + 44)
