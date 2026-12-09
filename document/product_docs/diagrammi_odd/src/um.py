"""Riquadri di classe UML per le figure dei design pattern (stile di diagrammi_sdd/fig7_strategy)."""
from dd import *

LH = 16


class U:
    def __init__(self, s, x, y, w, stereo, name, attrs=(), ops=(), kind="normal", italic=False, role=None):
        h = 44 + (len(attrs) * LH + 10 if attrs else 0) + (len(ops) * LH + 10 if ops else 0)
        fill, stroke, sw = {"normal": (FILL, TEAL, 1), "focal": (TINT, TEAL_DARK, 1.6),
                            "external": (EXT_FILL, EXT_STROKE, 1)}[kind]
        s.rect(x, y, w, h, fill=PAPER, stroke="none", sw=0)
        s.rect(x, y, w, h, fill=fill, stroke=stroke, sw=sw)
        s.text(x + w / 2, y + 17, stereo, size=9.5, color=TEAL, mono=True, anchor="middle")
        s.text(x + w / 2, y + 34, name, size=13, weight=600, anchor="middle", italic=italic)
        yy = y + 44
        for comp in (attrs, ops):
            if not comp:
                continue
            s.raw(f'<line x1="{x}" y1="{yy}" x2="{x + w}" y2="{yy}" stroke="{stroke}" stroke-width="0.8"/>')
            for i, line in enumerate(comp):
                ind = (len(line) - len(line.lstrip())) * 10 * 0.6
                s.text(x + 12 + ind, yy + 16 + i * LH, line.lstrip(), size=10, mono=True)
            yy += len(comp) * LH + 10
        if role:   # ruolo nel pattern, sopra il riquadro a destra
            s.text(x + w, y - 6, role.upper(), size=8.5, color=ACCENT, mono=True, anchor="end", weight=700,
                   spacing="0.06em")
        self.x, self.y, self.w, self.h = x, y, w, h
        self.right, self.bottom, self.cx, self.midy = x + w, y + h, x + w / 2, y + h / 2


def note(s, x, y, lines):
    for i, l in enumerate(lines):
        s.text(x, y + i * 15, l, size=10.5, color=SOFT, italic=True)


ROLE = ("box", "IN ARANCIO: ruolo della classe nel pattern", (PAPER, PAPER))
