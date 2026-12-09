"""Primitive comuni ai diagrammi del RAD (statechart, activity, class, use case)."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "diagrammi_sdd", "src"))
from dd import *  # noqa: F401,F403
from dd import SVG, PAPER, INK, MUTED, SOFT, TEAL, TEAL_DARK, TINT, FILL, ZONE, SANS, MONO, tw  # noqa


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def lines_text(s, x, y, lines, size=10.5, anchor="start", color=INK, mono=False, lh=None, layer="top",
               mask=True, weight=400, italic=False):
    """Testo multi-riga con maschera opaca (per le etichette sulle frecce)."""
    lh = lh or size * 1.3
    k = 0.6 if mono else 0.5
    for i, l in enumerate(lines):
        w = len(l) * size * k
        x0 = x - w / 2 if anchor == "middle" else (x - w if anchor == "end" else x)
        if mask:
            s.layers[layer].append(f'<rect x="{x0 - 3:.1f}" y="{y + i * lh - size + 1:.1f}" width="{w + 6:.1f}" '
                                   f'height="{lh:.1f}" fill="{PAPER}" fill-opacity="0.92"/>')
        s.text(x, y + i * lh, l, size=size, color=color, mono=mono, anchor=anchor, layer=layer, weight=weight,
               italic=italic)


# ------------------------------------------------------------------ statechart
def state(s, x, y, w, h, name, acts=(), kind="normal"):
    fill, stroke = (FILL, TEAL) if kind == "normal" else (TINT, TEAL_DARK)
    s.rect(x, y, w, h, fill=PAPER, stroke="none", sw=0, rx=14)
    s.rect(x, y, w, h, fill=fill, stroke=stroke, sw=1.2, rx=14)
    s.text(x + w / 2, y + 20 if acts else y + h / 2 + 4.5, name, size=12.5, weight=600, anchor="middle")
    if acts:
        s.raw(f'<line x1="{x}" y1="{y + 30}" x2="{x + w}" y2="{y + 30}" stroke="{stroke}" stroke-width="0.8"/>')
        for i, a in enumerate(acts):
            s.text(x + 12, y + 46 + i * 15, a, size=10, color=INK)


def initial(s, x, y):
    s.raw(f'<circle cx="{x}" cy="{y}" r="7" fill="{INK}"/>', "top")


def final(s, x, y):
    s.raw(f'<circle cx="{x}" cy="{y}" r="9" fill="{PAPER}" stroke="{INK}" stroke-width="1.3"/>'
          f'<circle cx="{x}" cy="{y}" r="5" fill="{INK}"/>', "top")


def trans(s, pts, label=None, at=None, anchor="middle", color=None, hops=()):
    s.edge(pts, color=color or INK, dash=None, head="open", sw=1.1, hops=hops)
    if label:
        lines_text(s, at[0], at[1], label, size=10, anchor=anchor)


def decision(s, cx, cy, r=13):
    s.raw(f'<path d="M{cx - r},{cy} L{cx},{cy - r} L{cx + r},{cy} L{cx},{cy + r} Z" fill="{TINT}" '
          f'stroke="{TEAL}" stroke-width="1.2"/>', "nodes")


# ------------------------------------------------------------------ use case
def actor(s, x, y, name, sub=None):
    """Attore con la testa in (x, y); restituisce il punto centrale del corpo."""
    s.raw(f'<circle cx="{x}" cy="{y + 9}" r="9" fill="{TINT}" stroke="{TEAL}" stroke-width="1.3"/>'
          f'<path d="M{x},{y + 18} L{x},{y + 38} M{x - 13},{y + 25} L{x + 13},{y + 25} M{x},{y + 38} '
          f'L{x - 11},{y + 54} M{x},{y + 38} L{x + 11},{y + 54}" stroke="{TEAL}" stroke-width="1.3" fill="none"/>',
          "top")
    for i, l in enumerate(name.split("\n")):
        s.text(x, y + 72 + i * 14, l, size=11.5, weight=600, anchor="middle", layer="top")
    return (x, y + 30)


class UC:
    def __init__(self, s, cx, cy, lines, w=220, h=54, ref=None):
        self.cx, self.cy, self.w, self.h = cx, cy, w, h
        s.raw(f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2 + 3}" ry="{h / 2 + 3}" fill="{PAPER}"/>'
              f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2}" ry="{h / 2}" fill="{FILL}" stroke="{TEAL}" '
              f'stroke-width="1.2"/>', "nodes")
        n = len(lines) + (1 if ref else 0)
        y0 = cy - (n - 1) * 7 + 4
        for i, l in enumerate(lines):
            s.text(cx, y0 + i * 14, l, size=11, weight=500, anchor="middle")
        if ref:
            s.text(cx, y0 + len(lines) * 14, ref, size=9, color=TEAL_DARK, mono=True, anchor="middle")

    def side(self, right):
        return (self.cx + self.w / 2 if right else self.cx - self.w / 2, self.cy)


def fan(s, port, ucs, right=True, step=16, gap=10):
    """Associazioni attore-casi d'uso senza incroci: uscite distribuite e gomiti a scala.

    right=True: l'attore è a sinistra e i casi d'uso a destra."""
    ax, ay = port
    d = 1 if right else -1
    level = [u for u in ucs if abs(u.cy - ay) <= 16][:1]
    above = sorted([u for u in ucs if u.cy < ay and u not in level], key=lambda u: u.cy)
    below = sorted([u for u in ucs if u.cy > ay and u not in level], key=lambda u: -u.cy)
    n_up, n_dn = len(above), len(below)
    for i, u in enumerate(above):
        y = ay - (n_up - i) * gap
        x = ax + d * (20 + i * step)
        tx, ty = u.side(not right)
        s.edge([(ax, y), (x, y), (x, ty), (tx, ty)], color=INK, dash=None, head=None, sw=1.1, r=6)
    for u in level:
        tx, ty = u.side(not right)
        s.edge([(ax, ty), (tx, ty)], color=INK, dash=None, head=None, sw=1.1)
    for i, u in enumerate(below):
        y = ay + (n_dn - i) * gap
        x = ax + d * (20 + i * step)
        tx, ty = u.side(not right)
        s.edge([(ax, y), (x, y), (x, ty), (tx, ty)], color=INK, dash=None, head=None, sw=1.1, r=6)


def extend(s, a, b, label_side="right"):
    """«extend» dal caso d'uso a verso b (verticale)."""
    if a.cy > b.cy:
        p0, p1 = (a.cx, a.cy - a.h / 2), (b.cx, b.cy + b.h / 2)
    else:
        p0, p1 = (a.cx, a.cy + a.h / 2), (b.cx, b.cy - b.h / 2)
    if abs(p0[0] - p1[0]) > 1:
        ym = (p0[1] + p1[1]) / 2
        pts = [p0, (p0[0], ym), (p1[0], ym), p1]
    else:
        pts = [p0, p1]
    s.edge(pts, color=MUTED, dash="5,4", head="open", sw=1.1)
    my = (p0[1] + p1[1]) / 2
    lines_text(s, p0[0] + (8 if label_side == "right" else -8), my + 4, ["«extend»"], size=9.5,
               anchor="start" if label_side == "right" else "end", color=SOFT)


def ucd_band(s, x0, x1, y, title, items, cx, w=300, sp=62, title_size=11):
    """Package con casi d'uso in colonna; items = [(righe, ref)]. Ritorna (lista UC, y fine, y centro)."""
    ucs = []
    cy = y + 30 + 34
    for lines, ref in items:
        ucs.append(UC(s, cx, cy, lines, w=w, h=min(sp - 10, 50 if not ref else 56), ref=ref))
        cy += sp
    y1 = cy - sp + 40
    s.rect(x0, y, x1 - x0, y1 - y, fill=PAPER, stroke=ZONE, sw=1, rx=8, layer="zones")
    s.text(x0 + 12, y + 20, title, size=title_size, weight=700, color=TEAL_DARK, layer="zones")
    return ucs, y1, (y + y1) / 2
